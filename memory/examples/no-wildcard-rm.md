---
name: no-wildcard-rm
description: Never run wildcard deletes (rm *, rm -rf dir/*); use a fresh mktemp directory instead of cleaning one out
type: feedback
---

An agent ran a scratch test as `cd <scratch> && mkdir -p hls && cd hls && rm -f * && ...` while its shell was in one of our repos. The correction: "Don't rm * in that repo."

**Why:** the workspace holds many repos with uncommitted work from several agents running at once. A wildcard delete is one failed or mistyped `cd` away from wiping files git can't bring back.

**How to apply:** never put `rm *`, `rm -rf <dir>/*` or other glob deletes in a command. For scratch work, create a fresh directory with `mktemp -d` and write into it, so nothing needs cleaning out. When something must be deleted, name the exact path.

<!-- This memory was later promoted to the guard: see the no-wildcard-rm rule in guard/rules.mjs. -->
