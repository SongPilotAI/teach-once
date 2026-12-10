#!/usr/bin/env bash
# PreToolUse hook for Bash: refuse command shapes that print secret values.
# A secret may be read into a variable with $(...) and passed on; it must not
# reach the command's output, because output lands in the agent's transcript.
cmd="$(jq -r '.tool_input.command // empty')"
[ -z "$cmd" ] && exit 0

# Only what runs outside any $(...) substitution can print
outside="$(printf '%s' "$cmd" | perl -0pe '1 while s/\$\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)//g')"

block() {
  echo "Blocked: $1. Read secrets into a variable with \$(...) and pass them on. To see which secrets exist, list names only, e.g. sed 's/=.*//' .env" >&2
  exit 2
}

# Whole-environment dumps
if printf '%s' "$outside" | grep -Eq '(^|[;&|][[:space:]]*)(env|printenv|export -p|set)[[:space:]]*($|[;&|])'; then
  block "this dumps environment variables, which may hold secrets"
fi

# Printing a .env file or a key file
if printf '%s' "$outside" | grep -Eq '(cat|head|tail|less|more|bat|xxd|strings)[^;&|]*(\.env(\.[a-z]+)?|\.pem|\.key|credentials)([[:space:]]|$)'; then
  printf '%s' "$outside" | grep -Eq '\.(example|sample|template)([[:space:]]|$)' || block "this prints a file that holds secrets"
fi

# Secret manager CLIs whose output is the values. Add yours.
if printf '%s' "$outside" | grep -Eq '(^|[;&|[:space:]])infisical[[:space:]]+(secrets|export)([[:space:]]|$)'; then
  printf '%s' "$outside" | grep -Eq "infisical[[:space:]]+secrets[[:space:]]+(folders|set|delete)|sed[[:space:]]+(-E[[:space:]]+)?['\"]s/=\.\*//" \
    || block "this infisical command prints secret values"
fi
if printf '%s' "$outside" | grep -Eq '(^|[;&|[:space:]])(doppler[[:space:]]+secrets|vault[[:space:]]+kv[[:space:]]+get|aws[[:space:]]+secretsmanager[[:space:]]+get-secret-value)'; then
  block "this prints secret values"
fi

exit 0
