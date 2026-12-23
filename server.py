"""Small standard-library server for the travel planner and OpenAI Responses API."""
import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"


def load_env_file():
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name, value = name.strip(), value.strip().strip('"').strip("'")
        if name and name not in os.environ:
            os.environ[name] = value


load_env_file()
os.chdir(PUBLIC)

PLAN_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "destination": {"type": "string"}, "subtitle": {"type": "string"},
        "intro": {"type": "string"}, "bestFor": {"type": "string"},
        "days": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "properties": {
                "day": {"type": "integer"}, "title": {"type": "string"},
                "area": {"type": "string"}, "highlights": {"type": "string"},
                "items": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False,
                    "properties": {
                        "time": {"type": "string"},
                        "type": {"type": "string", "enum": ["spot", "meal", "break", "move"]},
                        "title": {"type": "string"}, "description": {"type": "string"},
                        "transit": {"type": "string"}, "costYen": {"type": "integer"},
                    },
                    "required": ["time", "type", "title", "description", "transit", "costYen"],
                }},
            },
            "required": ["day", "title", "area", "highlights", "items"],
        }},
        "budget": {"type": "object", "additionalProperties": False,
            "properties": {
                "transport": {"type": "integer"}, "lodging": {"type": "integer"},
                "food": {"type": "integer"}, "activities": {"type": "integer"},
                "other": {"type": "integer"}, "total": {"type": "integer"},
                "note": {"type": "string"},
            },
            "required": ["transport", "lodging", "food", "activities", "other", "total", "note"],
        },
        "tips": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["destination", "subtitle", "intro", "bestFor", "days", "budget", "tips"],
}

INSTRUCTIONS = (
    "あなたは日本旅行に詳しい、気配りのできる旅行プランナーです。"
    "ユーザーの条件に合う実現しやすい日本国内旅行を日本語で提案してください。"
    "指定されたJSONスキーマに従ってください。指定先が空欄なら、予算・季節・興味に合う行き先を一つ選び、理由を説明してください。"
    "日ごとの移動は地域をまとめ、無理のない順序にします。各日には観光、食事、休憩を適宜含め、移動時間をtransitに記載します。"
    "施設の営業状況や料金は断定せず目安として書き、最新情報の確認を促してください。"
    "予算は入力額を大きく超えない現実的な概算にし、入力人数分の合計円で記載してください。"
    "costYenは項目ごとの1人あたり概算円です。日数ちょうどのプランを作成してください。"
)


def clean_text(value, limit=100):
    return value.strip()[:limit] if isinstance(value, str) else ""


def make_plan(body):
    if not isinstance(body, dict):
        raise ValueError("入力内容をご確認ください。")
    try:
        days = int(body.get("days"))
        travelers = int(body.get("travelerCount"))
        budget = int(body.get("budget"))
    except (TypeError, ValueError):
        raise ValueError("旅行日数・人数・予算を数字で入力してください。")
    if days < 1 or days > 10:
        raise ValueError("旅行日数は1〜10日で指定してください。")
    if travelers < 1 or travelers > 12:
        raise ValueError("人数は1〜12人で指定してください。")
    if budget < 5000 or budget > 5_000_000:
        raise ValueError("予算は5,000〜5,000,000円で指定してください。")
    interests = body.get("interests", [])
    if not isinstance(interests, list):
        interests = []
    user_input = {
        "destination": clean_text(body.get("destination")),
        "origin": clean_text(body.get("origin")),
        "days": days, "budget": budget, "travelerCount": travelers,
        "month": clean_text(body.get("month"), 20),
        "companion": clean_text(body.get("companion"), 30),
        "pace": clean_text(body.get("pace"), 30),
        "interests": [clean_text(item, 30) for item in interests[:8]],
        "theme": clean_text(body.get("theme"), 80),
    }
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("APIキーが未設定です。.env に OPENAI_API_KEY を設定してください。")

    request_data = {
        "model": os.environ.get("OPENAI_MODEL", "gpt-6-luna"),
        "instructions": INSTRUCTIONS,
        "input": [{"role": "user", "content": json.dumps(user_input, ensure_ascii=False)}],
        "text": {"format": {
            "type": "json_schema", "name": "japan_travel_plan", "strict": True,
            "schema": PLAN_SCHEMA,
        }},
        "max_output_tokens": 6000,
    }
    request = Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(request_data, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=90) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        if error.code == 401:
            raise RuntimeError("APIキーが無効です。新しいAPIキーを設定してください。")
        if error.code == 429:
            raise RuntimeError("APIの利用上限に達したようです。利用状況をご確認ください。")
        raise RuntimeError(f"OpenAI APIからエラーが返りました（HTTP {error.code}）。")
    except (URLError, TimeoutError) as error:
        raise RuntimeError("OpenAI APIに接続できませんでした。ネットワークをご確認ください。") from error

    output_text = next((part.get("text") for item in result.get("output", [])
                        for part in item.get("content", []) if part.get("type") == "output_text"), None)
    if not output_text:
        raise RuntimeError("AIからプランを受け取れませんでした。もう一度お試しください。")
    return json.loads(output_text)


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        super().end_headers()

    def send_json(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/api/plan":
            return self.send_json(404, {"error": "Not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > 20_000:
                return self.send_json(413, {"error": "入力が大きすぎます。"})
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            plan = make_plan(body)
            self.send_json(200, {"plan": plan})
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.send_json(400, {"error": "入力データを読み取れませんでした。"})
        except ValueError as error:
            self.send_json(400, {"error": str(error)})
        except RuntimeError as error:
            message = str(error)
            status = 503 if "未設定" in message else 502
            self.send_json(status, {"error": message})
        except Exception:
            self.send_json(502, {"error": "プランを作成できませんでした。もう一度お試しください。"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"旅の余白 is running at http://localhost:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()
