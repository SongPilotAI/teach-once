#!/usr/bin/env node
// Claude Code PreToolUse hook. Runs every rule in rules.mjs against the tool
// call the agent is about to make. Exit 2 blocks the call and shows the reason
// to the agent; anything else lets it through.
import { existsSync, readFileSync, realpathSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { rules } from './rules.mjs';

// Text a Write/Edit adds to a file, next to what it replaces, so a rule can
// tell "added a forbidden word" from "the word was already there".
export function introduced(tool, input) {
  if (tool === 'Write') {
    const before = existsSync(input.file_path) ? readFileSync(input.file_path, 'utf8') : '';
    return { before, after: input.content ?? '' };
  }
  if (tool === 'Edit') return { before: input.old_string ?? '', after: input.new_string ?? '' };
  if (tool === 'MultiEdit') {
    const edits = input.edits ?? [];
    return {
      before: edits.map((e) => e.old_string ?? '').join('\n'),
      after: edits.map((e) => e.new_string ?? '').join('\n'),
    };
  }
  return null;
}

// Heredoc bodies and quoted strings are data (commit messages, PR bodies, grep
// patterns), and a quoted glob never expands, so neither counts as a command.
// `sh -c '...'` payloads are commands, so they are returned for checking too.
function commandText(command) {
  const bodiless = command.replace(/(<<-?\s*['"]?(\w+)['"]?[^\n]*)\n[\s\S]*?\n\s*\2(?=\s|$)/g, '$1');
  const nested = [];
  let text = '';
  let quote = null;
  let quoted = '';
  for (let i = 0; i < bodiless.length; i++) {
    const c = bodiless[i];
    if (quote) {
      if (c === '\\' && quote === '"') quoted += bodiless[++i] ?? '';
      else if (c === quote) {
        if (/\b(ba|z)?sh\s+-\w*c\s*$/.test(text)) nested.push(quoted);
        text += "''";
        quote = null;
        quoted = '';
      } else quoted += c;
    } else if (c === '\\') text += bodiless[++i] === undefined ? '' : '_';
    else if (c === "'" || c === '"') quote = c;
    else text += c;
  }
  return { text, nested };
}

// Every simple command in a shell line, as words, with wrappers such as sudo,
// xargs and VAR=value prefixes removed. `cd x && rm *` gives [['cd','x'],['rm','*']].
export function commands(command) {
  const { text, nested } = commandText(command);
  const out = [];
  for (const segment of text.split(/&&|\|\||[;|\n()]/)) {
    const words = segment.trim().split(/\s+/).filter(Boolean);
    while (['sudo', 'xargs', 'command', 'npx', 'exec', 'env'].includes(words[0]) || /^(-|\w+=)/.test(words[0] ?? '')) {
      words.shift();
    }
    if (words.length) out.push(words);
  }
  for (const inner of nested) out.push(...commands(inner));
  return out;
}

export function check(event) {
  const tool = event.tool_name;
  const input = event.tool_input ?? {};
  const call = {
    tool,
    input,
    path: input.file_path ?? '',
    commands: tool === 'Bash' ? commands(input.command ?? '') : [],
    change: introduced(tool, input),
  };
  for (const rule of rules) {
    const reason = rule.check(call);
    if (reason) return `${reason} (rule: ${rule.name})`;
  }
  return null;
}

if (process.argv[1] && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  let event;
  try {
    event = JSON.parse(readFileSync(0, 'utf8'));
  } catch {
    process.exit(0);
  }
  const reason = check(event);
  if (reason) {
    process.stderr.write(`Blocked by guard: ${reason}\n`);
    process.exit(2);
  }
}
