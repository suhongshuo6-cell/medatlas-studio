"""Loopback-only web server and SQLite persistence for MedAtlas Studio."""
import argparse
import hashlib
import json
import mimetypes
import os
import re
import sqlite3
import sys
import threading
import uuid
from contextlib import closing, nullcontext
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from engine import InputError, bootstrap, export_copy, produce, review
from translation import current_pair, apply_preview, imported_run, make_preview, select_draft, translated_read

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"


class Store:
    def __init__(self, path):
        self.key_locks = [threading.Lock() for _ in range(32)]
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS runs (
                        id TEXT PRIMARY KEY, created TEXT, payload TEXT NOT NULL,
                        request_key TEXT UNIQUE, fingerprint TEXT)""")
            db.execute("""CREATE TABLE IF NOT EXISTS translation_previews (
                        id TEXT PRIMARY KEY, run_id TEXT NOT NULL, channel TEXT NOT NULL, version INTEGER NOT NULL,
                        payload TEXT NOT NULL, applied_version INTEGER)""")

    def connect(self):
        return sqlite3.connect(self.path, timeout=15)

    def get(self, key):
        with closing(self.connect()) as db:
            row = db.execute("SELECT payload FROM runs WHERE id = ?", (key,)).fetchone()
        if row is None:
            raise InputError("找不到这次生成记录。", 404)
        return json.loads(row[0])

    def list_runs(self):
        with closing(self.connect()) as db:
            return [json.loads(row[0]) for row in db.execute("SELECT payload FROM runs ORDER BY created DESC, rowid DESC")]

    @staticmethod
    def existing(db, key, fingerprint):
        if key is None:
            return None
        row = db.execute("SELECT fingerprint, payload FROM runs WHERE request_key = ?", (key,)).fetchone()
        if row and row[0] != fingerprint:
            raise InputError("相同请求标识已用于其他简报，请重新生成请求。", 409)
        return json.loads(row[1]) if row else None

    def generate(self, payload, importing=False):
        key = payload.get("requestId")
        if key is not None and (not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", key)):
            raise InputError("无效的请求标识。")
        lock = self.key_locks[hash(key) % len(self.key_locks)] if key else nullcontext()
        with lock:
            return self._generate_once(payload, key, importing)

    def _generate_once(self, payload, key, importing):
        fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        if importing:
            fingerprint = "import:" + fingerprint
        with closing(self.connect()) as db:
            cached = self.existing(db, key, fingerprint)
        if cached:
            return cached
        run = imported_run(payload) if importing else produce(payload)
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            cached = self.existing(db, key, fingerprint)
            if cached:
                return cached
            db.execute("INSERT INTO runs VALUES (?, ?, ?, ?, ?)", (run["runId"], run["createdAt"], json.dumps(run, ensure_ascii=False), key, fingerprint))
        return run

    def update(self, key, transform):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT payload FROM runs WHERE id = ?", (key,)).fetchone() if isinstance(key, str) else None
            if row is None:
                raise InputError("找不到这次生成记录。", 404)
            run = json.loads(row[0])
            result = transform(run, db)
            db.execute("UPDATE runs SET payload = ? WHERE id = ?", (json.dumps(run, ensure_ascii=False), key))
        return result

    def review(self, payload):
        return self.update(payload.get("runId"), lambda run, db: review(run, payload))

    def bilingual(self, action, payload):
        key = payload.get("runId")
        if not isinstance(key, str):
            raise InputError("缺少生成记录标识。")
        if action == "apply":
            def apply(run, db):
                token = payload.get("previewId")
                if not isinstance(token, str):
                    raise InputError("请先生成译文预览。")
                row = db.execute("""SELECT payload, applied_version FROM translation_previews
                        WHERE id = ? AND run_id = ? AND channel = ? AND version = ?""",
                        (token, key, payload.get("channel"), payload.get("version"))).fetchone()
                if not row:
                    raise InputError("找不到此稿件的译文预览。", 409)
                prepared, applied = json.loads(row[0]), row[1]
                draft = select_draft(run, payload, check_version=False)
                if applied is not None and draft["version"] == applied:
                    return run
                apply_preview(run, payload, prepared)
                db.execute("UPDATE translation_previews SET applied_version = ? WHERE id = ?", (draft["version"], token))
                return run
            return self.update(key, apply)

        snapshot = self.get(key)
        draft = select_draft(snapshot, payload)
        cached_pair = draft.get("bilingual") or {}
        if action == "read" and current_pair(cached_pair):
            return translated_read(snapshot, payload)
        if action == "read":
            pair = translated_read(snapshot, payload)
            def cache(run, db):
                live = select_draft(run, payload)
                live["bilingual"] = pair
                return pair
            return self.update(key, cache)
        if action == "preview":
            result = make_preview(snapshot, payload)
            token = uuid.uuid4().hex
            def save_preview(run, db):
                select_draft(run, payload)
                db.execute("INSERT INTO translation_previews VALUES (?, ?, ?, ?, ?, NULL)",
                           (token, key, payload["channel"], payload["version"], json.dumps(result, ensure_ascii=False)))
                return {**result, "previewId": token}
            return self.update(key, save_preview)
        raise InputError("未找到双语操作。", 404)


class Handler(BaseHTTPRequestHandler):
    server_version = "MedAtlas/1"

    def respond(self, status, body, mime, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def json_response(self, data, status=200):
        self.respond(status, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def request_body(self, limit=100_000):
        origin = self.headers.get("Origin")
        if origin and urlsplit(origin).netloc != self.headers.get("Host"):
            raise InputError("请从本机工作台提交。", 403)
        if self.headers.get_content_type() != "application/json":
            raise InputError("请使用 JSON 请求。", 415)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= limit:
                raise InputError("请求大小无效。", 413)
            payload = json.loads(self.rfile.read(length))
        except InputError:
            raise
        except (UnicodeDecodeError, ValueError):
            raise InputError("请求不是有效的 JSON。") from None
        if not isinstance(payload, dict):
            raise InputError("请使用 JSON 对象。")
        return payload

    def dispatch(self):
        host = urlsplit("//" + self.headers.get("Host", "")).hostname
        if host not in {"127.0.0.1", "localhost", "::1"}:
            raise InputError("请通过本机地址访问。", 403)
        path = unquote(urlsplit(self.path).path)
        db = self.server.store
        if self.command == "POST":
            payload = self.request_body(8 * 1024 * 1024 if path == "/api/import-file" else 100_000)
            if path == "/api/import-file":
                from import_file import extract_upload
                return self.json_response(extract_upload(payload))
            if path == "/api/import-copy":
                return self.json_response(db.generate(payload, importing=True))
            if path in ("/api/bilingual/read", "/api/bilingual/preview", "/api/bilingual/apply"):
                return self.json_response(db.bilingual(path.rsplit("/", 1)[1], payload))
            if path == "/api/generate":
                return self.json_response(db.generate(payload))
            if path == "/api/review":
                return self.json_response(db.review(payload))
            raise InputError("未找到接口。", 404)
        if path == "/api/bootstrap":
            return self.json_response(bootstrap())
        if path == "/api/runs":
            return self.json_response({"runs": db.list_runs()})
        match = re.fullmatch(r"/api/runs/([a-f0-9]{32})(/export)?", path)
        if match:
            run = db.get(match[1])
            if not match[2]:
                return self.json_response(run)
            name = f"medatlas-{match[1][:12]}.md"
            return self.respond(200, export_copy(run).encode(), "text/markdown; charset=utf-8",
                                {"Content-Disposition": f'attachment; filename="{name}"'})
        if path.startswith("/api/"):
            raise InputError("未找到接口。", 404)
        file = (WEB / (path.lstrip("/") or "index.html")).resolve()
        if not file.is_relative_to(WEB.resolve()) or not file.is_file():
            raise InputError("找不到此页面。", 404)
        mime = mimetypes.guess_type(file)[0] or "application/octet-stream"
        self.respond(200, file.read_bytes(), mime + ("; charset=utf-8" if mime.startswith("text/") else ""))

    def do_GET(self):
        try:
            self.dispatch()
        except InputError as e:
            self.json_response({"error": str(e)}, e.status)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            print(f"MedAtlas request failed: {type(e).__name__}", file=sys.stderr)
            self.json_response({"error": "处理请求时发生错误，请重试。"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    do_POST = do_GET


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=int(os.getenv("MEDATLAS_PORT", 8768)))
    parser.add_argument("--db", default=os.getenv("MEDATLAS_DB", str(ROOT / "data" / "studio.sqlite3")))
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.store = Store(args.db)
    print(f"MedAtlas Studio · http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
