"""Tests for scripts/chronicles-check: one failing and one passing fixture for each E and W code."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CHECK = os.path.join(REPO, "scripts", "chronicles-check")
SIGNAL = os.path.join(REPO, "scripts", "signal.sh")
CLEAN = os.path.join(HERE, "fixtures", "clean")
TODAY = "2026-02-05"

CUTOVER = "2026-02-01-1000-chronicles-v2-cutover-recorded-for-the-project"
D_OPEN = "2026-02-02-1100-uploads-need-a-retention-period-and-a-size-limit-chosen"
D_CLOSE = "2026-02-03-0900-retention-period-for-uploads-is-ninety-days-for-all-kinds"
L_OLD = "2026-01-10-0900-legacy-choice-of-the-database-engine-for-the-project"
L_NEW = "2026-01-12-1000-legacy-database-engine-choice-replaced-by-postgres-only"


def slurp(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class Tree:
    """A temp copy of the clean fixture that a test can mutate."""

    def __init__(self, case):
        self.root = tempfile.mkdtemp(prefix="chk-")
        case.addCleanup(shutil.rmtree, self.root, True)
        shutil.copytree(CLEAN, self.root, dirs_exist_ok=True)

    def path(self, *p):
        return os.path.join(self.root, *p)

    def read(self, rel):
        with open(self.path(rel), encoding="utf-8") as f:
            return f.read()

    def write(self, rel, text):
        os.makedirs(os.path.dirname(self.path(rel)), exist_ok=True)
        with open(self.path(rel), "w", encoding="utf-8") as f:
            f.write(text)

    def sub(self, rel, old, new):
        text = self.read(rel)
        assert old in text, (rel, old)
        self.write(rel, text.replace(old, new))

    def entry(self, slug, text):
        self.write(".chronicles/entries/%s.md" % slug, text)

    def digest(self, old, new):
        self.sub(".chronicles/digest.md", old, new)

    def run(self, *args, today=TODAY):
        env = dict(os.environ, CHRONICLES_TODAY=today)
        p = subprocess.run([sys.executable, CHECK, *args], cwd=self.root, env=env,
                           capture_output=True, text=True)
        return p.returncode, p.stdout

    def codes(self, *args, **kw):
        rc, out = self.run(*args, **kw)
        return rc, re.findall(r"^([EW]\d) ", out, re.M), out


def entry_v2(title="2026-02-04 1000 — A well formed entry with enough words in title",
             fields="kind: decision\nchanges: README.md\n", body="The answer.\n"):
    return "# %s\n%s\n%s" % (title, fields, body)


class CleanAndExitCodes(unittest.TestCase):
    def test_clean_fixture_is_clean(self):
        t = Tree(self)
        rc, codes, out = t.codes()
        self.assertEqual((rc, codes), (0, []), out)
        self.assertTrue(out.strip().endswith("0 errors, 0 warnings"))

    def test_no_chronicles_dir_exits_2(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        p = subprocess.run([sys.executable, CHECK], cwd=d, capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)

    def test_missing_config_exits_2(self):
        t = Tree(self)
        os.remove(t.path(".chronicles/config"))
        self.assertEqual(t.run()[0], 2)

    def test_unknown_format_exits_2(self):
        t = Tree(self)
        t.sub(".chronicles/config", "format: 3", "format: 9")
        self.assertEqual(t.run()[0], 2)

    def test_missing_format_exits_2(self):
        t = Tree(self)
        t.sub(".chronicles/config", "format: 3\n", "")
        self.assertEqual(t.run()[0], 2)

    def test_bad_budget_exits_2(self):
        t = Tree(self)
        t.sub(".chronicles/config", "budget_words: 200", "budget_words: many")
        self.assertEqual(t.run()[0], 2)

    def test_error_exits_1_warning_exits_0_strict_exits_1(self):
        t = Tree(self)
        t.digest("[[%s]]" % D_CLOSE, "[[no-such-entry-at-all]]")
        self.assertEqual(t.codes()[0], 1)
        t = Tree(self)
        t.entry("2026-02-04-1000-a-well-formed-newer-entry-nobody-applied-yet", entry_v2())
        rc, codes, _ = t.codes()
        self.assertEqual((rc, codes), (0, ["W4"]))
        self.assertEqual(t.codes("--strict")[0], 1)


class Errors(unittest.TestCase):
    def test_e1_over_budget(self):
        t = Tree(self)
        t.digest("Retention is settled.", "Retention is settled. " + "word " * 250)
        rc, codes, _ = t.codes()
        self.assertEqual(rc, 1)
        self.assertIn("E1", codes)
        self.assertNotIn("W1", codes)

    def test_e2_digest_wikilink(self):
        t = Tree(self)
        t.digest("[[%s]]" % D_CLOSE, "[[nowhere-near-an-entry]]")
        rc, codes, out = t.codes()
        self.assertEqual(rc, 1)
        self.assertIn("E2 digest.md:", out)

    def test_e2_digest_entries_path(self):
        t = Tree(self)
        t.digest("→ [[%s]]\n\n## Rules" % D_OPEN, "→ entries/2099-01-01-0000-missing.md\n\n## Rules")
        self.assertIn("E2", t.codes()[1])

    def test_e2_entry_pointer_and_changes_path(self):
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "changes: README.md", "changes: docs/gone.md §3")
        rc, codes, out = t.codes()
        self.assertEqual(rc, 1)
        self.assertIn("path docs/gone.md does not resolve", out)
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "Uploads are kept", "See [[ghost]]. Uploads are kept")
        self.assertIn("E2", t.codes()[1])

    def test_e2_authority_path(self):
        t = Tree(self)
        t.digest("authority: README.md", "authority: docs/missing.md")
        self.assertIn("E2", t.codes()[1])

    def test_e2_applied_through_unknown(self):
        t = Tree(self)
        t.digest("applied-through: " + D_CLOSE, "applied-through: 2026-02-09-0900-nothing")
        self.assertIn("E2", t.codes()[1])

    def test_e2_ignores_placeholders_and_code_fences(self):
        t = Tree(self)
        t.entry("2026-02-04-1000-a-well-formed-newer-entry-about-pointer-syntax",
                entry_v2(body="Pointers look like [[<slug>]] or entries/YYYY-MM-DD-HHMM-slug.md.\n"
                              "```\n[[inside-a-fence]]\n```\n"))
        t.digest("applied-through: " + D_CLOSE, "applied-through: 2026-02-04-1000-a-well-formed-newer-entry-about-pointer-syntax")
        self.assertEqual(t.codes()[:2], (0, []))

    def test_e3_bad_h1(self):
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "# 2026-02-03 0900 — ", "# Retention - ")
        self.assertIn("E3", t.codes()[1])

    def test_e3_filename_h1_mismatch(self):
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "# 2026-02-03 0900", "# 2026-02-03 0915")
        rc, codes, out = t.codes()
        self.assertIn("differs", out)
        self.assertEqual(rc, 1)

    def test_e3_missing_kind_and_changes(self):
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "kind: decision\n", "")
        self.assertIn("kind: is missing", t.codes()[2])
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "changes: README.md\n", "")
        self.assertIn("changes: is missing", t.codes()[2])

    def test_e3_unknown_kind(self):
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "kind: decision", "kind: musing")
        self.assertIn("E3", t.codes()[1])

    def test_e3_correction_needs_supersedes_or_missed(self):
        slug = "2026-02-04-1000-the-retention-answer-was-wrong-and-is-replaced-here"
        t = Tree(self)
        t.entry(slug, entry_v2(title="2026-02-04 1000 — The retention answer was wrong and is replaced here",
                               fields="kind: correction\nchanges: README.md\n"))
        self.assertIn("E3", t.codes()[1])
        for extra in ("supersedes: entries/%s.md\n" % D_CLOSE, "missed: entries/%s.md\n" % D_CLOSE):
            t = Tree(self)
            t.entry(slug, entry_v2(title="2026-02-04 1000 — The retention answer was wrong and is replaced here",
                                   fields="kind: correction\nchanges: README.md\n" + extra))
            self.assertNotIn("E3", t.codes()[1])

    def test_e4_missing_and_self_targets(self):
        e = ".chronicles/entries/%s.md" % D_CLOSE
        t = Tree(self)
        t.sub(e, "refines: entries/%s.md" % D_OPEN, "supersedes: entries/2026-01-01-0000-never-existed.md")
        rc, codes, out = t.codes()
        self.assertEqual(rc, 1)
        self.assertIn("E4", codes)
        t = Tree(self)
        t.sub(e, "refines: entries/%s.md" % D_OPEN, "supersedes: entries/%s.md" % D_CLOSE)
        self.assertIn("names the entry itself", t.codes()[2])
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % D_OPEN, "kind: finding", "kind: finding\nrefines: entries/%s.md" % D_CLOSE)
        # entries carry the event's time, so refining a later-stamped entry is allowed
        self.assertNotIn("E4", t.codes()[1])

    def test_e5_open_item_without_id_and_duplicate(self):
        t = Tree(self)
        t.digest("## Open\n", "## Open\n- No id on this one. Decides: legal.\n")
        self.assertIn("has no [id]", t.codes()[2])
        t = Tree(self)
        t.digest("## Open\n", "## Open\n- [upload-limit] Same id again. Decides: legal.\n")
        self.assertIn("duplicate open id", t.codes()[2])

    def test_e5_applied_entry_closes_a_listed_id(self):
        t = Tree(self)
        t.digest("## Open\n", "## Open\n- [retention] How long? Decides: legal. → [[%s]]\n" % D_OPEN)
        rc, codes, out = t.codes()
        self.assertEqual(rc, 1)
        self.assertIn("E5", codes)
        # the same id is fine when the closing entry is newer than applied-through
        t = Tree(self)
        t.digest("applied-through: " + D_CLOSE, "applied-through: " + D_OPEN)
        t.digest("## Open\n", "## Open\n- [retention] How long? Decides: legal. → [[%s]]\n" % D_OPEN)
        self.assertNotIn("E5", t.codes()[1])

    def test_e6_points_to_superseded_without_successor(self):
        t = Tree(self)
        t.digest(", [[%s]]" % L_NEW, "")
        rc, codes, out = t.codes()
        self.assertEqual(rc, 1)
        self.assertIn("E6", codes)

    def test_e6_cutover_map_counts_as_supersedes(self):
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % CUTOVER, "**Why:**",
              "superseded: entries/%s.md by entries/%s.md\n\n**Why:**" % (D_OPEN, D_CLOSE))
        rc, codes, out = t.codes()
        self.assertIn("E6", codes)  # the open item points to D_OPEN only
        t.digest("→ [[%s]]\n\n## Rules" % D_OPEN, "→ [[%s]], [[%s]]\n\n## Rules" % (D_OPEN, D_CLOSE))
        self.assertEqual(t.codes()[:2], (0, []))

    def test_cutover_map_with_bad_targets_is_e4(self):
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % CUTOVER, "**Why:**",
              "superseded: entries/2026-01-01-0000-missing.md by entries/%s.md\n\n**Why:**" % D_CLOSE)
        rc, codes, out = t.codes()
        self.assertEqual(rc, 1)
        self.assertIn("E4", codes)


class Warnings(unittest.TestCase):
    def test_w1_over_85_percent_of_budget(self):
        t = Tree(self)
        n = len(t.read(".chronicles/digest.md").split())
        t.sub(".chronicles/config", "budget_words: 200", "budget_words: %d" % int(n / 0.9))
        rc, codes, _ = t.codes()
        self.assertEqual((rc, codes), (0, ["W1"]))

    def test_w2_long_entry(self):
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "Uploads are kept", "word " * 520 + "Uploads are kept")
        self.assertEqual(t.codes()[:2], (0, ["W2"]))

    def test_w3_reversal_wording_without_relation(self):
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "refines: entries/%s.md\n" % D_OPEN, "")
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "Uploads are kept ninety days.",
              "The old answer was wrong. Uploads are kept ninety days.")
        self.assertEqual(t.codes()[:2], (0, ["W3"]))

    def test_w3_silent_when_relation_present(self):
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "Uploads are kept ninety days.",
              "The old answer was wrong. Uploads are kept ninety days.")
        self.assertEqual(t.codes()[:2], (0, []))

    def test_w4_entries_newer_than_applied_through(self):
        t = Tree(self)
        t.digest("applied-through: " + D_CLOSE, "applied-through: " + D_OPEN)
        rc, codes, _ = t.codes()
        self.assertEqual((rc, codes), (0, ["W4"]))

    def test_w5_open_item_older_than_30_days(self):
        t = Tree(self)
        self.assertNotIn("W5", t.codes(today="2026-03-01")[1])  # 27 days after the entry
        rc, codes, out = t.codes(today="2026-03-20")
        self.assertEqual((rc, codes), (0, ["W5"]))

    def test_w6_short_and_long_titles(self):
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "— Retention period for uploads is ninety days for all kinds", "— Retention")
        self.assertEqual(t.codes()[:2], (0, ["W6"]))
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "for all kinds", "for all kinds " + "x" * 170)
        self.assertEqual(t.codes()[:2], (0, ["W6"]))


class Legacy(unittest.TestCase):
    def test_legacy_entries_need_no_fields_and_get_no_warnings(self):
        t = Tree(self)
        # a legacy entry that would fail E3, W2, W3 and W6 if it were v2
        t.entry("2026-01-05-0900-short", "No heading at all. This was wrong. " + "word " * 600)
        t.sub(".chronicles/digest.md", "## Gotchas", "## Gotchas\n- extra line.\n")
        self.assertEqual(t.codes()[:2], (0, []))

    def test_legacy_bad_pointer_and_bad_relation_are_not_errors(self):
        t = Tree(self)
        t.entry("2026-01-05-0900-legacy-with-broken-pointers", "# x\nSee [[missing-one]].\n[refines: entries/2026-01-01-0000-nope.md]\n")
        rc, codes, _ = t.codes()
        self.assertEqual(rc, 0)
        self.assertEqual(codes, [])  # history cannot be fixed, so it is not checked

    def test_legacy_bracket_supersedes_feeds_e6(self):
        # clean fixture: digest cites both L_OLD and L_NEW (passes); cite only L_OLD and it fails
        t = Tree(self)
        t.digest(", [[%s]]" % L_NEW, "")
        self.assertIn("E6", t.codes()[1])

    def test_without_since_every_entry_is_v2(self):
        t = Tree(self)
        t.sub(".chronicles/config", "since: " + CUTOVER + "\n", "")
        rc, codes, _ = t.codes()
        self.assertEqual(rc, 1)
        self.assertIn("E3", codes)  # the two legacy entries now lack fields

    def test_since_may_be_a_date(self):
        t = Tree(self)
        t.sub(".chronicles/config", "since: " + CUTOVER, "since: 2026-02-01")
        self.assertEqual(t.codes()[:2], (0, []))


class HistoricalPaths(unittest.TestCase):
    """An entry's changes: path resolves if git history shows it once existed; nothing else does."""

    def git(self, t, *args, env=None):
        p = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                            "-c", "commit.gpgsign=false", *args], cwd=t.root, env=env,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)

    def repo_with_moved_file(self):
        """Clean fixture in git; D_CLOSE's changes: names docs/old/notes.md, since moved away."""
        if not shutil.which("git"):
            self.skipTest("git not installed")
        t = Tree(self)
        t.write("docs/old/notes.md", "notes\n")
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "changes: README.md", "changes: docs/old/notes.md §2")
        self.git(t, "init", "-q")
        self.git(t, "add", "-A")
        self.git(t, "commit", "-q", "-m", "one")
        self.git(t, "mv", "docs/old", "archive")
        self.git(t, "commit", "-q", "-m", "move")
        self.assertFalse(os.path.exists(t.path("docs/old/notes.md")))
        return t

    def test_moved_file_and_moved_folder_resolve(self):
        t = self.repo_with_moved_file()
        self.assertEqual(t.codes()[:2], (0, []), t.run()[1])
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "changes: docs/old/notes.md §2", "changes: docs/old/")
        self.assertEqual(t.codes()[:2], (0, []), t.run()[1])

    def test_path_that_never_existed_still_fails(self):
        t = self.repo_with_moved_file()
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "changes: docs/old/notes.md §2",
              "changes: docs/old/notes.md; docs/never.md; docs/old/nev")
        rc, codes, out = t.codes()
        self.assertEqual((rc, codes), (1, ["E2", "E2"]), out)
        self.assertIn("path docs/never.md does not resolve", out)
        self.assertIn("path docs/old/nev does not resolve", out)

    def test_digest_authority_is_checked_against_the_current_tree(self):
        t = self.repo_with_moved_file()
        t.digest("authority: README.md", "authority: docs/old/notes.md")
        rc, codes, out = t.codes()
        self.assertEqual((rc, codes), (1, ["E2"]), out)
        self.assertIn("E2 digest.md:", out)

    def test_without_git_a_moved_path_fails_as_before(self):
        t = self.repo_with_moved_file()
        no_git = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, no_git, True)
        env = dict(os.environ, CHRONICLES_TODAY=TODAY, PATH=no_git)
        p = subprocess.run([sys.executable, CHECK], cwd=t.root, env=env, capture_output=True, text=True)
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("path docs/old/notes.md does not resolve", p.stdout)

    def test_not_a_repository_a_missing_path_fails_as_before(self):
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % D_CLOSE, "changes: README.md", "changes: docs/old/notes.md")
        rc, codes, out = t.codes()
        self.assertEqual((rc, codes), (1, ["E2"]), out)


