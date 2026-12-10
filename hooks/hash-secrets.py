#!/usr/bin/env python3
"""Teach redact-secrets.py your real secret values without storing them.

Reads dotenv-style lines (NAME=value) on stdin and appends the SHA-256 of each
value to ~/.config/teach-once/hashes (or $TEACH_ONCE_HASHES). Only hashes are
written. Example:  python3 hooks/hash-secrets.py < .env
"""
import hashlib, os, sys

path = os.environ.get("TEACH_ONCE_HASHES", os.path.expanduser("~/.config/teach-once/hashes"))
os.makedirs(os.path.dirname(path), exist_ok=True)
seen = {l.strip() for l in open(path)} if os.path.exists(path) else set()
added = 0
with open(path, "a") as out:
    for line in sys.stdin:
        name, sep, value = line.strip().partition("=")
        value = value.strip().strip("'\"")
        if not sep or name.startswith("#") or len(value) < 12:
            continue
        h = hashlib.sha256(value.encode()).hexdigest()
        if h not in seen:
            out.write(h + "\n")
            seen.add(h)
            added += 1
os.chmod(path, 0o600)
print(f"{added} new hashes in {path}")
