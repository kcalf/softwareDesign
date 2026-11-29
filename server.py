import argparse
import json
import mimetypes
import os
import re
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, urlsplit

from data.repository import Repository
from domain.accounts import SESSION_LIFETIME, configure_admin, current_user
from domain.model import DomainError, require
from domain.workspace import Workspace

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "presentation"
MAX_BODY = 142 * 1024 * 1024
RENDER_MAX_BODY = 30 * 1024 * 1024
COOKIE = "workblue_session"

class WorkblueServer(ThreadingHTTPServer):
    def __init__(self, address, repository, public_origin=None):
        self.workspace = Workspace()
        self.repository = repository
        self.public_origin = public_origin
        self.demo_login = isinstance(repository, Repository)
        self.max_body = RENDER_MAX_BODY if public_origin else MAX_BODY
        super().__init__(address, Handler)

class Handler(BaseHTTPRequestHandler):
    def respond(self, code, content, mime, headers=None):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; "
                         "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(content)

    def json(self, data, code=200, headers=None):
        self.respond(code, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8", headers)

    def token(self):
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", ""))
            return cookie[COOKIE].value if COOKIE in cookie else None
        except CookieError:
            return None

    def cookie(self, token):
        secure = "; Secure" if self.server.public_origin else ""
        return {"Set-Cookie": f"{COOKIE}={token or ''}; Path=/; Max-Age={SESSION_LIFETIME if token else 0}; HttpOnly; SameSite=Strict{secure}"}

    def read_json(self):
        require(self.headers.get_content_type() == "application/json", "JSON 요청이 필요합니다.", 415)
        origin = self.headers.get("Origin")
        expected_origin = self.server.public_origin or f"http://{self.headers.get('Host')}"
        require(not origin or origin == expected_origin, "같은 사이트에서 다시 시도해 주세요.", 403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise DomainError("요청 크기가 잘못되었습니다.") from None
        maximum = self.server.max_body
        require(0 < size <= maximum, "요청 크기 제한을 초과했습니다. 첨부 용량을 줄여 주세요.", 413)
        try:
            result = json.loads(self.rfile.read(size))
        except (ValueError, UnicodeError, RecursionError):
            raise DomainError("요청 형식을 확인해 주세요.") from None
        require(isinstance(result, dict), "요청 형식을 확인해 주세요.")
        return result

    def do_GET(self):
        self.run_request(False)

    def do_HEAD(self):
        self.run_request(False)

    def do_POST(self):
        self.run_request(True)

    def run_request(self, post):
        try:
            path = urlsplit(self.path).path
            if path.startswith("/api/"):
                self.api(path.removeprefix("/api/"), post)
                return
            require(not post, "지원하지 않는 요청입니다.", 405)
            if path == "/health":
                self.json({"status": "ok"})
                return
            static_files = {"/": "index.html", "/app.js": "app.js", "/styles.css": "styles.css",
                            "/views.js": "views.js", "/ui.js": "ui.js", "/favicon.svg": "favicon.svg",
                            "/forms.js": "forms.js", "/workspace.js": "workspace.js", "/other.js": "other.js"}
            filename = static_files.get(path)
            require(filename, "페이지를 찾을 수 없습니다.", 404)
            mime = "text/javascript" if filename.endswith(".js") else mimetypes.guess_type(filename)[0]
            self.respond(200, (STATIC / filename).read_bytes(), mime+"; charset=utf-8")
        except DomainError as exc:
            self.json({"error": str(exc)}, exc.status)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            import traceback
            traceback.print_exc()
            self.json({"error": "저장 또는 조회에 실패했습니다. 다시 시도해 주세요."}, 500)

    def api(self, path, post):
        workspace = self.server.workspace
        data = self.read_json() if post else None
        token = self.token()
        headers = None
        file = None
        with self.server.repository.transaction() as (state, db):
            workspace.projects.refresh(state)
            user = current_user(state, token)
            if post:
                if path in ("login", "logout", "signup", "recover"):
                    headers = self.cookie(workspace.accounts.authenticate(state, path, data, token))
                    result = {"ok": True}
                else:
                    result = {"id": workspace.change(state, db, user, path, data)}
                    if path == "account-close":
                        headers = self.cookie(None)
            elif path == "bootstrap":
                result = workspace.bootstrap(state, user)
                result["demoLogin"] = self.server.demo_login
                result["uploadLimit"] = (self.server.max_body * 3 // (4 * 1024 * 1024) - 1) * 1024 * 1024
            elif path.startswith("project/"):
                result = workspace.detail(state, user, path.split("/", 1)[1])
            elif path.startswith("proposal/"):
                item = workspace.matching.see(state, user, path.split("/", 1)[1])
                result = {**item, "projectTitle": state["projects"][item["project"]]["title"],
                          "senderName": state["users"][item["sender"]]["name"],
                          "receiverName": state["users"][item["receiver"]]["name"]}
            elif path == "admin":
                result = workspace.admin(state, user)
            elif path == "account-impact":
                result = workspace.accounts.impact(state, user)
            elif path.startswith("file/"):
                file = workspace.file(state, user, path.split("/", 1)[1])
                result = db.get(file["id"])
                require(result is not None, "파일을 찾을 수 없습니다.", 404)
            else:
                raise DomainError("요청한 정보를 찾을 수 없습니다.", 404)
        if file:
            self.respond(200, result, "application/octet-stream",
                         {"Content-Disposition": "attachment; filename*=UTF-8''"+quote(file["name"], safe="")})
        else:
            self.json(result, headers=headers)

def create_repository(database, environ, hosted):
    dsn = environ.get("DATABASE_URL")
    if not dsn:
        if hosted:
            raise ValueError("DATABASE_URL is required on Render.")
        return Repository(database)

    email = environ.get("WORKBLUE_ADMIN_EMAIL", "").strip().lower()
    password = environ.get("WORKBLUE_ADMIN_PASSWORD", "")
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("Set WORKBLUE_ADMIN_EMAIL to a valid email address.")
    if password != password.strip() or not 12 <= len(password) <= 64 or password == "Workblue123!":
        raise ValueError("Set WORKBLUE_ADMIN_PASSWORD to a unique password of 12 to 64 characters.")

    from data.postgres import PostgresRepository
    from psycopg2 import Error as PostgresError

    try:
        return PostgresRepository(dsn, lambda state: configure_admin(state, email, password),
                                  require_tls=hosted)
    except PostgresError as error:
        detail = f" (SQLSTATE {error.pgcode})" if error.pgcode else ""
        raise ValueError("PostgreSQL initialization failed. Check DATABASE_URL and database access" + detail + ".") from None

def main():
    hosted = os.environ.get("RENDER") == "true"
    parser = argparse.ArgumentParser(description="Workblue web server")
    parser.add_argument("--host", default="0.0.0.0" if hosted else "127.0.0.1")
    parser.add_argument("--port", type=int, default=os.environ.get("PORT", "10000") if hosted else 18437)
    parser.add_argument("--db", default=os.environ.get("WORKBLUE_DB", str(ROOT / "var" / "workblue.sqlite3")))
    args = parser.parse_args()
    public_origin = None
    if hosted:
        public_origin = os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/")
        parsed = urlsplit(public_origin)
        if parsed.scheme != "https" or not parsed.hostname or parsed.path or parsed.query or parsed.fragment:
            parser.error("RENDER_EXTERNAL_URL must be the HTTPS origin of this Render service.")
    try:
        repository = create_repository(args.db, os.environ, hosted)
    except ValueError as error:
        parser.error(str(error))
    with WorkblueServer((args.host, args.port), repository, public_origin) as server:
        print(f"Workblue: {public_origin or f'http://{args.host}:{server.server_port}'}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__ == "__main__":
    main()
