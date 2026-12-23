import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.dirname(fileURLToPath(import.meta.url));
const publicRoot = path.join(root, 'public');
const port = Number(process.env.PORT) || 3000;
const model = process.env.OPENAI_MODEL || 'gpt-6-luna';

const planSchema = {
  type: 'object', additionalProperties: false,
  properties: {
    destination: { type: 'string' },
    subtitle: { type: 'string' },
    intro: { type: 'string' },
    bestFor: { type: 'string' },
    days: {
      type: 'array', items: {
        type: 'object', additionalProperties: false,
        properties: {
          day: { type: 'integer' }, title: { type: 'string' }, area: { type: 'string' },
          highlights: { type: 'string' },
          items: {
            type: 'array', items: {
              type: 'object', additionalProperties: false,
              properties: {
                time: { type: 'string' }, type: { type: 'string', enum: ['spot', 'meal', 'break', 'move'] },
                title: { type: 'string' }, description: { type: 'string' },
                transit: { type: 'string' }, costYen: { type: 'integer' }
              }, required: ['time', 'type', 'title', 'description', 'transit', 'costYen']
            }
          }
        }, required: ['day', 'title', 'area', 'highlights', 'items']
      }
    },
    budget: {
      type: 'object', additionalProperties: false,
      properties: {
        transport: { type: 'integer' }, lodging: { type: 'integer' }, food: { type: 'integer' },
        activities: { type: 'integer' }, other: { type: 'integer' }, total: { type: 'integer' }, note: { type: 'string' }
      }, required: ['transport', 'lodging', 'food', 'activities', 'other', 'total', 'note']
    },
    tips: { type: 'array', items: { type: 'string' } }
  }, required: ['destination', 'subtitle', 'intro', 'bestFor', 'days', 'budget', 'tips']
};

function sendJson(res, status, value) {
  const body = JSON.stringify(value);
  res.writeHead(status, { 'content-type': 'application/json; charset=utf-8', 'content-length': Buffer.byteLength(body), 'cache-control': 'no-store' });
  res.end(body);
}

function requestError(message, status = 400) {
  const error = new Error(message);
  error.status = status;
  return error;
}

async function readJson(req) {
  let body = '';
  for await (const chunk of req) {
    body += chunk;
    if (Buffer.byteLength(body) > 20_000) throw requestError('入力が大きすぎます。', 413);
  }
  try { return JSON.parse(body || '{}'); }
  catch { throw requestError('入力データを読み取れませんでした。'); }
}

function cleanInput(body) {
  if (!body || typeof body !== 'object' || Array.isArray(body)) throw requestError('入力内容をご確認ください。');
  const text = (value, max = 100) => typeof value === 'string' ? value.trim().slice(0, max) : '';
  const days = Number(body.days);
  const travelerCount = Number(body.travelerCount);
  const budget = Number(body.budget);
  const interests = Array.isArray(body.interests) ? body.interests.slice(0, 8).map(v => text(v, 30)) : [];
  if (!Number.isInteger(days) || days < 1 || days > 10) throw requestError('旅行日数は1〜10日で指定してください。');
  if (!Number.isInteger(travelerCount) || travelerCount < 1 || travelerCount > 12) throw requestError('人数は1〜12人で指定してください。');
  if (!Number.isFinite(budget) || budget < 5000 || budget > 5_000_000) throw requestError('予算は5,000〜5,000,000円で指定してください。');
  return {
    destination: text(body.destination), origin: text(body.origin), days, budget, travelerCount,
    month: text(body.month, 20), companion: text(body.companion, 30), pace: text(body.pace, 30),
    interests, theme: text(body.theme, 80)
  };
}

async function createPlan(input) {
  if (!process.env.OPENAI_API_KEY) {
    const err = new Error('APIキーが設定されていません。.env に OPENAI_API_KEY を設定してください。');
    err.status = 503;
    throw err;
  }
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 90_000);
  try {
    const response = await fetch('https://api.openai.com/v1/responses', {
      method: 'POST', signal: controller.signal,
      headers: { authorization: `Bearer ${process.env.OPENAI_API_KEY}`, 'content-type': 'application/json' },
      body: JSON.stringify({
        model,
        instructions: `あなたは日本旅行に詳しい、気配りのできる旅行プランナーです。ユーザーの条件に合う実現しやすい日本国内旅行を日本語で提案してください。出力は指定されたJSONスキーマに従ってください。指定先が空欄なら、予算・季節・興味に合う行き先を一つ選んで理由を説明してください。日ごとの移動は地域をまとめ、無理のない順序にします。各日には観光、食事、休憩を適宜含め、移動時間をtransitに記載します。飲食店や施設の営業状況・料金を断定せず、目安として書き、最新情報の確認を促してください。予算は入力額を大きく超えない現実的な概算にし、入力された人数分の合計円で記載してください。costYenはその項目の1人あたり概算円です。候補地の紹介だけで終わらず、日程数ちょうどのプランを作成してください。`,
        input: [{ role: 'user', content: JSON.stringify(input) }],
        text: { format: { type: 'json_schema', name: 'japan_travel_plan', strict: true, schema: planSchema } },
        max_output_tokens: 6000
      })
    });
    const result = await response.json();
    if (!response.ok) {
      console.error('OpenAI API error:', response.status, result?.error?.message || 'unknown');
      const err = new Error(response.status === 401 ? 'APIキーを確認してください。' : response.status === 429 ? 'APIの利用上限に達したようです。しばらくしてから再度お試しください。' : 'プランを作成できませんでした。API設定と利用状況をご確認ください。');
      err.status = response.status === 401 ? 401 : 502;
      throw err;
    }
    const outputText = result.output?.flatMap(item => item.content || []).find(item => item.type === 'output_text')?.text;
    if (!outputText) throw new Error('AIからプランを受け取れませんでした。もう一度お試しください。');
    return JSON.parse(outputText);
  } finally {
    clearTimeout(timeout);
  }
}

const mime = { '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.svg': 'image/svg+xml' };

const server = createServer(async (req, res) => {
  const url = new URL(req.url, `http://${req.headers.host || 'localhost'}`);
  if (req.method === 'POST' && url.pathname === '/api/plan') {
    try {
      const body = await readJson(req);
      const input = cleanInput(body);
      const plan = await createPlan(input);
      sendJson(res, 200, { plan });
    } catch (error) {
      const status = error.status || (error.name === 'AbortError' ? 504 : 502);
      sendJson(res, status, { error: error.name === 'AbortError' ? '応答に時間がかかっています。もう一度お試しください。' : error.message || 'リクエストに失敗しました。' });
    }
    return;
  }
  if (req.method !== 'GET' && req.method !== 'HEAD') return sendJson(res, 405, { error: 'Method not allowed' });
  let pathname;
  try { pathname = decodeURIComponent(url.pathname); } catch { return sendJson(res, 400, { error: 'Invalid path' }); }
  if (pathname === '/') pathname = '/index.html';
  const file = path.resolve(publicRoot, `.${pathname}`);
  if (!file.startsWith(`${publicRoot}${path.sep}`)) return sendJson(res, 403, { error: 'Forbidden' });
  try {
    const data = await readFile(file);
    res.writeHead(200, { 'content-type': mime[path.extname(file)] || 'application/octet-stream', 'cache-control': 'no-cache' });
    if (req.method === 'HEAD') return res.end();
    res.end(data);
  } catch {
    sendJson(res, 404, { error: 'Not found' });
  }
});

server.listen(port, '0.0.0.0', () => console.log(`旅の余白 is running at http://0.0.0.0:${port}`));
