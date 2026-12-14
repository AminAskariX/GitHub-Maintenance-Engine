"""Read-only repository health checks."""
import argparse
import ast
import os
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

SKIP = {".git", ".venv", "venv", "node_modules", "vendor", "__pycache__", "dist", "build"}
TEXT = {".md", ".py", ".json", ".yaml", ".yml", ".txt", ".toml", ".ini", ".js", ".ts", ".sh"}
CONFLICT = re.compile(r"^(?:<{7} |>{7} |\|{7} ).+$", re.M)
LINK = re.compile(r"!?\[[^\]\n]+\]\((<[^>\n]+>|[^\s)]+)(?:\s+\"[^\"]*\")?\)")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")

def markdown_lines(text):
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        m = FENCE.match(line)
        if m:
            token = m.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
            continue
        if fence is None:
            yield number, re.sub(r"`[^`]*`", "CODE", line)

def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result

def reject_constant(value):
    raise ValueError(f"non-standard JSON constant: {value}")

def iter_files(root):
    for directory, dirs, files in os.walk(root, followlinks=False):
        folder = Path(directory)
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not (folder / d).is_symlink())
        for name in sorted(files):
            yield folder / name

def audit(root):
    root = Path(root).resolve()
    findings = []
    for path in iter_files(root):
        rel = path.relative_to(root)
        if any(part in SKIP for part in rel.parts):
            continue
        if path.is_symlink() or not path.is_file() or path.suffix.lower() not in TEXT:
            continue
        try:
            if path.stat().st_size > 2_000_000:
                continue
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            findings.append(f"{rel}: cannot read UTF-8 text: {exc}")
            continue
        for match in CONFLICT.finditer(text):
            findings.append(f"{rel}:{text.count(chr(10), 0, match.start()) + 1}: possible merge conflict marker")
        if path.suffix.lower() == ".json":
            try:
                json.loads(text, object_pairs_hook=strict_object, parse_constant=reject_constant)
            except ValueError as exc:
                findings.append(f"{rel}: invalid JSON: {exc}")
        if path.suffix.lower() == ".py":
            try:
                ast.parse(text, filename=str(rel))
            except (SyntaxError, ValueError) as exc:
                findings.append(f"{rel}: invalid Python syntax: {exc}")
        if path.suffix.lower() != ".md":
            continue
        for number, line in markdown_lines(text):
            for match in LINK.finditer(line):
                target = match.group(1).strip("<>")
                try:
                    parsed = urlsplit(target)
                    if parsed.scheme or parsed.netloc or not parsed.path or parsed.path.startswith("/"):
                        continue
                    dest = (path.parent / unquote(parsed.path)).resolve()
                    if not dest.is_relative_to(root):
                        findings.append(f"{rel}:{number}: link escapes repository: {target}")
                    elif not dest.exists():
                        findings.append(f"{rel}:{number}: broken relative link: {target}")
                except (ValueError, OSError, RuntimeError) as exc:
                    findings.append(f"{rel}:{number}: invalid link: {exc}")
    return findings

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    args = parser.parse_args()
    if not Path(args.root).is_dir():
        parser.error("root must be an existing directory")
    findings = audit(args.root)
    if args.format == "json":
        print(json.dumps({"schema_version": 1, "status": "failed" if findings else "passed",
                          "finding_count": len(findings), "findings": findings}, ensure_ascii=False))
    else:
        for finding in findings:
            print(finding)
        print(f"Repository audit: {len(findings)} finding(s)")
    return 1 if findings else 0

if __name__ == "__main__":
    raise SystemExit(main())
