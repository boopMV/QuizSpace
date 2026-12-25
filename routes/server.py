import hashlib
import json
import traceback
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit

from database.connection import connection
from routes.api import dispatch
from services.sessions import identify
from services.validation import Error

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"
INSTANCE = hashlib.sha256(str(ROOT).casefold().encode()).hexdigest()[:20]
COOKIE = f"qs_portal_{INSTANCE}"
TYPES = {
    ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml",
    ".ttf": "font/ttf", ".png": "image/png",
}
ASSETS = {
    "/" + file.relative_to(ROOT).as_posix(): file
    for file in (ROOT / "static").rglob("*")
    if file.is_file() and file.suffix in TYPES
}


def render_index():
    pages = []
    for path in sorted(TEMPLATES.glob("*.html")):
        if path.name != "index.html":
            pages.append(path.read_text(encoding="utf-8"))
    index = (TEMPLATES / "index.html").read_text(encoding="utf-8")
    return index.replace("<!-- pages -->", "\n".join(pages)).encode()


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def send(self, body, mime="application/json", status=200, cookie=None):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        is_text = mime.startswith("text/") or mime == "application/json"
        self.send_header("Content-Type", mime + ("; charset=utf-8" if is_text else ""))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "private, max-age=3600" if mime == "image/png" else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "frame-ancestors 'none'; base-uri 'none'")
        if cookie is not None:
            duration = 43200 if cookie else 0
            self.send_header("Set-Cookie",
                             f"{COOKIE}={cookie}; HttpOnly; SameSite=Strict; Path=/; Max-Age={duration}")
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        port = self.server.server_port
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self):
        if not self.local():
            return self.send({"error": "Только локальный доступ."}, status=403)
        path = urlsplit(self.path).path
        if path == "/health":
            return self.send({"application": "QuizSpace", "instance": INSTANCE})
        try:
            if path in ("/", "/index.html"):
                return self.send(render_index(), "text/html")
            if path in ASSETS:
                file = ASSETS[path]
                return self.send(file.read_bytes(), TYPES[file.suffix])
            self.send({"error": "Страница не найдена."}, status=404)
        except OSError:
            self.send("Закройте сервер и запустите Start.cmd из новой папки.".encode(),
                      "text/plain", 503)

    def read_payload(self):
        if not self.path.startswith("/api/") or self.headers.get_content_type() != "application/json":
            raise Error("Неверный запрос.")
        length = int(self.headers.get("Content-Length", 0))
        if not 0 < length <= 1_000_000:
            raise Error("Некорректный размер запроса.")
        data = json.loads(self.rfile.read(length))
        if not isinstance(data, dict):
            raise Error("Ожидался JSON-объект.")
        return data

    def do_POST(self):
        origin = self.headers.get("Origin")
        if not self.local() or (origin and origin != "http://" + self.headers["Host"]):
            return self.send({"error": "Запрос отклонён."}, status=403)
        try:
            data = self.read_payload()
            action = self.path[5:]
            cookie = SimpleCookie(self.headers.get("Cookie", "")).get(COOKIE)
            token = cookie.value if cookie else ""
            with connection() as db:
                user, new_cookie = identify(db, action, data, token)
                if action == "login":
                    action = "home"
                result = dispatch(db, user, action, data) if user else {}
            self.send(result, cookie=new_cookie)
        except Error as err:
            self.send({"error": str(err)}, status=err.status)
        except (ValueError, RecursionError):
            self.send({"error": "Проверьте формат данных."}, status=400)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            traceback.print_exc()
            self.send({"error": "Ошибка сервера. Проверьте окно QuizSpace."}, status=500)

    def log_message(self, fmt, *args):
        if len(args) > 1 and str(args[1]).startswith(("4", "5")) and str(args[1]) != "401":
            super().log_message(fmt, *args)
