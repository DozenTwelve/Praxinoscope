#!/usr/bin/env python3
"""Lint the skill: frontmatter, size budgets, links, and that every command it names exists.

Adapted from EL4CTEO/blender-skills tools/validate_skills.py (MIT).
Checks, for every skill/*/SKILL.md:
  - frontmatter: name matches the folder and is lowercase-dashed, description 1-400 chars with no ': ' or ' #'
    (they break a plain YAML scalar), metadata.version matches .claude-plugin/plugin.json
  - SKILL.md body <= 500 lines and ~3000 tokens; each references/*.md <= ~2500 tokens
  - relative links in SKILL.md and references resolve; every references/*.md is linked from SKILL.md
  - every `prax.py <command>` in SKILL.md and references is a command prax.py dispatches,
    and every command prax.py dispatches is in its usage (what it prints with no arguments)
Usage: python3 tools/validate_skill.py
"""
import ast
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
DESC_MAX, TOK_MAX, REF_TOK_MAX, LINES_MAX = 400, 3000, 2500, 500
LINK_RE = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
CMD_RE = re.compile(r"\bprax\.py ([a-z]+)\b")


def tokens(text):
    return len(text) // 4  # rough, model-agnostic, same as blender-skills


def frontmatter(text):
    """Flat keys plus one level under metadata:, enough for this file."""
    if not text.startswith("---\n") or (end := text.find("\n---", 4)) < 0:
        return None, text
    fm, parent = {}, None
    for line in text[4:end].splitlines():
        if m := re.match(r"^(\s*)([A-Za-z_-]+):\s*(.*)$", line):
            key, val = m.group(2), m.group(3).strip()
            quoted = val[:1] in ("'", '"')
            if quoted and (len(val) < 2 or val[-1] != val[0]):
                return None, text  # an unclosed quote: YAML would not load it
            val = val[1:-1] if quoted else val
            if m.group(1) and parent:
                fm[f"{parent}.{key}"] = val
            else:
                fm[key], parent = val, key if not val else None
    return fm, text[end + 4:].lstrip("\n")


def commands(prax):
    """The commands prax.py dispatches (cmd == "x") and its usage docstring."""
    src = prax.read_text("utf-8")
    return set(re.findall(r'\bcmd == "([a-z]+)"', src)), ast.get_docstring(ast.parse(src)) or ""


def check_skill(d, errs, version):
    rel = d.relative_to(ROOT)
    text = (d / "SKILL.md").read_text("utf-8")
    fm, body = frontmatter(text)
    if fm is None:
        errs.append(f"{rel}: no YAML frontmatter, or it does not load (an unclosed quote?)")
        return 0
    name, desc = fm.get("name", ""), fm.get("description", "")
    if not NAME_RE.match(name) or name != d.name:
        errs.append(f"{rel}: name {name!r} must be lowercase-dashed and match the folder {d.name!r}")
    if not 1 <= len(desc) <= DESC_MAX:
        errs.append(f"{rel}: description is {len(desc)} chars (1-{DESC_MAX})")
    if ": " in desc or " #" in desc:
        errs.append(f"{rel}: description has ': ' or ' #' (breaks a plain YAML scalar)")
    for key in ("license", "compatibility", "metadata.version"):
        if not fm.get(key):
            errs.append(f"{rel}: frontmatter lacks {key}")
    if version and fm.get("metadata.version") != version:
        errs.append(f"{rel}: metadata.version {fm.get('metadata.version')!r} != plugin.json {version!r}")
    n_lines, n_tok = body.count("\n") + 1, tokens(body)
    if n_lines > LINES_MAX:
        errs.append(f"{rel}: SKILL.md body {n_lines} lines > {LINES_MAX}")
    if n_tok > TOK_MAX:
        errs.append(f"{rel}: SKILL.md body ~{n_tok} tokens > {TOK_MAX}")
    refs = sorted(d.glob("references/*.md"))
    linked = {(d / link).resolve() for link in LINK_RE.findall(body)}
    for r in refs:
        if r.resolve() not in linked:
            errs.append(f"{r.relative_to(ROOT)}: not linked from SKILL.md, so no agent will read it")
        if tokens(r.read_text("utf-8")) > REF_TOK_MAX:
            errs.append(f"{r.relative_to(ROOT)}: ~{tokens(r.read_text('utf-8'))} tokens > {REF_TOK_MAX}")
    prax = d / "scripts" / "prax.py"
    known, usage = commands(prax) if prax.exists() else (set(), "")
    for cmd in sorted(known):
        if not re.search(rf"\bprax\.py {cmd}\b", usage):
            errs.append(f"{prax.relative_to(ROOT)}: command {cmd!r} is missing from the usage")
    for f in [d / "SKILL.md", *refs]:
        md = f.read_text("utf-8")
        for link in LINK_RE.findall(md):
            if "://" not in link and not (f.parent / link).resolve().exists():
                errs.append(f"{f.relative_to(ROOT)}: broken link {link}")
        for cmd in sorted(set(CMD_RE.findall(md)) - known):
            errs.append(f"{f.relative_to(ROOT)}: names `prax.py {cmd}`, which prax.py does not have")
    return n_tok


def main():
    errs = []
    plugin = ROOT / ".claude-plugin" / "plugin.json"
    version = json.loads(plugin.read_text("utf-8")).get("version") if plugin.exists() else None
    skills = sorted(p.parent for p in ROOT.glob("skill/*/SKILL.md"))
    if not skills:
        errs.append("no skill/*/SKILL.md found")
    for d in skills:
        n = check_skill(d, errs, version)
        print(f"{d.name}: SKILL.md body ~{n} tokens")
        for r in sorted(d.glob("references/*.md")):
            print(f"  {r.name:<28} ~{tokens(r.read_text('utf-8'))} tokens")
    for e in errs:
        print("ERROR", e)
    print("FAIL" if errs else "OK")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
