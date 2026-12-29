#!/usr/bin/env node
import { spawnSync } from 'node:child_process';

const usage = 'node check.mjs [--repo DIR] --allow PATH [--allow PATH ...] [--require PATH ...] [--json]';

function parseArgs(args) {
  const options = { repo: '.', allow: [], require: [], json: false };
  while (args.length) {
    const flag = args.shift();
    if (flag === '--json') { options.json = true; continue; }
    if (!['--repo', '--allow', '--require'].includes(flag) || !args.length) throw new Error(usage);
    const value = args.shift();
    if (flag === '--repo') options.repo = value;
    else options[flag.slice(2)].push(rule(value));
  }
  if (!options.allow.length) throw new Error('Specify at least one --allow rule. ' + usage);
  return options;
}

function rule(path) {
  const directory = path.endsWith('/');
  const bare = directory ? path.slice(0, -1) : path;
  if (!bare || bare.includes('\\') || bare.includes('\0') ||
      bare.split('/').some(part => !part || part === '.' || part === '..' || part.toLowerCase() === '.git')) {
    throw new Error('Rules need a literal Git-root-relative file or directory: ' + JSON.stringify(path));
  }
  return { path, directory };
}
function matches(rule, path) {
  return rule.directory ? path.startsWith(rule.path) : path === rule.path;
}

function git(cwd, ...args) {
  // Never invoke a shell or any command supplied by a repository.
  const run = spawnSync('git', ['-C', cwd, '-c', 'core.fsmonitor=false', ...args], { maxBuffer: 16 * 1024 * 1024 });
  if (run.error) throw run.error;
  if (run.status !== 0) throw new Error(run.stderr.toString().trim() || 'Git failed.');
  return new TextDecoder('utf-8', { fatal: true }).decode(run.stdout);
}
function changes(repo) {
  const root = git(repo, 'rev-parse', '--show-toplevel').replace(/\r?\n$/, '');
  const output = git(root, '-c', 'status.renames=true', 'status', '--porcelain=v1', '-z',
    '--untracked-files=all', '--ignore-submodules=none');
  const items = output.split('\0');
  if (items.pop() !== '') throw new Error('Git returned an unterminated status response.');
  const result = [];
  for (let i = 0; i < items.length; i++) {
    const field = items[i];
    if (field.length < 4 || field[2] !== ' ') throw new Error('Unexpected Git status record.');
    const status = field.slice(0, 2);
    const path = field.slice(3);
    if (/[RC]/.test(status)) {
      // Porcelain v1 -z reports the destination first and original second.
      const original = items[++i];
      if (!original) throw new Error('Missing original path in rename/copy record.');
      result.push({ path, status, original });
    } else result.push({ path, status });
  }
  return result;
}

function main(args) {
  const json = args.includes('--json');
  if (args.includes('--help')) { console.log(usage); return 0; }
  try {
    const options = parseArgs(args);
    const records = changes(options.repo);
    const paths = [...new Set(records.flatMap(item => item.original ? [item.path, item.original] : [item.path]))].sort();
    const outsideScope = paths.filter(path => !options.allow.some(rule => matches(rule, path)));
    const missingRequired = options.require.filter(rule => !paths.some(path => matches(rule, path))).map(rule => rule.path);
    const passed = !outsideScope.length && !missingRequired.length;
    if (json) console.log(JSON.stringify({ passed, records, outsideScope, missingRequired }, null, 2));
    else {
      console.log(passed ? 'PASS: all observed changes are in scope.' : 'FAIL: scope requirements were not met.');
      for (const path of outsideScope) console.log('  outside scope: ' + JSON.stringify(path));
      for (const rule of missingRequired) console.log('  required change not present: ' + JSON.stringify(rule));
      console.log('  paths checked: ' + paths.length);
    }
    return passed ? 0 : 1;
  } catch (error) {
    if (json) console.log(JSON.stringify({ passed: false, error: error.message }));
    else console.error('Agent Rule Check: ' + error.message);
    return 2;
  }
}
process.exitCode = main(process.argv.slice(2));
