// Your rules. Each one started as a correction you made to an agent.
//
// A rule gets a `call`:
//   call.tool      'Bash', 'Write', 'Edit', 'MultiEdit' or an MCP tool name
//   call.input     the raw tool input
//   call.path      the file being written or edited ('' for Bash)
//   call.commands  for Bash: each simple command as words, e.g. [['rm', '-rf', 'dist/*']]
//   call.change    for file edits: { before, after } text, or null
// Return a sentence telling the agent what to do instead, or null to allow.
// Write the reason for the agent: it reads it and usually fixes its own call.

const count = (text, re) => (text.match(re) ?? []).length;

export const rules = [
  {
    // The first rule we ever wrote. An agent ran `rm -f *` in a scratch folder
    // while its shell was sitting in one of our repos. One failed `cd` from
    // wiping uncommitted work from several agents.
    name: 'no-wildcard-rm',
    check: ({ commands }) =>
      commands.some((w) => w[0].split('/').pop() === 'rm' && w.slice(1).some((a) => /[*?]/.test(a)))
        ? 'Wildcard rm is not allowed. Delete named paths, or work in a fresh `mktemp -d` directory instead of cleaning one out.'
        : null,
  },
  {
    // Production database changes go through CI, never from an agent's shell.
    // Swap in whatever your team only lets CI run.
    name: 'ci-only-commands',
    check: ({ commands }) => {
      for (const w of commands) {
        const line = w.join(' ');
        if (/^supabase db push\b/.test(line) && !/--(local|dry-run)\b/.test(line)) {
          return 'Migrations are applied by CI when the PR merges. Never push them by hand; `--local` and `--dry-run` are fine.';
        }
        if (/^terraform apply\b/.test(line)) {
          return 'Infrastructure changes are applied by CI. Run `terraform plan` and put the plan in the PR.';
        }
      }
      return null;
    },
  },
  {
    // A name that must never reach customers: a white-label partner, a
    // codename, an unannounced product. Only counts words the edit adds, so
    // agents can still touch files that mention it for a good reason.
    name: 'no-private-names-in-user-facing-files',
    check: ({ path, change }) => {
      const PRIVATE = /acme-partner/gi; // replace with your own names
      const userFacing = /\/(src\/ui|public|docs\/api)\//.test(path);
      if (!change || !userFacing) return null;
      return count(change.after, PRIVATE) > count(change.before, PRIVATE)
        ? 'That name is private and must not appear in anything users see. Use the public wording instead.'
        : null;
    },
  },
];
