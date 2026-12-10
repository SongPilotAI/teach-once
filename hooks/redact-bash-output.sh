#!/usr/bin/env bash
# PreToolUse hook for Bash: rewrite the command so its stdout and stderr pass
# through redact-secrets.py, masking secret values before the agent sees them.
# Runs after block-secret-print.sh, which refuses known leaky shapes outright.
input="$(cat)"
cmd="$(printf '%s' "$input" | jq -r '.tool_input.command // empty')"
[ -z "$cmd" ] && exit 0
case "$cmd" in *__sg_o*) exit 0 ;; esac  # already wrapped
R="$(cd "$(dirname "$0")" && pwd)/redact-secrets.py"
# Save the real fds, filter both streams, and on exit restore the fds and wait
# for the filters to flush so no output is lost.
wrapped="exec {__sg_o}>&1 {__sg_e}>&2
exec > >(python3 '$R'); __sg_p1=\$!
exec 2> >(python3 '$R' >&2); __sg_p2=\$!
trap 'exec 1>&\$__sg_o 2>&\$__sg_e; wait \$__sg_p1 \$__sg_p2 2>/dev/null' EXIT
$cmd"
printf '%s' "$input" | jq -c --arg c "$wrapped" '{
  hookSpecificOutput: { hookEventName: "PreToolUse", updatedInput: (.tool_input + {command: $c}) }
}'
