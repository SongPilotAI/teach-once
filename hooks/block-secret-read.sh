#!/usr/bin/env bash
# PreToolUse hook for Read/Grep: refuse to open files that hold secret values.
# Bash output can be masked (redact-bash-output.sh); a Read cannot, so it is
# blocked instead.
p="$(jq -r '.tool_input.file_path // .tool_input.path // empty')"
[ -z "$p" ] && exit 0
case "$p" in
  *.example|*.sample|*.template) exit 0 ;;
  */.env|*/.env.*|*/.netrc|*/.npmrc|*/.pypirc|*/.ssh/id_*|*/.aws/credentials|*/.docker/config.json|*/.kube/config|*.pem|*.key)
    echo "Blocked: $p holds secret values. To see which names it defines, run: sed 's/=.*//' $p" >&2
    exit 2 ;;
esac
exit 0
