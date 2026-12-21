// Tiny receiver for the collection tests: checks WhatsApp webhooks' X-Hub-Signature-256 like a customer's server should,
// and records SMS delivery reports (GET /dlr?status=...&messageid=...).
import http from 'node:http';
import { createHmac, timingSafeEqual } from 'node:crypto';
const SECRET = process.env.SECRET ?? 'mock-signing-secret';
let ok = 0, bad = 0;
const dlr = [];
http.createServer((req, res) => {
  const chunks = []; req.on('data', (c) => chunks.push(c));
  req.on('end', () => {
    const body = Buffer.concat(chunks);
    if (req.url === '/stats') { res.end(JSON.stringify({ ok, bad, dlr })); return; }
    if (req.method === 'GET' && req.url.startsWith('/dlr?')) { dlr.push(Object.fromEntries(new URL(req.url, 'http://x').searchParams)); res.end('ok'); return; }
    const want = 'sha256=' + createHmac('sha256', SECRET).update(body).digest('hex');
    const got = String(req.headers['x-hub-signature-256'] ?? '');
    const valid = got.length === want.length && timingSafeEqual(Buffer.from(got), Buffer.from(want));
    valid ? ok++ : bad++;
    res.writeHead(valid ? 200 : 401); res.end();
  });
}).listen(Number(process.env.PORT ?? 8799), '127.0.0.1');
