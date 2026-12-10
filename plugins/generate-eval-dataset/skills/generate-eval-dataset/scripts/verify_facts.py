#!/usr/bin/env python3
"""Check that every supporting phrase of every question exists in its source texts.

usage: verify_facts.py questions.json sources.json

questions.json: list of {"id": 1, "question": "...", "sources": ["key"], "facts": ["verbatim phrase", ...]}
sources.json:   {"key": "/path/to/text-or-markdown-file"}

Matching ignores case, punctuation, whitespace and HTML entities, so line breaks,
double spaces and curly quotes do not cause false alarms. Exit code 1 if a phrase is missing.
"""
import html
import json
import re
import sys
from pathlib import Path


def squash(text: str) -> str:
    return re.sub(r"[\W_]+", "", html.unescape(text).lower())


def main(qpath: str, spath: str) -> int:
    questions = json.loads(Path(qpath).read_text(encoding="utf-8"))
    sources = json.loads(Path(spath).read_text(encoding="utf-8"))
    texts = {k: squash(Path(p).read_text(encoding="utf-8")) for k, p in sources.items()}
    checked, missing = 0, []
    for q in questions:
        keys = q.get("sources", [])
        unknown = [k for k in keys if k not in texts]
        if unknown:
            print(f"question {q.get('id')}: unknown source key(s) {unknown}")
            missing.append((q.get("id"), f"unknown source {unknown}"))
            continue
        for fact in q.get("facts", []):
            checked += 1
            if not any(squash(fact) in texts[k] for k in keys):
                missing.append((q.get("id"), fact))
    print(f"questions: {len(questions)}  facts checked: {checked}  not found: {len(missing)}")
    for qid, fact in missing:
        print(f"  NOT FOUND (question {qid}): {fact}")
    return 1 if missing else 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2]))
