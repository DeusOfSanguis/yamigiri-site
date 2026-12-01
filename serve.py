#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Локальный сервер для админки Ямигири.

Отдаёт сайт как обычную статику и добавляет служебное API /__local,
через которое админка (/admin/) читает и сохраняет файлы на диск и
пересобирает сайт.

    python serve.py            # http://127.0.0.1:8769/
    python serve.py 9000       # другой порт

Только для локальной работы: наружу не выставлять.
"""
import json
import os
import subprocess
import sys
import urllib.parse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
API = "/__local"
BUILDABLE = ("content/", "build.py")


def inside_root(path):
    full = os.path.abspath(os.path.join(ROOT, path))
    return full if full.startswith(ROOT + os.sep) else None


def run_build():
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    try:
        p = subprocess.run([sys.executable, "build.py"], cwd=ROOT, env=env,
                           capture_output=True, text=True, timeout=120)
        out = (p.stdout or "") + (p.stderr or "")
        return {"ok": p.returncode == 0, "output": out.strip()[-4000:]}
    except Exception as exc:  # noqa: BLE001 — показываем текст ошибки в админке
        return {"ok": False, "output": f"{type(exc).__name__}: {exc}"}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    # ---------- служебное API ----------
    def _json(self, payload, code=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _query(self):
        parsed = urllib.parse.urlparse(self.path)
        return parsed.path, urllib.parse.parse_qs(parsed.query)

    def do_GET(self):  # noqa: N802 — имя задано базовым классом
        path, qs = self._query()
        if path == API + "/ping":
            return self._json({"writes": True, "root": ROOT})
        if path == API + "/file":
            rel = (qs.get("path") or [""])[0]
            full = inside_root(rel)
            if not full or not os.path.isfile(full):
                return self._json({"error": "not found", "path": rel}, 404)
            with open(full, encoding="utf-8") as f:
                return self._json({"text": f.read(), "sha": ""})
        return super().do_GET()

    def do_PUT(self):  # noqa: N802
        path, qs = self._query()
        if path != API + "/file":
            return self._json({"error": "not found"}, 404)
        rel = (qs.get("path") or [""])[0]
        full = inside_root(rel)
        if not full:
            return self._json({"error": "bad path"}, 400)
        length = int(self.headers.get("Content-Length") or 0)
        text = self.rfile.read(length).decode("utf-8")
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        result = {"saved": rel}
        if (qs.get("build") or [""])[0] == "1" and rel.startswith(BUILDABLE):
            result["build"] = run_build()
        return self._json(result)

    def do_POST(self):  # noqa: N802
        path, _ = self._query()
        if path == API + "/build":
            return self._json(run_build())
        return self._json({"error": "not found"}, 404)

    def end_headers(self):
        if self.path.startswith(API):
            self.send_header("Cache-Control", "no-store")
        else:
            # локальный превью всегда должен показывать актуальные файлы,
            # а не зафиксированный браузером кэш
            self.send_header("Cache-Control", "no-store, must-revalidate")
        super().end_headers()

    def log_message(self, fmt, *args):
        if API in str(args[0] if args else ""):
            return
        super().log_message(fmt, *args)


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8769
    host = sys.argv[2] if len(sys.argv) > 2 else "127.0.0.1"
    print(f"Сайт:   http://{host}:{port}/")
    print(f"Админка: http://{host}:{port}/admin/")
    print("Ctrl+C — остановить")
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()
