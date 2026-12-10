#!/usr/bin/env python3
"""Digest a Claude Code session transcript for a retro (see retro/RETRO.md).

Prints a compact, redacted markdown digest: each human turn with what the
assistant did just before it and a proposed reaction label, plus tool, skill,
subagent and error counts. Labels are heuristics for the retro to confirm or
overturn, never a verdict.

Usage:
  digest.py                 # latest finished session for the current directory
  digest.py --list          # recent sessions with titles
  digest.py <id-prefix|path>
Set CLAUDE_PROJECT_DIR to digest sessions from another project folder.
"""
import collections
import json
import os
import re
import sys
from pathlib import Path

INTERRUPT = "[Request interrupted by user"
CONTINUED = "This session is being continued from a previous conversation"
SECRET = re.compile(
    r"(sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9._-]+"
    r"|[A-Fa-f0-9]{32,}|[A-Za-z0-9+/]{40,}={0,2})"
)
CHANNEL = re.compile(r"</?channel[^>]*>|<@!?\d+>")
PASTED = re.compile(r"<pasted_content[^>]*>(.*?)</pasted_content[^>]*>", re.S)
STEER = re.compile(
    r"\b(no|nope|don'?t|didn'?t|stop|instead|wrong|not what|why did|why are|you missed|"
    r"undo|revert|that'?s not|i said|i asked|again|still|shouldn'?t|never)\b",
    re.I,
)
ACCEPT = re.compile(
    r"^\W*(ok(ay)?|yes|yep|yeah|go|go ahead|do it|lgtm|perfect|great|nice|thanks|merged|"
    r"continue|ship it|sounds good|works|it worked)\b",
    re.I,
)
# Messages some clients inject as user turns (scheduled tasks, other agents).
AUTOMATED = ("[T3 Code:",)
ERRORISH = re.compile(r"(error|exception|traceback|failed|fatal|\bat .+:\d+)", re.I)


def project_dir():
    root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    return Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", root)


def load(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(b.get("text", "") for b in content if b.get("type") == "text")
    return ""


def clean(text, limit=240):
    text = PASTED.sub(lambda m: f"[pasted {len(m.group(1))} chars]", text)
    text = SECRET.sub("[redacted]", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


def source(row):
    """'typed' for a person at the keyboard, 'discord' for channel messages, else None.

    Some clients mark typed turns with origin kind 'human', others leave origin
    empty, so an empty origin counts too. Tool results, task notifications and
    messages from other agent sessions are not human turns.
    """
    if row.get("type") != "user" or row.get("isSidechain") or row.get("isMeta"):
        return None
    kind = (row.get("origin") or {}).get("kind")
    if kind == "channel":
        return "discord"
    if kind not in (None, "human"):
        return None
    text = text_of(row.get("message", {}).get("content")).strip()
    if not text or text.startswith((CONTINUED, "<", "Caveat:", INTERRUPT, *AUTOMATED)):
        return None
    return "typed"


def label(text, interrupted):
    if interrupted:
        return "interrupt"
    if any(ERRORISH.search(body) for body in PASTED.findall(text)):
        return "pasted_error"
    if STEER.search(text):
        return "steer"
    if ACCEPT.search(text):
        return "accept"
    if text.rstrip().endswith("?"):
        return "question"
    return "neutral"


def sessions():
    files = sorted(project_dir().glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    for path in files:
        title, last = "", ""
        for row in load(path):
            if row.get("type") == "ai-title":
                title = row.get("aiTitle", "")
            elif row.get("type") == "last-prompt":
                last = row.get("lastPrompt", "")
        yield path, title, last


def resolve(arg):
    if arg and os.path.isfile(arg):
        return Path(arg)
    # With no argument, skip the newest transcript (the session running the
    # retro) and sessions without a human turn.
    for i, (path, _, _) in enumerate(sessions()):
        if arg and path.stem.startswith(arg):
            return path
        if not arg and i > 0 and any(source(r) for r in load(path)):
            return path
    sys.exit(f"No session found for {arg or 'latest'} in {project_dir()}")


def digest(path):
    rows = load(path)
    tools, skills, agents = collections.Counter(), collections.Counter(), collections.Counter()
    errors, compactions, turns = 0, 0, []
    since = collections.Counter()  # tools used since the last human turn
    last_reply, interrupted = "", False
    stamps = [r["timestamp"] for r in rows if r.get("timestamp")]

    for row in rows:
        msg = row.get("message") if isinstance(row.get("message"), dict) else {}
        content = msg.get("content")
        if row.get("type") == "assistant" and not row.get("isSidechain") and isinstance(content, list):
            for block in content:
                if block.get("type") == "tool_use":
                    name, inp = block.get("name", "?"), block.get("input") or {}
                    tools[name] += 1
                    since[name] += 1
                    if name == "Skill":
                        skills[inp.get("skill", "?")] += 1
                    if name == "Agent":
                        agents[inp.get("subagent_type") or "general-purpose"] += 1
                elif block.get("type") == "text" and block.get("text", "").strip():
                    last_reply = block["text"]
        elif row.get("type") == "user":
            raw = text_of(content)
            if isinstance(content, list):
                errors += sum(1 for b in content if b.get("type") == "tool_result" and b.get("is_error"))
            if raw.startswith(INTERRUPT):
                interrupted = True
            elif raw.startswith(CONTINUED):
                compactions += 1
            elif source(row):
                raw = CHANNEL.sub("", raw)
                text = ("[discord] " if source(row) == "discord" else "") + clean(raw)
                turns.append({
                    "n": len(turns) + 1,
                    "label": label(raw, interrupted) if turns else "opener",
                    "text": text,
                    "after_tools": ", ".join(f"{k}×{v}" for k, v in since.most_common(5)) or "-",
                    "after_reply": clean(last_reply, 160) or "-",
                })
                since.clear()
                interrupted = False

    labels = collections.Counter(t["label"] for t in turns)
    reacted = sum(labels.values()) - labels["opener"]
    steer = labels["steer"] + labels["interrupt"]
    out = [
        f"# Digest {path.stem}",
        f"- span: {stamps[0] if stamps else '?'} → {stamps[-1] if stamps else '?'}",
        f"- human turns: {len(turns)} · proposed labels: {dict(labels)}",
        f"- proposed steer rate: {steer}/{reacted}" + (f" = {steer / reacted:.0%}" if reacted else ""),
        f"- compactions: {compactions} · tool errors: {errors}",
        f"- tools: {dict(tools.most_common(12))}",
        f"- skills: {dict(skills) or '-'}",
        f"- subagents: {dict(agents) or '-'}",
        "",
        "## Turns (label is a proposal)",
        "",
    ]
    for t in turns:
        out.append(f"{t['n']}. **{t['label']}** — {t['text']}")
        if t["n"] > 1:
            out.append(f"   - before it: tools {t['after_tools']} · said: {t['after_reply']}")
    return "\n".join(out)


def main(argv):
    if "--list" in argv:
        for i, (path, title, last) in enumerate(sessions()):
            if i == 10:
                break
            print(f"{path.stem[:8]}  {title or '-'}  | last: {clean(last, 80)}")
        return
    print(digest(resolve(argv[0] if argv else None)))


if __name__ == "__main__":
    main(sys.argv[1:])
