"""Tests for validate.py: every check passes a minimal good repo and catches a broken one.

Run: python -m unittest discover -s scripts -p "test_*.py"
"""
import sys
from contextlib import redirect_stdout
from io import StringIO
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate  # noqa: E402

TRIGGER = validate.TRIGGER_GRADER_TEXT


def write(root: Path, rel: str, text: str, newline: str = "\n") -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline=newline)


def good_repo(root: Path) -> None:
    write(root, "skills/arch/SKILL.md",
          "---\nname: arch\ndescription: >-\n  Use when designing or reviewing\n  risky changes.\n---\n\n# Arch\n\nSee [review](references/review.md#how-to-review).\n")
    write(root, "skills/arch/references/review.md", "# Review\n\n## How to review\n\nText.\n")
    write(root, "README.md", "# arch\n\n[中文](README.zh-TW.md) · [Start](docs/en/getting-started.md)\n\n```\n[not a link](nowhere.md)\n```\n")
    write(root, "README.zh-TW.md", "# arch\n\n[English](README.md)\n")
    for name in validate.PAIRED_DOCS:
        write(root, f"docs/en/{name}.md", f"# {name}\n")
        write(root, f"docs/zh-TW/{name}.md", f"# {name}\n")
    case = "evals/conc-demo"
    write(root, f"{case}/prompt.md", "---\nmax_turns: 40\ntimeout_seconds: 900\nallowed_tools: [Read, Glob, Grep, Write, Edit, Skill]\n---\n\nCustomers get charged twice. Please fix.\n")
    write(root, f"{case}/case.yaml", 'schema_version: "1.1"\nname: conc-demo\ndescription: demo\ntags: [cat-concurrency, lang-en]\nplugins: ["../../skills/arch"]\ncontext:\n  scaffold_script: place-files.sh\n')
    write(root, f"{case}/place-files.sh", '#!/usr/bin/env bash\nset -eu\nhere="$(cd "$(dirname "$0")" && pwd)"\ncp -R "$here/files/." .\n')
    write(root, f"{case}/files/app.py", "x = 1\n")
    write(root, f"{case}/graders/01-fix.md", "---\ntype: llm\n---\n\nThe reply fixes the double charge.\n")
    write(root, f"{case}/graders/99-skill-trigger.md", TRIGGER)
    write(root, f"{case}/reference/good/REPLY.md", "Fixed.\n")
    write(root, f"{case}/reference/bad-vague/REPLY.md", "Hmm.\n")
    write(root, f"{case}/hidden/check.json", '{"mode": "hidden_tests", "tests": "hidden/tests"}')
    write(root, f"{case}/hidden/tests/test_h.py", "def test_x():\n    assert True\n")
    write(root, "evals/tools/score.py", "# tooling is not part of the manifest\n")
    validate.write_manifest(root)


