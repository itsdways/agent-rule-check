import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

const cli = fileURLToPath(new URL('./check.mjs', import.meta.url));
function setup(t) {
  const cwd = mkdtempSync(join(tmpdir(), 'agent-scope-'));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  const put = (p, v='sample') => writeFileSync(join(cwd, p), v);
  const git = (...args) => {
    const run = spawnSync('git', ['-C', cwd, ...args], { encoding: 'utf-8' });
    assert.equal(run.status, 0, run.stderr);
  };
  git('init', '-q');
  mkdirSync(join(cwd, 'src'));
  mkdirSync(join(cwd, 'src-other'));
  put('README.md'); put('src/a.txt');
  git('add', '.');
  git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'Baseline');
  const check = (...args) => {
    const run = spawnSync(process.execPath, [cli, '--repo', cwd, '--json', ...args], { encoding: 'utf-8' });
    return [run.status, JSON.parse(run.stdout)];
  };
  return { put, git, check };
}

test('accepts allowed tracked and untracked paths, rejects lookalike directories', t => {
  const { put, check } = setup(t);
  put('src/a.txt', 'changed');
  put('src/space name.txt');
  assert.equal(check('--allow', 'src/')[0], 0);
  put('src-other/new.txt');
  const [status, output] = check('--allow', 'src/');
  assert.equal(status, 1);
  assert.deepEqual(output.outsideScope, ['src-other/new.txt']);
});
test('rename checks original and destination, including source leaving scope', t => {
  const { git, check } = setup(t);
  git('mv', 'README.md', 'src/copied.md');
  const [status, output] = check('--allow', 'src/');
  assert.equal(status, 1);
  assert.deepEqual(output.outsideScope, ['README.md']);
  assert.equal(output.records[0].original, 'README.md');
  assert.equal(output.records[0].path, 'src/copied.md');
});
test('required path and invalid rules have distinct statuses', t => {
  const { put, check } = setup(t);
  assert.equal(check('--allow','README.md','--require','README.md')[0],1);
  put('README.md', 'changed');
  assert.equal(check('--allow','README.md','--require','README.md')[0],0);
  assert.equal(check('--allow','../outside')[0],2);
});
test('Git preserves tabs and newlines in filenames', { skip: process.platform === 'win32' }, t => {
  const { put, check } = setup(t);
  const path = 'src/tab\tline\nname.txt';
  put(path);
  assert.equal(check('--allow','src/','--require',path)[0],0);
});