class Modes(unittest.TestCase):
    def test_signal_is_at_most_four_lines(self):
        t = Tree(self)
        rc, out = t.run("--signal")
        self.assertEqual(rc, 0)
        self.assertLessEqual(len(out.strip().split("\n")), 4)
        self.assertIn("5 entries", out)
        self.assertIn("1 open", out)
        t.digest("Retention is settled.", "Retention is settled. " + "word " * 250)
        rc, out = t.run("--signal")
        self.assertEqual(rc, 1)
        self.assertLessEqual(len(out.strip().split("\n")), 4)
        self.assertIn("reconcile due", out)

    def test_signal_sh_is_silent_without_chronicles_and_bounded_with(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        p = subprocess.run([SIGNAL], cwd=d, capture_output=True, text=True)
        self.assertEqual((p.returncode, p.stdout), (0, ""))
        t = Tree(self)
        p = subprocess.run([SIGNAL], cwd=t.root, capture_output=True, text=True)
        lines = p.stdout.strip().split("\n")
        self.assertEqual(p.returncode, 0)
        self.assertLessEqual(len(lines), 4)
        self.assertIn("main session: read .chronicles/digest.md; subagents: do not", lines[-1])

    def test_signal_sh_exits_0_even_when_check_cannot_run(self):
        t = Tree(self)
        os.remove(t.path(".chronicles/config"))
        p = subprocess.run([SIGNAL], cwd=t.root, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertLessEqual(len(p.stdout.strip().split("\n")), 4)

    def test_list_is_newest_first(self):
        t = Tree(self)
        rc, out = t.run("--list")
        lines = out.strip().split("\n")
        self.assertEqual(rc, 0)
        self.assertEqual(len(lines), 5)
        self.assertIn(D_CLOSE, lines[0])
        self.assertIn(L_OLD, lines[-1])

    def test_who_lists_superseding_refining_and_closing_entries(self):
        t = Tree(self)
        rc, out = t.run("--who", L_OLD)
        self.assertEqual(rc, 0)
        self.assertIn("supersedes by entries/%s.md" % L_NEW, out)
        rc, out = t.run("--who", "entries/%s.md" % D_OPEN)
        self.assertIn("refined by entries/%s.md" % D_CLOSE, out)
        self.assertIn("closes (retention) by entries/%s.md" % D_CLOSE, out)
        rc, out = t.run("--who", D_CLOSE)
        self.assertEqual(rc, 0)
        self.assertIn("no later entry", out)

    def test_who_unknown_entry_exits_2(self):
        self.assertEqual(Tree(self).run("--who", "2030-01-01-0000-nope")[0], 2)

    def test_who_includes_cutover_map(self):
        t = Tree(self)
        t.sub(".chronicles/entries/%s.md" % CUTOVER, "**Why:**",
              "superseded: entries/%s.md by entries/%s.md\n\n**Why:**" % (D_OPEN, D_CLOSE))
        self.assertIn("supersedes by entries/%s.md" % D_CLOSE, t.run("--who", D_OPEN)[1])

    def test_metrics(self):
        t = Tree(self)
        t.entry("2026-02-04-1000-the-retention-answer-was-wrong-and-is-replaced-here",
                entry_v2(title="2026-02-04 1000 — The retention answer was wrong and is replaced here",
                         fields="kind: correction\nchanges: README.md\nmissed: entries/%s.md\n" % D_CLOSE))
        rc, out = t.run("--metrics")
        self.assertEqual(rc, 0)
        self.assertIn("M1", out)
        self.assertIn("2026-02: 1", out)
        self.assertIn("since last-reconciled: 1", out)

    def test_unknown_option_exits_2(self):
        self.assertEqual(Tree(self).run("--frobnicate")[0], 2)


class Packaging(unittest.TestCase):
    def test_versions_agree(self):
        with open(os.path.join(REPO, ".claude-plugin", "plugin.json")) as f:
            v = json.load(f)["version"]
        self.assertIn('VERSION = "%s"' % v, slurp(CHECK))
        for rel in ("scripts/chronicles-check", "template/README.md", "template/config"):
            self.assertIn("chronicles-version: " + v, slurp(os.path.join(REPO, rel)), rel)

    def test_manifests_are_valid_json_and_consistent(self):
        with open(os.path.join(REPO, ".claude-plugin", "marketplace.json")) as f:
            m = json.load(f)
        self.assertEqual(m["name"], "chronicles")
        self.assertEqual(m["plugins"][0]["name"], "chronicles")
        self.assertEqual(m["plugins"][0]["source"], "./")
        with open(os.path.join(REPO, "hooks", "hooks.json")) as f:
            h = json.load(f)
        self.assertIn("signal.sh", h["hooks"]["SessionStart"][0]["hooks"][0]["command"])

    def test_scripts_are_executable_and_no_bin_dir(self):
        for rel in ("scripts/chronicles-check", "scripts/signal.sh"):
            self.assertTrue(os.access(os.path.join(REPO, rel), os.X_OK), rel)
        self.assertFalse(os.path.exists(os.path.join(REPO, "bin")))

    def test_template_digest_and_config_pass_the_check(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(os.path.join(d, ".chronicles", "entries"))
        for name in ("digest.md", "config"):
            shutil.copy(os.path.join(REPO, "template", name), os.path.join(d, ".chronicles", name))
        p = subprocess.run([sys.executable, CHECK, "--strict"], cwd=d, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout)


if __name__ == "__main__":
    unittest.main()
