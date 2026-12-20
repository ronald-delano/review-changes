#!/usr/bin/env python3
"""Review a local Git change manifest for missing test and docs checks."""

import argparse
import json
import re
import sys
from pathlib import Path, PurePosixPath

CATEGORIES = ("code", "tests", "docs", "other")
CODE_EXTENSIONS = frozenset(".c .cc .cpp .cs .css .go .h .hpp .html .java .js .jsx .kt .mjs .php .py .rb .rs .sh .sql .swift .ts .tsx .vue".split())
DOC_EXTENSIONS = frozenset((".md", ".mdx", ".rst", ".adoc"))
LIMIT = 4 * 1024 * 1024
STATUS = re.compile(rb"(?:[ADMT]|[RC](?:100|[0-9]{1,2}))\Z")
DEMO = b"M\0src/totals.py\0D\0tests/test_totals.py\0"


def parse_manifest(raw):
    """Parse the byte format emitted by git diff --name-status -z."""
    if not raw:
        return []
    if not raw.endswith(b"\0"):
        raise ValueError("expected NUL-terminated input; include Git's -z option")
    parts = raw[:-1].split(b"\0")
    records = []
    i = 0
    while i < len(parts):
        token = parts[i]
        if not STATUS.fullmatch(token):
            raise ValueError(f"record {len(records) + 1}: unsupported status; resolve conflicts and use --name-status -z")
        status = chr(token[0])
        count = 2 if status in ("R", "C") else 1
        names = parts[i + 1:i + 1 + count]
        if len(names) != count or not all(names):
            raise ValueError(f"record {len(records) + 1}: missing path")
        paths = [name.decode("utf-8", "surrogateescape") for name in names]
        records.append((token.decode("ascii"), paths[0], paths[1] if count == 2 else None))
        i += 1 + count
    return records


def category(path):
    """Return a deliberately small, path-based classification."""
    filename = PurePosixPath(path.lower())
    name = filename.name
    if filename.suffix in DOC_EXTENSIONS or any(part in ("doc", "docs") for part in filename.parts[:-1]):
        return "docs"
    if (any(part in ("test", "tests", "__tests__", "spec", "specs") for part in filename.parts[:-1])
            or name.startswith("test_") or filename.stem.endswith("_test")
            or re.search(r"\.(?:test|spec)\.[^.]+$", name)):
        return "tests"
    if filename.suffix in CODE_EXTENSIONS:
        return "code"
    return "other"


def review(records):
    """Bucket changed paths and return questions, not review verdicts."""
    groups = {name: [] for name in CATEGORIES}
    live_test_change = False
    live_doc_change = False
    removed_test = False
    for token, source, destination in records:
        status = token[0]
        current = source if destination is None else destination
        old_kind, new_kind = category(source), category(current)
        groups[new_kind].append({"status": status, "path": current, **({"from": source} if destination is not None else {})})
        if status == "R" and old_kind != new_kind:
            groups[old_kind].append({"status": "R", "path": source, "to": current})
        content_may_have_changed = status in ("A", "M", "T") or (status in ("R", "C") and token[1:] != "100")
        if new_kind == "tests" and content_may_have_changed:
            live_test_change = True
        if new_kind == "docs" and content_may_have_changed:
            live_doc_change = True
        if old_kind == "tests" and (status == "D" or (status == "R" and new_kind != "tests")):
            removed_test = True
    findings = []
    if groups["code"] and not live_test_change:
        findings.append({"id": "code-without-test-change", "question": "Which existing or new test exercises the changed behavior?"})
    if removed_test:
        findings.append({"id": "test-removed", "question": "What now covers the behavior exercised by the removed test?"})
    if groups["code"] and not live_doc_change:
        findings.append({"id": "code-without-doc-change", "question": "If behavior or setup changed, which docs or examples should be updated?"})
    return {"record_count": len(records), "groups": groups, "review_questions": findings}


def render_text(report):
    lines = [f"Changed records: {report['record_count']}"]
    for name in CATEGORIES:
        rows = report["groups"][name]
        if rows:
            lines.append(f"{name.capitalize()}:")
            for row in rows:
                path = json.dumps(row["path"], ensure_ascii=True)
                if "from" in row:
                    path = json.dumps(row["from"], ensure_ascii=True) + " -> " + path
                if "to" in row:
                    path += " -> " + json.dumps(row["to"], ensure_ascii=True)
                lines.append(f"  {row['status']} {path}")
    for finding in report["review_questions"]:
        lines.append(f"[{finding['id']}] {finding['question']}")
    if not report["review_questions"]:
        lines.append("No path-based review questions. This does not verify behavior or coverage.")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--file", type=Path, help="local NUL-delimited manifest; otherwise read stdin")
    source.add_argument("--demo", action="store_true", help="run the built-in synthetic example")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--strict", action="store_true", help="exit 1 when review questions remain")
    args = parser.parse_args(argv)
    try:
        if args.demo:
            raw = DEMO
        elif args.file is not None:
            with args.file.open("rb") as handle:
                raw = handle.read(LIMIT + 1)
        else:
            if sys.stdin.isatty():
                raise ValueError("pipe a name-status manifest, use --file, or try --demo")
            raw = sys.stdin.buffer.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("manifest is above the 4 MiB limit; review a smaller change")
        report = review(parse_manifest(raw))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Could not read change manifest: {exc}\n")
    print(json.dumps(report, ensure_ascii=True, indent=2) if args.format == "json" else render_text(report))
    return int(args.strict and bool(report["review_questions"]))


if __name__ == "__main__":
    raise SystemExit(main())
