#!/usr/bin/env python3
"""Repository checks for arch-skill. Standard library only.

    python scripts/validate.py [--root .] [--only skill,links,evals,manifest,pairs,private] [--deny-file FILE]
    python scripts/validate.py --write-manifest     # lock the eval suite: rewrite evals/MANIFEST.sha256

Prints one "FAIL <check>: <detail>" line per problem and exits 1 if there are any.
--deny-file takes a local text file of private terms (one per line, # comments) that must not
appear in the repo; keep that file outside the repo.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SKILL_MD = Path("skills/arch/SKILL.md")
SKILL_MAX_LINES = 500
DESC_MAX_CHARS = 1024
PAIRED_DOCS = ("getting-started", "design-decisions", "case-studies")
GRADER_TYPES = {"regex", "file_exists", "llm", "tool_used", "tool_order", "baseline"}
TRIGGER_GRADER_TEXT = (
    "---\ntype: tool_used\ntool: Skill\ninput_match: '\"skill\"\\s*:\\s*\"(?:[\\w-]+:)?arch\"'\n---\n")
# Eval prompts must not steer the agent toward the skill or its vocabulary.
PROMPT_BANNED = re.compile(
    r"\b(arch|invariants?|blueprints?|rfcs?|adversarial|red[- ]team|harness|archetypes?|risk tiers?|governance)\b", re.I)
PUBLIC_BANNED = ["大廠", "首席", "鐵律", "STAR-A", "L5/L6"]
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")
EMAIL_OK = re.compile(r"@example\.(?:com|org|net)$", re.I)
TEXT_SUFFIXES = {".md", ".py", ".yml", ".yaml", ".json", ".jsonl", ".sh", ".txt", ".toml", ".cfg", ".ini",
                 ".diff", ".patch", ".sql", ".csv", ".html"}
MANIFEST = Path("evals/MANIFEST.sha256")
NOT_LOCKED = {"tools", "results", "README.md", "MANIFEST.sha256"}  # top-level names under evals/ outside the lock


# ---------- helpers ----------

def _rel(root: Path, p: Path) -> str:
    return p.relative_to(root).as_posix()


def _frontmatter(text: str) -> list[str] | None:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    return lines[1:end] if end else None


def _fm_value(fm: list[str], key: str) -> str | None:
    for i, line in enumerate(fm):
        m = re.match(rf"^{re.escape(key)}:\s*(.*)$", line)
        if not m:
            continue
        value = m.group(1).strip()
        if value in (">", ">-", ">+", "|", "|-", "|+"):  # folded or literal block
            block = []
            for nxt in fm[i + 1:]:
                if nxt.strip() and not nxt.startswith((" ", "\t")):
                    break
                block.append(nxt.strip())
            return " ".join(b for b in block if b)
        return value.strip("'\"")
    return None


def _unquoted_colon(lines: list[str]) -> list[str]:
    """Unquoted YAML values may not hold ': ' or ' #': parsers reject or cut them (the eval harness did)."""
    out, block = [], None
    for line in lines:
        indent = len(line) - len(line.lstrip())
        if block is not None and (not line.strip() or indent > block):
            continue  # inside a | or > block, where ': ' is plain text
        block = None
        m = re.match(r"^\s*[\w-]+:[ \t]+(\S.*?)\s*$", line)
        if not m:
            continue
        value = m.group(1)
        if value in (">", ">-", ">+", "|", "|-", "|+"):
            block = indent
        elif value[0] not in "'\"[{&*!" and re.search(r":(?:\s|$)|\s#", value):
            out.append(line.strip()[:70])
    return out


def _strip_code(md: str) -> str:
    md = re.sub(r"^(```|~~~).*?^\1[^\n]*$", "", md, flags=re.S | re.M)
    return re.sub(r"`[^`\n]*`", "", md)


def _anchors(md: str) -> set[str]:
    seen: dict[str, int] = {}
    out = set()
    for m in re.finditer(r"^#{1,6}\s+(.+?)\s*#*\s*$", _strip_code(md), re.M):
        slug = re.sub(r"[^\w\- ]", "", m.group(1).strip().lower()).replace(" ", "-")
        n = seen.get(slug, 0)
        seen[slug] = n + 1
        out.add(slug if n == 0 else f"{slug}-{n}")
    return out


def _case_dirs(root: Path) -> list[Path]:
    evals = root / "evals"
    if not evals.is_dir():
        return []
    return [d for d in sorted(evals.iterdir())
            if d.is_dir() and d.name not in NOT_LOCKED and not d.name.startswith((".", "_"))]


def _in_case_or_raw(root: Path, p: Path) -> bool:
    parts = p.relative_to(root).parts
    if parts[0] == ".git" or "__pycache__" in parts:
        return True
    if parts[0] == "evals" and len(parts) > 2:
        return parts[1] not in ("tools", "results") or (parts[1] == "results" and len(parts) > 3)
    return False


def _text_files(root: Path):
    for p in sorted(root.rglob("*")):
        rel_parts = p.relative_to(root).parts
        if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES and rel_parts[0] != ".git" \
                and "__pycache__" not in rel_parts and not (rel_parts[:2] == ("evals", "results") and len(rel_parts) > 3):
            yield p


# ---------- checks ----------

def check_skill(root: Path) -> list[str]:
    p = root / SKILL_MD
    if not p.is_file():
        return [f"{SKILL_MD} is missing"]
    text = p.read_text(encoding="utf-8")
    fm = _frontmatter(text)
    if fm is None:
        return [f"{SKILL_MD} has no YAML frontmatter"]
    errs = [f"{SKILL_MD}: quote this YAML value: {line}" for line in _unquoted_colon(fm)]
    if _fm_value(fm, "name") != "arch":
        errs.append(f"{SKILL_MD}: frontmatter name must be 'arch'")
    desc = _fm_value(fm, "description") or ""
    if not desc:
        errs.append(f"{SKILL_MD}: description is missing")
    elif len(desc) > DESC_MAX_CHARS:
        errs.append(f"{SKILL_MD}: description is {len(desc)} chars (max {DESC_MAX_CHARS})")
    n = len(text.splitlines())
    if n > SKILL_MAX_LINES:
        errs.append(f"{SKILL_MD}: {n} lines (max {SKILL_MAX_LINES})")
    return errs


LINK = re.compile(r"\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")


def check_links(root: Path) -> list[str]:
    errs = []
    for md in sorted(root.rglob("*.md")):
        if _in_case_or_raw(root, md):
            continue
        text = md.read_text(encoding="utf-8")
        for target in LINK.findall(_strip_code(text)):
            if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I):  # http:, https:, mailto: ...
                continue
            path_part, _, anchor = target.partition("#")
            dest = (md.parent / path_part).resolve() if path_part else md
            if not dest.exists():
                errs.append(f"{_rel(root, md)}: broken link {target}")
            elif anchor and dest.suffix == ".md" and anchor.lower() not in _anchors(dest.read_text(encoding="utf-8")):
                errs.append(f"{_rel(root, md)}: missing anchor {target}")
    return errs


def _check_case(root: Path, d: Path) -> list[str]:
    name, errs = d.name, []
    where = lambda f: f"evals/{name}/{f}"  # noqa: E731
    prompt, case = d / "prompt.md", d / "case.yaml"
    for f in (prompt, case):
        if not f.is_file():
            errs.append(f"{where(f.name)} is missing")
    if errs:
        return errs
    ptext = prompt.read_text(encoding="utf-8")
    fm = _frontmatter(ptext)
    if fm is None or not all(_fm_value(fm, k) for k in ("max_turns", "timeout_seconds", "allowed_tools")):
        errs.append(f"{where('prompt.md')}: frontmatter needs max_turns, timeout_seconds, allowed_tools")
    body = ptext.split("---", 2)[-1] if fm is not None else ptext
    if not body.strip():
        errs.append(f"{where('prompt.md')}: empty prompt")
    for m in PROMPT_BANNED.finditer(body):
        errs.append(f"{where('prompt.md')}: banned word in prompt: {m.group(0)!r}")
    ytext = case.read_text(encoding="utf-8")
    errs += [f"{where('case.yaml')}: quote this YAML value: {line}" for line in _unquoted_colon(ytext.splitlines())]
    errs += [f"{where('prompt.md')}: quote this YAML value: {line}" for line in _unquoted_colon(fm or [])]
    if not re.search(r'^schema_version:\s*"1\.1"\s*$', ytext, re.M):
        errs.append(f"{where('case.yaml')}: schema_version must be \"1.1\"")
    if not re.search(rf"^name:\s*{re.escape(name)}\s*$", ytext, re.M):
        errs.append(f"{where('case.yaml')}: name must equal the folder name")
    tags = re.search(r"^tags:\s*\[(.*)\]\s*$", ytext, re.M)
    tag_list = [t.strip() for t in tags.group(1).split(",")] if tags else []
    cats = [t for t in tag_list if t.startswith("cat-")]
    langs = [t for t in tag_list if t.startswith("lang-")]
    if len(cats) != 1 or len(langs) != 1:
        errs.append(f"{where('case.yaml')}: tags need exactly one cat-* and one lang-*")
    if not re.search(r'^plugins:\s*\["\.\./\.\./skills/arch"\]\s*$', ytext, re.M):
        errs.append(f"{where('case.yaml')}: plugins must be [\"../../skills/arch\"]")
    has_scaffold = re.search(r"^\s+scaffold_script:\s*place-files\.sh\s*$", ytext, re.M)
    script = d / "place-files.sh"
    if (d / "files").is_dir() and not has_scaffold:
        errs.append(f"{where('case.yaml')}: has files/ but no scaffold_script")
    if has_scaffold:
        if not script.is_file():
            errs.append(f"{where('place-files.sh')} is missing")
        elif b"\r" in script.read_bytes():
            errs.append(f"{where('place-files.sh')}: CR line endings break bash")
    graders = d / "graders"
    gfiles = sorted(graders.glob("*.md")) if graders.is_dir() else []
    trigger = graders / "99-skill-trigger.md"
    if not trigger.is_file() or trigger.read_text(encoding="utf-8").strip() != TRIGGER_GRADER_TEXT.strip():
        errs.append(f"{where('graders/99-skill-trigger.md')} is missing or differs from the standard probe")
    scored = [g for g in gfiles if g.name != "99-skill-trigger.md"]
    if not scored:
        errs.append(f"{where('graders/')}: no scored grader")
    for g in scored:
        gfm = _frontmatter(g.read_text(encoding="utf-8"))
        errs += [f"{where('graders/' + g.name)}: quote this YAML value: {line}" for line in _unquoted_colon(gfm or [])]
        gtype = _fm_value(gfm, "type") if gfm else None
        if gtype not in GRADER_TYPES:
            errs.append(f"{where('graders/' + g.name)}: unknown or missing type {gtype!r}")
        elif gtype == "tool_used":
            errs.append(f"{where('graders/' + g.name)}: tool_used is reserved for the skill-trigger probe")
        if gfm and _fm_value(gfm, "target") == "trace":
            errs.append(f"{where('graders/' + g.name)}: target: trace is not allowed")
    if langs and langs[0] != "lang-en" and not (graders / "90-language.md").is_file():
        errs.append(f"{where('graders/90-language.md')} is required for a {langs[0]} variant")
    if not (d / "reference" / "good" / "REPLY.md").is_file():
        errs.append(f"{where('reference/good/REPLY.md')} is missing")
    if not list((d / "reference").glob("bad-*/REPLY.md")):
        errs.append(f"{where('reference/')}: needs at least one bad-*/REPLY.md")
    check = d / "hidden" / "check.json"
    if check.is_file():
        try:
            spec = json.loads(check.read_text(encoding="utf-8"))
        except ValueError as e:
            return errs + [f"{where('hidden/check.json')}: invalid JSON ({e})"]
        if spec.get("mode") == "hidden_tests":
            if not (d / spec.get("tests", "")).is_dir():
                errs.append(f"{where('hidden/check.json')}: tests folder not found")
        elif spec.get("mode") == "mutation":
            mutants = d / spec.get("mutants", "")
            if not mutants.is_dir() or not [m for m in mutants.iterdir() if m.is_dir()]:
                errs.append(f"{where('hidden/check.json')}: no mutant folders")
            if (d / "files").is_dir() and [p for p in (d / "files").rglob("*.py")
                                           if p.name.startswith("test_") or p.name.endswith("_test.py")]:
                errs.append(f"{where('files/')}: a mutation case must not ship tests")
        else:
            errs.append(f"{where('hidden/check.json')}: mode must be hidden_tests or mutation")
    return errs


def check_evals(root: Path) -> list[str]:
    return [e for d in _case_dirs(root) for e in _check_case(root, d)]


def _locked_files(root: Path):
    evals = root / "evals"
    for p in sorted(evals.rglob("*")):
        parts = p.relative_to(evals).parts
        if p.is_file() and parts[0] not in NOT_LOCKED and "__pycache__" not in parts:
            yield p


def write_manifest(root: Path) -> Path:
    lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root / 'evals').as_posix()}"
             for p in _locked_files(root)]
    out = root / MANIFEST
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return out


def check_manifest(root: Path) -> list[str]:
    path = root / MANIFEST
    if not path.is_file():
        return [f"{MANIFEST} is missing (run --write-manifest when the suite is locked)"]
    errs, listed = [], set()
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        m = re.match(r"^([0-9a-f]{64}) [ *](.+)$", line)
        if not m:
            errs.append(f"{MANIFEST}:{n}: malformed line")
            continue
        rel = m.group(2).removeprefix("./")
        listed.add(rel)
        f = root / "evals" / rel
        if not f.is_file():
            errs.append(f"{MANIFEST}: listed file missing: {rel}")
        elif hashlib.sha256(f.read_bytes()).hexdigest() != m.group(1):
            errs.append(f"{MANIFEST}: hash mismatch: {rel}")
    for p in _locked_files(root):
        rel = p.relative_to(root / "evals").as_posix()
        if rel not in listed:
            errs.append(f"{MANIFEST}: file not in manifest: {rel}")
    return errs


def check_pairs(root: Path) -> list[str]:
    pairs = [("README.md", "README.zh-TW.md")] + [(f"docs/en/{n}.md", f"docs/zh-TW/{n}.md") for n in PAIRED_DOCS]
    return [f"missing translation pair: {a} <-> {b}" for a, b in pairs if not ((root / a).is_file() and (root / b).is_file())]


def _deny_terms(deny_files) -> list[str]:
    terms = []
    for f in deny_files or []:
        for line in Path(f).read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                terms.append(line.strip())
    return terms


CHECKER_FILES = {"scripts/validate.py", "scripts/test_validate.py"}  # they must spell out what they look for


def check_private(root: Path, deny_files=None) -> list[str]:
    errs = []
    terms = PUBLIC_BANNED + _deny_terms(deny_files)
    for p in _text_files(root):
        if _rel(root, p) in CHECKER_FILES:
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        for m in EMAIL.finditer(text):
            if not EMAIL_OK.search(m.group(0)):
                errs.append(f"{_rel(root, p)}: email address {m.group(0)}")
        low = text.lower()
        for t in terms:
            if t.lower() in low:
                errs.append(f"{_rel(root, p)}: private or banned term {t!r}")
    return errs


CHECKS = {"skill": check_skill, "links": check_links, "evals": check_evals,
          "manifest": check_manifest, "pairs": check_pairs, "private": check_private}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--only", help="comma-separated subset of: " + ",".join(CHECKS))
    ap.add_argument("--deny-file", action="append", type=Path, default=[])
    ap.add_argument("--write-manifest", action="store_true")
    a = ap.parse_args(argv)
    if a.write_manifest:
        print(f"wrote {write_manifest(a.root)}")
        return 0
    names = a.only.split(",") if a.only else list(CHECKS)
    unknown = [n for n in names if n not in CHECKS]
    if unknown:
        ap.error(f"unknown check(s): {unknown}")
    failures = 0
    for n in names:
        errs = CHECKS[n](a.root, deny_files=a.deny_file) if n == "private" else CHECKS[n](a.root)
        for e in errs:
            print(f"FAIL {n}: {e}")
        failures += len(errs)
        if not errs:
            print(f"ok   {n}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
