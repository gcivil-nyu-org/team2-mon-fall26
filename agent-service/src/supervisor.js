import { spawn } from 'node:child_process';
import { pathToFileURL } from 'node:url';

// The deployment platform starts one container. Keep both essential processes
// under one lifecycle: a failed child makes the container fail and restart.
export function supervise(commands, { shutdownMs = 10000, signals = process, spawnChild = spawn } = {}) {
  return new Promise(resolve => {
    const children = new Set();
    let stopping = false;
    let exitCode = 0;
    let killTimer;
    const finish = () => {
      if (!stopping || children.size) return;
      clearTimeout(killTimer);
      signals.off('SIGTERM', onTerm);
      signals.off('SIGINT', onInt);
      resolve(exitCode);
    };
    const stop = (code, signal = 'SIGTERM') => {
      if (stopping) return;
      stopping = true;
      exitCode = code;
      for (const child of children) child.kill(signal);
      killTimer = setTimeout(() => {
        for (const child of children) child.kill('SIGKILL');
      }, shutdownMs);
      finish();
    };
    const onTerm = () => stop(0);
    const onInt = () => stop(0, 'SIGINT');
    signals.on('SIGTERM', onTerm);
    signals.on('SIGINT', onInt);
    for (const { command, args, env } of commands) {
      const child = spawnChild(command, args, { stdio: 'inherit', env: env || process.env });
      children.add(child);
      const exited = code => {
        if (!children.delete(child)) return;
        if (!stopping) stop(code || 1);
        finish();
      };
      child.once('exit', exited);
      child.once('error', () => exited(1));
    }
    if (!children.size) stop(1);
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  if (!process.env.AGENT_SERVICE_TOKEN) throw new Error('AGENT_SERVICE_TOKEN is required.');
  const code = await supervise([
    { command: process.execPath, args: ['/app/agent-service/src/server.js'], env: { ...process.env, AGENT_BIND_HOST: '127.0.0.1', PORT: '8090' } },
    { command: 'gunicorn', args: ['config.wsgi:application', '--bind', '0.0.0.0:8000', '--workers', '2', '--worker-class', 'gthread', '--threads', '4', '--timeout', '90', '--graceful-timeout', '8', '--access-logfile', '-'] },
  ]);
  process.exitCode = code;
}
