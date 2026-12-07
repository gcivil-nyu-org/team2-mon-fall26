import test from 'node:test';
import assert from 'node:assert/strict';
import { EventEmitter, once } from 'node:events';
import { spawn } from 'node:child_process';
import { supervise } from '../src/supervisor.js';

const child = code => ({ command: process.execPath, args: ['-e', code] });
function tracked() {
  const children = [];
  return { children, spawnChild(command, args, options) {
    const process = spawn(command, args, { ...options, stdio: ['ignore', 'pipe', 'ignore'] });
    children.push(process);
    return process;
  } };
}

test('a failed process stops its sibling and preserves a nonzero container exit', async () => {
  const tracking = tracked();
  const code = await supervise([child('setInterval(() => {}, 1000)'), child('process.exit(7)')], { ...tracking, signals: new EventEmitter(), shutdownMs: 100 });
  assert.equal(code, 7);
  assert.equal(tracking.children.length, 2);
  assert.ok(tracking.children.every(child => child.exitCode !== null || child.signalCode !== null));
});

test('SIGTERM forwards shutdown to both processes and removes signal listeners', async () => {
  const tracking = tracked();
  const signals = new EventEmitter();
  const pending = supervise([child('setInterval(() => {}, 1000)'), child('setInterval(() => {}, 1000)')], { ...tracking, signals, shutdownMs: 100 });
  await Promise.all(tracking.children.map(child => once(child, 'spawn')));
  signals.emit('SIGTERM');
  assert.equal(await pending, 0);
  assert.equal(signals.listenerCount('SIGTERM'), 0);
  assert.ok(tracking.children.every(child => child.signalCode === 'SIGTERM'));
});

test('a process that ignores graceful shutdown is killed after the bounded timeout', async () => {
  const tracking = tracked();
  const signals = new EventEmitter();
  const pending = supervise([child("process.on('SIGTERM', () => {}); console.log('ready'); setInterval(() => {}, 1000)")], { ...tracking, signals, shutdownMs: 20 });
  await once(tracking.children[0].stdout, 'data');
  signals.emit('SIGTERM');
  assert.equal(await pending, 0);
  assert.equal(tracking.children[0].signalCode, 'SIGKILL');
});

test('a missing executable also shuts down the sibling process', async () => {
  const tracking = tracked();
  const code = await supervise([child('setInterval(() => {}, 1000)'), { command: '/nonexistent-connectnyc-service', args: [] }], { ...tracking, signals: new EventEmitter(), shutdownMs: 100 });
  assert.equal(code, 1);
  assert.notEqual(tracking.children[0].signalCode, null);
});
