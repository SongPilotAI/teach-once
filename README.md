# teach-once

**Correct your AI coding agent once. Never again.**

[SongPilot](https://songpilot.ai) is a music career platform with 15 services. One engineer runs all of it, and AI agents write most of the code. The hard part wasn't getting agents to write code. It was getting them to stop making the same mistake twice.

This repo is the system we built for that. It works with Claude Code and takes about three minutes to set up.

## The ladder

On 1 October an agent ran `rm -f *` in a scratch folder while its shell was sitting inside one of our repos. One failed `cd` and it would have wiped uncommitted work from several agents. We told it no.

With most setups, that's where it ends, and next week a different agent does it again. Here, the correction climbs a ladder:

```
  correction ──▶ 1. MEMORY ──▶ 2. SHARED RULE ──▶ 3. GUARD
  "don't rm *"    a note this      every agent        a hook blocks the
                  agent reads      on the team        command before it
                  next time        loads it           runs, and says why
```

1. **Memory.** The correction becomes a one-fact file the agent reads in future sessions ([template](memory/TEMPLATE.md), [the real one](memory/examples/no-wildcard-rm.md)).
2. **Shared rule.** If an agent ignores the memory, the lesson moves into the instructions every agent loads.
3. **Guard.** If a script can check it, it becomes a rule in [`guard/rules.mjs`](guard/rules.mjs). The agent physically can't make the mistake, and the block message tells it what to do instead, so it usually fixes its own call and keeps going.

A [retro](retro/RETRO.md) closes the loop. It reads a finished session, finds every place you had to step in, and helps you decide which rung each lesson belongs on.

## What's in the box

| Path | What it does |
|------|--------------|
| `guard/` | A pre-tool hook that runs your rules on every shell command and file edit. Ships with three real ones: no wildcard `rm`, commands only CI may run, and private names that must never reach user-facing files. Tests included. |
| `hooks/block-secret-print.sh` | Refuses commands that would print secrets into the transcript: env dumps, `cat .env`, secret manager reads. |
| `hooks/block-secret-read.sh` | Refuses to open `.env`, key and credential files. |
| `hooks/redact-bash-output.sh` | Masks API keys, tokens, JWTs and private keys in command output before the agent sees it. Optionally learns your real values as hashes (`hash-secrets.py`), never storing the values. |
| `retro/` | `digest.py` reads a session transcript and lists every human turn with a proposed label (steer, accept, interrupt…). `RETRO.md` is the playbook. |
| `memory/` | The one-fact-per-file memory format, with the real `rm *` memory as an example. |

## Setup

Requires `node`, `python3`, `jq` and `perl`.

```bash
git clone https://github.com/SongPilotAI/teach-once .claude/teach-once
```

Merge [`settings.example.json`](settings.example.json) into your project's `.claude/settings.json`. Then check it:

```bash
node --test .claude/teach-once/guard/
```

Ask your agent to run `rm -rf build/*` and watch it get stopped and pick a safer way.

## Adding a rule

```js
{
  name: 'no-force-push-to-main',
  check: ({ commands }) =>
    commands.some((w) => w[0] === 'git' && w[1] === 'push' && w.includes('--force') && w.includes('main'))
      ? 'Never force-push main. Push a branch and open a PR.'
      : null,
},
```

Write the reason for the agent, not for a human: say what to do instead. Add a test next to it in `guard/guard.test.mjs`.

## Does it work?

From our own session logs, 1 October to 10 December 2026: the guards stopped agents **52 times**. That's 16 wildcard deletes and 36 commands that would have printed secrets into a transcript. Each one was a mistake nobody had to catch, from a lesson we only had to teach once.

## License

MIT. Built by the SongPilot team while building [SongPilot](https://songpilot.ai).
