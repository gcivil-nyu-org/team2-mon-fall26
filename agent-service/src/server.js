import http from 'node:http';
import { timingSafeEqual } from 'node:crypto';
import { pathToFileURL } from 'node:url';
import { runAgent } from './runtime.js';
import { RADII, categories } from './backend.js';

export function readConfig(env = process.env) {
  const config = {
    token: env.AGENT_SERVICE_TOKEN || '',
    apiKey: env.DEEPSEEK_API_KEY?.trim() || '',
    model: env.DEEPSEEK_MODEL || 'deepseek-flash',
    deepseekUrl: env.DEEPSEEK_BASE_URL || 'https://api.deepseek.com',
    djangoUrl: env.DJANGO_API_URL || 'http://web:8000',
    djangoHost: env.DJANGO_API_HOST || 'localhost',
    djangoBehindHttpsProxy: env.DJANGO_BEHIND_HTTPS_PROXY === '1',
    port: Number(env.PORT || 8090),
    bindHost: env.AGENT_BIND_HOST || '127.0.0.1',
  };
  const provider = new URL(config.deepseekUrl);
  if (provider.origin !== 'https://api.deepseek.com' || !['/', '/v1', '/v1/'].includes(provider.pathname) || provider.search || provider.username || provider.password) throw new Error('DEEPSEEK_BASE_URL must use the official DeepSeek API.');
  const django = new URL(config.djangoUrl);
  if (!['http:', 'https:'].includes(django.protocol) || django.username || django.password || django.search || django.hash) throw new Error('DJANGO_API_URL must be an HTTP service origin.');
  if (!/^[a-zA-Z0-9.:[\]-]+$/.test(config.djangoHost)) throw new Error('Invalid DJANGO_API_HOST.');
  if (!Number.isInteger(config.port) || config.port < 1 || config.port > 65535) throw new Error('Invalid PORT.');
  if (!['127.0.0.1', '0.0.0.0'].includes(config.bindHost)) throw new Error('Invalid AGENT_BIND_HOST.');
  return config;
}

export function validateRequest(body) {
  const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
  const only = (value, keys) => object(value) && Object.keys(value).every(key => keys.includes(key));
  const content = value => typeof value === 'string' && value.trim().length > 0 && value.length <= 2000;
  if (!only(body, ['message', 'history', 'context']) || !content(body.message)) throw new Error('Provide a message of 1–2000 characters.');
  const history = body.history ?? [];
  const context = body.context ?? {};
  if (!Array.isArray(history) || history.length > 12 || history.some(item => !only(item, ['role', 'content']) || !['user', 'assistant'].includes(item.role) || !content(item.content))) throw new Error('History must contain at most 12 user or assistant messages of 1–2000 characters.');
  if (!only(context, ['hotspot_id', 'location_choice', 'previous_search']) || ('hotspot_id' in context && (!Number.isSafeInteger(context.hotspot_id) || context.hotspot_id < 1))) throw new Error('Invalid search context.');
  for (const key of ['location_choice', 'previous_search']) {
    if (!(key in context)) continue;
    const choice = context[key];
    const fields = ['query', 'candidate_id'];
    if (key === 'previous_search') fields.push('radius_m', 'category');
    if (!only(choice, fields) || !content(choice.query) || choice.query.length > 100
      || typeof choice.candidate_id !== 'string' || !/^(?:(?:place|hotspot):[0-9]{1,19}|geo:[a-f0-9]{64}:[0-4]|crossing:[a-f0-9]{16})$/.test(choice.candidate_id)
      || ('radius_m' in choice && !RADII.includes(choice.radius_m))
      || ('category' in choice && (choice.category === 'all' || !categories.includes(choice.category)))
      || !history.some(item => item.role === 'user')) throw new Error('Choose a location from your previous search.');
  }
  return { message: body.message.trim(), history, context };
}

function authorized(request, token) {
  if (!token) return false;
  const actual = Buffer.from(request.headers.authorization || '');
  const expected = Buffer.from(`Bearer ${token}`);
  return actual.length === expected.length && timingSafeEqual(actual, expected);
}

function json(response, status, body) {
  response.writeHead(status, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
  response.end(JSON.stringify(body));
}

export function createServer({ config = readConfig(), run = runAgent, fetchImpl, streamFn, maxConcurrent = 4 } = {}) {
  let active = 0;
  const server = http.createServer(async (request, response) => {
    if (!authorized(request, config.token)) { json(response, 401, { error: 'Unauthorized.' }); return; }
    if (request.method === 'GET' && request.url === '/health') {
      json(response, 200, { available: true, configured: Boolean(config.apiKey), mode: config.apiKey ? 'ai' : 'search', provider: 'DeepSeek' }); return;
    }
    if (request.method !== 'POST' || request.url !== '/run') { json(response, 404, { error: 'Not found.' }); return; }
    if (active >= maxConcurrent) { response.setHeader('Retry-After', '5'); json(response, 429, { error: 'The agent is busy. Please retry shortly.' }); return; }
    if (!/^application\/json(?:;|$)/i.test(request.headers['content-type'] || '')) { json(response, 415, { error: 'Use application/json.' }); return; }
    if (Number(request.headers['content-length']) > 20 * 1024) { json(response, 413, { error: 'The request exceeds 20 KB.' }); return; }
    active++;
    let heartbeat;
    const controller = new AbortController();
    const onClose = () => controller.abort(new Error('Client disconnected.'));
    response.on('close', onClose);
    try {
      const chunks = [];
      let bytes = 0;
      for await (const chunk of request) {
        bytes += chunk.length;
        if (bytes > 20 * 1024) { json(response, 413, { error: 'The request exceeds 20 KB.' }); return; }
        chunks.push(chunk);
      }
      let body;
      try { body = validateRequest(JSON.parse(Buffer.concat(chunks).toString('utf8'))); }
      catch (error) { json(response, 400, { error: error instanceof SyntaxError ? 'Invalid JSON.' : error.message }); return; }
      response.writeHead(200, { 'Content-Type': 'text/event-stream; charset=utf-8', 'Cache-Control': 'no-cache, no-transform', Connection: 'keep-alive', 'X-Accel-Buffering': 'no' });
      response.flushHeaders();
      const emit = (event, data) => {
        if (!controller.signal.aborted && !response.destroyed && !response.writableEnded) {
          if (response.writableLength > 1_000_000) { controller.abort(new Error('Slow client.')); response.destroy(); return; }
          response.write(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`);
        }
      };
      heartbeat = setInterval(() => { if (!response.destroyed) response.write(': heartbeat\n\n'); }, 10000);
      heartbeat.unref();
      await run(body, { config, emit, signal: controller.signal, fetchImpl, streamFn });
    } catch {
      if (!response.headersSent) json(response, 400, { error: 'The request could not be read.' });
      else if (!response.destroyed) response.write(`event: error\ndata: ${JSON.stringify({ message: 'The agent request could not finish. Please retry.', retryable: true })}\n\n`);
    } finally {
      clearInterval(heartbeat);
      controller.abort();
      response.off('close', onClose);
      if (!response.writableEnded) response.end();
      active--;
    }
  });
  server.requestTimeout = 15000;
  server.headersTimeout = 10000;
  server.keepAliveTimeout = 5000;
  return server;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const config = readConfig();
  if (!config.token) throw new Error('AGENT_SERVICE_TOKEN is required.');
  createServer({ config }).listen(config.port, config.bindHost, () => console.log(`ConnectNYC agent listening on ${config.bindHost}:${config.port} (${config.apiKey ? 'ai' : 'search'} mode).`));
}
