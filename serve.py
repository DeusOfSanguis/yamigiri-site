#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Локальный сервер для админки Ямигири.

Отдаёт сайт как обычную статику и добавляет служебное API /__local,
через которое админка (/admin/) читает и сохраняет файлы на диск и
пересобирает сайт.

    python serve.py            # http://127.0.0.1:8769/
    python serve.py 9000       # другой порт

Только для локальной работы: слушает только loopback, /__local/**
пишет только внутри content/** и только для запросов с loopback Host/Origin.
"""
import json
import os
import re
import socket
import subprocess
import sys
import urllib.parse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content")
API = "/__local"
BUILDABLE = ("content/",)
MAX_PUT_BYTES = 5 * 1024 * 1024
ALLOWED_BIND_HOSTS = {"127.0.0.1", "localhost", "::1"}
# Строгая проверка всего значения заголовка (без userinfo/путей/лишних хостов):
# Host: 127.0.0.1[:port] | localhost[:port] | [::1][:port]
# Origin: http://127.0.0.1[:port] | http://localhost[:port] | http://[::1][:port]
LOOPBACK_HOST_PATTERN = r"(?:127\.0\.0\.1|localhost|\[::1\])"
HOST_RE = re.compile(r"^" + LOOPBACK_HOST_PATTERN + r"(?::\d{1,5})?$")
ORIGIN_RE = re.compile(r"^http://" + LOOPBACK_HOST_PATTERN + r"(?::\d{1,5})?$")


def is_api(path):
    return path == API or path.startswith(API + "/")


def resolve_content(rel):
    """Полный путь строго внутри ROOT/content или None (наружу/плохой путь)."""
    if not rel or "\x00" in rel:
        return None
    norm = rel.replace("\\", "/").strip()
    if not norm or norm.startswith("/") or re.match(r"^[A-Za-z]:", norm):
        return None
    if ".." in norm.split("/"):
        return None
    base = os.path.realpath(CONTENT)
    full = os.path.realpath(os.path.join(ROOT, norm))
    if full == base or not full.startswith(base + os.sep):
        return None
    return full


def run_build():
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    try:
        # build.py печатает UTF-8 (в т.ч. иероглифы) — декодируем явно,
        # иначе на Windows с cp1251 поток чтения падает с UnicodeDecodeError.
        p = subprocess.run([sys.executable, "build.py"], cwd=ROOT, env=env,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=120)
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

    def _check_local_request(self):
        """Host (и Origin, если есть) целиком должны совпадать со строгим loopback-шаблоном.

        Защита от CSRF/DNS-rebinding: 'evil@127.0.0.1:8769' в Host и
        'http://127.0.0.1:8769/x' в Origin отклоняются (403).
        """
        host = self.headers.get("Host")
        if not host or not HOST_RE.match(host):
            return False
        origin = self.headers.get("Origin")
        if origin is not None and not ORIGIN_RE.match(origin):
            return False
        return True

    def _forbidden(self):
        return self._json({"error": "forbidden: only local loopback requests"}, 403)

    def do_GET(self):  # noqa: N802 — имя задано базовым классом
        path, qs = self._query()
        if is_api(path):
            if not self._check_local_request():
                return self._forbidden()
            if path == API + "/ping":
                return self._json({"writes": True, "root": ROOT})
            if path == API + "/file":
                rel = (qs.get("path") or [""])[0]
                full = resolve_content(rel)
                if not full:
                    return self._json({"error": "forbidden: only content/** is allowed", "path": rel}, 403)
                if not os.path.isfile(full):
                    return self._json({"error": "not found", "path": rel}, 404)
                try:
                    with open(full, encoding="utf-8") as f:
                        return self._json({"text": f.read(), "sha": ""})
                except UnicodeDecodeError:
                    return self._json({"error": "file is not UTF-8 text", "path": rel}, 400)
            return self._json({"error": "not found"}, 404)
        return super().do_GET()

    def do_PUT(self):  # noqa: N802
        path, qs = self._query()
        if not is_api(path):
            return self._json({"error": "not found"}, 404)
        if not self._check_local_request():
            return self._forbidden()
        if path != API + "/file":
            return self._json({"error": "not found"}, 404)
        rel = (qs.get("path") or [""])[0]
        full = resolve_content(rel)
        if not full:
            return self._json({"error": "forbidden: only content/** is allowed", "path": rel}, 403)
        raw_len = self.headers.get("Content-Length")
        try:
            length = int(raw_len) if raw_len is not None else -1
        except ValueError:
            length = -1
        if length <= 0:
            return self._json({"error": "Content-Length is required and must be > 0"}, 400)
        if length > MAX_PUT_BYTES:
            return self._json({"error": "file too large (max 5 MB)"}, 413)
        data = self.rfile.read(length)
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return self._json({"error": "body must be UTF-8 text"}, 400)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        result = {"saved": rel}
        norm = rel.replace("\\", "/").strip()
        if (qs.get("build") or [""])[0] == "1" and norm.startswith(BUILDABLE):
            result["build"] = run_build()
        return self._json(result)

    def do_POST(self):  # noqa: N802
        path, _ = self._query()
        if not is_api(path):
            return self._json({"error": "not found"}, 404)
        if not self._check_local_request():
            return self._forbidden()
        # Дочитать тело, чтобы не сбить keep-alive соединение.
        try:
            cl = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            cl = 0
        if 0 < cl <= MAX_PUT_BYTES:
            self.rfile.read(cl)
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


class IPv6Server(ThreadingHTTPServer):
    address_family = socket.AF_INET6


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8769
    host = (sys.argv[2] if len(sys.argv) > 2 else "127.0.0.1").strip().lower()
    if host not in ALLOWED_BIND_HOSTS:
        print(
            f"Отказ: serve.py слушает только loopback (127.0.0.1, localhost или ::1), "
            f"а не {host!r}. Локальный API /__local пишет файлы на диск — наружу его выставлять нельзя.",
            file=sys.stderr,
        )
        sys.exit(2)
    bind_host = "127.0.0.1" if host == "localhost" else host
    server_cls = IPv6Server if ":" in bind_host else ThreadingHTTPServer
    shown = f"[{bind_host}]" if ":" in bind_host else bind_host
    print(f"Сайт:   http://{shown}:{port}/")
    print(f"Админка: http://{shown}:{port}/admin/")
    print("Ctrl+C — остановить")
    server_cls((bind_host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()
