# Session retro

Every time you correct an agent, there's a lesson in it. The retro finds those lessons in a finished session and files each one where it will prevent the next correction. Run it after a long session, or once a week. In Claude Code you can just say "run a retro using retro/RETRO.md".

## 1. Digest the session

```bash
python3 retro/digest.py --list        # recent sessions
python3 retro/digest.py [id-prefix]   # one session; default is the latest finished one
```

The digest lists every human turn with a proposed label, the tools the agent used just before it, and the start of the agent's last reply. Labels come from keyword matching, so check each one:

| Label | Means |
|-------|-------|
| **steer** | You corrected direction, scope, quality or tone, repeated an instruction, or rejected a result |
| **interrupt** | You stopped the agent mid-work. Counts as a steer unless you were only adding information |
| **pasted_error** | You pasted a failure. Counts as a steer when the agent had already said that thing worked |
| **accept** | Go-ahead, thanks, or approval |
| **question** / **neutral** | A new request, an answer, or information |

## 2. Find the cause of each steer

Open the transcript around each confirmed steer and put it in one bucket:

- **Missing knowledge**: nothing written down told the agent the rule or fact.
- **Ignored rule**: a memory or rule already said it, and the agent didn't follow it.
- **Judgment**: the rule was only implied (scope, tone, how much to ask first).

## 3. Climb the ladder

| Rung | Where it lives | When |
|------|----------------|------|
| 1. Memory | one file in your memory folder ([template](../memory/TEMPLATE.md)) | Missing knowledge or judgment |
| 2. Shared rule | your `CLAUDE.md`, or a skill every agent loads | The memory was ignored, or the lesson applies to every agent on the team |
| 3. Guard | a rule in [`guard/rules.mjs`](../guard/rules.mjs) with a test | A script can check it: a command, a path, a word |

Move a lesson up a rung when the rung below didn't hold. Once the guard covers it, trim the memory down to whatever the guard can't check.

## 4. Keep score

Add a row to a scoreboard file outside the repo:

```
| date | session | turns | steers | steer rate | top cause |
```

The trend matters more than any one number.

## Never

- Never commit transcript text or digests. Lessons go into memory and rules in your own words.
- Never treat a keyword label as a verdict without reading the turn.
