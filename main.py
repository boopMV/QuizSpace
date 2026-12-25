import argparse
import json
import sqlite3
import threading
import webbrowser
from http.client import HTTPConnection, HTTPException
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import NamedTemporaryFile

from database import connection as database
from routes.server import Handler, INSTANCE

ROOT = Path(__file__).resolve().parent
USB = (ROOT.parent / "runtime" / "python314._pth").exists()
REQUIRED = {
    "templates": "index layout login dashboard builder attempt reports".split(),
    "static/js": "main login catalog api builder attempt reports ui".split(),
    "static/css": "base assessment portal reports".split(),
    "static/art": ["mark", "icons"],
    "static/photos": ["orbit", "subjects"],
    "static/fonts": ["GolosText"],
    "database": ["schema"],
}


class PortableServer(ThreadingHTTPServer):
    daemon_threads = False
    allow_reuse_address = False


def check_files():
    extensions = {
        "templates": "html", "static/js": "js", "static/css": "css",
        "static/art": "svg", "static/photos": "png", "static/fonts": "ttf", "database": "sql",
    }
    for folder, names in REQUIRED.items():
        for name in names:
            path = ROOT / folder / f"{name}.{extensions[folder]}"
            if not path.is_file():
                raise SystemExit(f"Нет файла {path}. Скопируйте папку проекта целиком.")


def prepare():
    check_files()
    try:
        with NamedTemporaryFile(dir=database.DB.parent, prefix="quizspace-check-") as probe:
            probe.write(b"ok")
            probe.flush()
        database.initialize()
        with database.connection() as conn:
            if conn.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise SystemExit("Ошибка проверки SQLite. Используйте резервную копию базы.")
            return conn.execute("SELECT COUNT(*) FROM quizzes WHERE active = 1").fetchone()[0]
    except (OSError, sqlite3.Error) as err:
        raise SystemExit(
            f"Не удалось открыть базу: {err}\n"
            "Проверьте свободное место и доступ на запись в папку проекта.\n"
            "Можно скопировать папку целиком в Документы и запустить оттуда."
        ) from err


def open_page(url, launch):
    print(f"\nQuizSpace   {url}", flush=True)
    if launch:
        try:
            if webbrowser.open(url):
                return
        except (OSError, webbrowser.Error):
            pass
    print("Откройте указанный адрес в браузере.", flush=True)


def same_copy(port):
    conn = HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        conn.request("GET", "/health")
        with conn.getresponse() as response:
            result = json.loads(response.read(1024))
            return result == {"application": "QuizSpace", "instance": INSTANCE}
    except (OSError, ValueError, HTTPException):
        return False
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="QuizSpace")
    parser.add_argument("--port", type=int, default=8766 if USB else 8765)
    parser.add_argument("--open", action="store_true", help="Открыть в браузере")
    parser.add_argument("--check", action="store_true", help="Проверить файлы и SQLite")
    args = parser.parse_args()
    count = prepare()
    print(f"Опубликовано тестов: {count}. База: {database.DB}", flush=True)
    if args.check:
        print("QuizSpace OK")
        return
    try:
        server = PortableServer(("127.0.0.1", args.port), Handler)
    except OSError:
        if same_copy(args.port):
            print("Эта копия QuizSpace уже работает.")
            open_page(f"http://127.0.0.1:{args.port}/", args.open)
            return
        server = PortableServer(("127.0.0.1", 0), Handler)
    with server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.2})
        thread.start()
        try:
            open_page(f"http://127.0.0.1:{server.server_port}/", args.open)
            print("\nНе закрывайте это окно и не извлекайте флешку во время работы.")
            print("Для остановки QuizSpace нажмите Enter в этом окне.", flush=True)
            try:
                input()
            except EOFError:
                thread.join()
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
            thread.join()
    print("QuizSpace остановлен.")


if __name__ == "__main__":
    main()
