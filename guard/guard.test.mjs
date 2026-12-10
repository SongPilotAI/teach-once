// Run: node --test guard/
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { check } from './guard.mjs';

const bash = (command) => check({ tool_name: 'Bash', tool_input: { command } });
const edit = (file_path, old_string, new_string) =>
  check({ tool_name: 'Edit', tool_input: { file_path, old_string, new_string } });

test('wildcard rm is blocked, named paths and quoted patterns are not', () => {
  assert.ok(bash('rm -rf dist/*'));
  assert.ok(bash('cd x && sudo rm *.log'));
  assert.ok(bash('ls | xargs rm -f tmp?'));
  assert.ok(bash('/bin/rm a*'));
  assert.ok(bash(`bash -c 'rm -rf x/*'`));
  assert.ok(bash('rm "$DIR"/*'));
  assert.equal(bash('rm -rf dist build'), null);
  assert.equal(bash(`find . -name '*.log' -delete`), null);
  assert.equal(bash(`git rm --cached "*.env"`), null);
  assert.equal(bash(`gh pr create --body "rm -rf x/* is blocked"`), null);
  assert.equal(bash("cat > s.sh <<'EOF'\nrm -f build/*.o\nEOF"), null);
});

test('CI-only commands are blocked unless local or a dry run', () => {
  assert.ok(bash('supabase db push --linked'));
  assert.ok(bash('cd app && SUPABASE_ACCESS_TOKEN=x npx supabase db push'));
  assert.ok(bash('terraform apply -auto-approve'));
  assert.equal(bash('supabase db push --local'), null);
  assert.equal(bash('terraform plan'), null);
});

test('private names are blocked only when an edit adds them to user-facing files', () => {
  assert.ok(edit('/repo/src/ui/Footer.tsx', 'Our partner', 'Acme-Partner'));
  assert.equal(edit('/repo/src/ui/Footer.tsx', 'acme-partner', 'acme-partner '), null);
  assert.equal(edit('/repo/server/partner.ts', '', 'acme-partner'), null);
});

test('the reason names the rule', () => {
  assert.match(bash('rm *'), /rule: no-wildcard-rm/);
});