class ValidateTests(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.root = Path(self._t.name)
        good_repo(self.root)

    def tearDown(self):
        self._t.cleanup()

    def errors(self, check, **kw):
        return validate.CHECKS[check](self.root, **kw) if kw else validate.CHECKS[check](self.root)

    def test_good_repo_passes_every_check(self):
        for name in validate.CHECKS:
            with self.subTest(check=name):
                self.assertEqual(self.errors(name), [])

    def test_skill_too_long(self):
        p = self.root / "skills/arch/SKILL.md"
        p.write_text(p.read_text(encoding="utf-8") + "line\n" * 500, encoding="utf-8")
        self.assertTrue(any("lines" in e for e in self.errors("skill")))

    def test_unquoted_colon_in_yaml_value(self):
        y, s = self.root / "evals/conc-demo/case.yaml", self.root / "skills/arch/SKILL.md"
        y.write_text(y.read_text(encoding="utf-8").replace("description: demo", "description: Fix it (hidden tests: 30 vs 60)"),
                     encoding="utf-8")
        self.assertTrue(any("case.yaml: quote this YAML value" in e for e in self.errors("evals")))
        y.write_text(y.read_text(encoding="utf-8").replace("description: Fix it (hidden tests: 30 vs 60)",
                                                           'description: "Fix it (hidden tests: 30 vs 60)"'), encoding="utf-8")
        self.assertEqual(self.errors("evals"), [])
        s.write_text(s.read_text(encoding="utf-8").replace("  risky changes.\n", "  risky changes.\n  Triggers: retries, locks.\n"),
                     encoding="utf-8")
        self.assertEqual(self.errors("skill"), [])  # inside a >- block, ': ' is plain text
        text = s.read_text(encoding="utf-8")
        s.write_text(text[:text.index("description:")] + "description: Use when: reviewing\n---\n\n# Arch\n", encoding="utf-8")
        self.assertTrue(any("quote this YAML value" in e for e in self.errors("skill")))

    def test_skill_wrong_name(self):
        p = self.root / "skills/arch/SKILL.md"
        p.write_text(p.read_text(encoding="utf-8").replace("name: arch", "name: archx"), encoding="utf-8")
        self.assertTrue(self.errors("skill"))

    def test_broken_link_and_anchor(self):
        write(self.root, "docs/en/getting-started.md", "# Start\n\n[gone](missing.md) [bad anchor](../../README.md#nope)\n")
        errs = self.errors("links")
        self.assertTrue(any("missing.md" in e for e in errs))
        self.assertTrue(any("#nope" in e for e in errs))

    def test_eval_prompt_with_banned_word(self):
        write(self.root, "evals/conc-demo/prompt.md", "---\nmax_turns: 40\ntimeout_seconds: 900\nallowed_tools: [Read]\n---\n\nCheck the invariants.\n")
        self.assertTrue(any("banned" in e for e in self.errors("evals")))

    def test_eval_missing_trigger_probe(self):
        (self.root / "evals/conc-demo/graders/99-skill-trigger.md").unlink()
        self.assertTrue(self.errors("evals"))

    def test_eval_crlf_script(self):
        write(self.root, "evals/conc-demo/place-files.sh", "#!/usr/bin/env bash\nset -eu\n", newline="\r\n")
        self.assertTrue(any("CR" in e for e in self.errors("evals")))

    def test_eval_language_variant_needs_language_grader(self):
        case = self.root / "evals/conc-demo"
        case.rename(self.root / "evals/conc-demo--ja")
        y = self.root / "evals/conc-demo--ja/case.yaml"
        y.write_text(y.read_text(encoding="utf-8").replace("conc-demo", "conc-demo--ja").replace("lang-en", "lang-ja"), encoding="utf-8")
        self.assertTrue(any("90-language" in e for e in self.errors("evals")))

    def test_manifest_detects_edit_and_unlisted_file(self):
        write(self.root, "evals/conc-demo/reference/good/REPLY.md", "Changed after locking.\n")
        write(self.root, "evals/conc-demo/graders/02-new.md", "---\ntype: llm\n---\n\nNew.\n")
        errs = self.errors("manifest")
        self.assertTrue(any("REPLY.md" in e for e in errs))
        self.assertTrue(any("02-new.md" in e for e in errs))

    def test_missing_pair(self):
        (self.root / "docs/zh-TW/case-studies.md").unlink()
        self.assertTrue(self.errors("pairs"))

    def test_private_email_and_deny_file(self):
        write(self.root, "docs/en/design-decisions.md", "# d\n\nContact person@example.invalid or see the example user@example.com.\n")
        errs = self.errors("private")
        self.assertEqual(len([e for e in errs if "email" in e]), 1)
        deny = self.root.parent / f"{self.root.name}-deny.txt"
        deny.write_text("# private terms\nSecretProject\n", encoding="utf-8")
        try:
            write(self.root, "docs/en/case-studies.md", "# c\n\nWe built secretproject last year.\n")
            self.assertTrue(any("SecretProject" in e for e in self.errors("private", deny_files=[deny])))
        finally:
            deny.unlink()

    def test_private_skips_the_checker_itself(self):
        write(self.root, "scripts/validate.py", "BANNED = ['大廠']\n")
        write(self.root, "scripts/test_validate.py", "EMAIL = 'person@example.invalid'\n")
        self.assertEqual(self.errors("private"), [])

    def test_main_exit_codes(self):
        self.assertEqual(validate.main(["--root", str(self.root)]), 0)
        write(self.root, "README.zh-TW.md", "# arch\n\n[壞連結](nope.md)\n")
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(validate.main(["--root", str(self.root), "--only", "links"]), 1)
        self.assertIn("broken link nope.md", output.getvalue())


if __name__ == "__main__":
    unittest.main()
