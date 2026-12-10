#!/usr/bin/env python3
"""Stream filter: masks secret values before they reach a Claude transcript.

Two layers:
1. Known values: SHA-256 hashes of every value from Infisical and local key
   files (built by hash-secrets.py). Only hashes are stored on disk.
2. Shapes: JWTs, passwords inside URLs, common provider key prefixes,
   private key blocks, and KEY/SECRET/TOKEN/PASSWORD=value assignments.
"""
import hashlib, os, re, sys

HASH_FILE = os.environ.get("TEACH_ONCE_HASHES", os.path.expanduser("~/.config/teach-once/hashes"))
MIN_LEN = 12

try:
    with open(HASH_FILE) as fh:
        KNOWN = {l.strip() for l in fh if l.strip()}
except OSError:
    KNOWN = set()

# Runs of characters a secret can be made of; values are also checked after
# splitting these runs on / . = so base64 and dotted tokens are covered.
RUN = re.compile(r"[A-Za-z0-9_\-+/=.~!*%#^$]{" + str(MIN_LEN) + ",}")
SUB = re.compile(r"[^/.=]{%d,}" % MIN_LEN)

SHAPES = [
    (re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"), "[REDACTED:jwt]"),
    (re.compile(r"(?<=://)([^/\s:@'\"]+):([^@\s'\"/]{4,})@"), r"\1:[REDACTED:url-password]@"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|$)", re.S), "[REDACTED:private-key]"),
    (re.compile(r"\b(sk|rk|pk)_(live|test)_[A-Za-z0-9]{16,}"), "[REDACTED:stripe-key]"),
    (re.compile(r"\b(whsec|sb_secret|sb_publishable)_[A-Za-z0-9+/=_-]{12,}"), "[REDACTED:secret]"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"), "[REDACTED:api-key]"),
    (re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|\bgithub_pat_[A-Za-z0-9_]{20,}"), "[REDACTED:github-token]"),
    (re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"), "[REDACTED:slack-token]"),
    (re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"), "[REDACTED:aws-key]"),
    (re.compile(r"\bphx_[A-Za-z0-9]{20,}"), "[REDACTED:posthog-key]"),
    (re.compile(r"(?i)(authorization:\s*(bearer|basic)\s+)[A-Za-z0-9._~+/=-]{12,}"), r"\1[REDACTED:auth-header]"),
    # Google OAuth: access tokens, and refresh tokens raw or URL-encoded
    (re.compile(r"\bya29\.[A-Za-z0-9_-]{20,}"), "[REDACTED:google-token]"),
    (re.compile(r"\b1(//|%2F%2F)0[A-Za-z0-9_-]{20,}"), "[REDACTED:google-token]"),
    # Secrets in URL parameters (query or fragment), whatever their length:
    # ?token=, #access_token=, &refresh_token=, &provider_refresh_token=,
    # ?code=, &state=, ?api_key=, ?sig=. Each parameter is matched on its own.
    (re.compile(r"(?i)([?&#](?:[a-z0-9_]*(?:token|secret|password|passwd|api_?key|signature)[a-z0-9_]*|code|state|sig)=)([^&#\s'\"<>]{4,})"), r"\1[REDACTED:url-param]"),
]


def h(s):
    return hashlib.sha256(s.encode()).hexdigest()


def mask_known(line):
    if not KNOWN:
        return line
    hits = set()
    for m in RUN.finditer(line):
        tok = m.group(0)
        if h(tok) in KNOWN:
            hits.add(tok)
            continue
        for sm in SUB.finditer(tok):
            if h(sm.group(0)) in KNOWN:
                hits.add(sm.group(0))
    for tok in sorted(hits, key=len, reverse=True):
        line = line.replace(tok, "[REDACTED:known-secret]")
    return line


# NAME_TOKEN=value style lines. Only values that look like keys are masked, so
# code such as `API_KEY = process.env.API_KEY` stays readable.
ASSIGN = re.compile(r"(?i)\b([A-Z0-9_]*(SECRET|TOKEN|PASSWORD|PASSWD|API_KEY|PRIVATE_KEY|ACCESS_KEY)[A-Z0-9_]*)(\s*[=:]\s*)(['\"]?)([^\s'\"&#]{%d,})" % MIN_LEN)


def keylike(v):
    if len(v) < 16 or "(" in v or "[REDACTED" in v or v.startswith(("process.", "os.", "$", "{", "env.", "self.", "this.")):
        return False
    has_digit = any(c.isdigit() for c in v)
    has_alpha = any(c.isalpha() for c in v)
    mixed = any(c.isupper() for c in v) and any(c.islower() for c in v)
    return has_alpha and (has_digit or mixed) and len(set(v)) >= 10


def _assign(m):
    if not keylike(m.group(5)):
        return m.group(0)
    return f"{m.group(1)}{m.group(3)}{m.group(4)}[REDACTED:assignment]"


def redact(line):
    line = mask_known(line)
    for rx, repl in SHAPES:
        line = rx.sub(repl, line)
    return ASSIGN.sub(_assign, line)


def main():
    out = sys.stdout.buffer
    for raw in iter(sys.stdin.buffer.readline, b""):
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            out.write(raw)  # binary output passes through untouched
            out.flush()
            continue
        out.write(redact(text).encode("utf-8"))
        out.flush()


if __name__ == "__main__":
    try:
        main()
    except (BrokenPipeError, KeyboardInterrupt):
        pass
