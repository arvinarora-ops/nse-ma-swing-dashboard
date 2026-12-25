#!/usr/bin/env python3
"""
Local development & live-refresh server for NSE Moving Averages Swing Dashboard.
Serves index.html, JSON datasets, and /api/refresh endpoint on http://localhost:8080.
"""

import http.server
import json
import os
import subprocess
import sys
import threading

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REFRESH_LOCK = threading.Lock()


class SwingDashboardHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE_DIR, **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        super().end_headers()

    def do_POST(self):
        if self.path == "/api/refresh":
            if not REFRESH_LOCK.acquire(blocking=False):
                self._send_json(429, {"status": "busy", "message": "Refresh already in progress"})
                return
            try:
                subprocess.run([sys.executable, os.path.join(BASE_DIR, "fetch_swing_ma_data.py")], check=True)
                subprocess.run([sys.executable, os.path.join(BASE_DIR, "build_dashboard.py")], check=True)
                self._send_json(200, {"status": "ok"})
            except Exception as exc:
                self._send_json(500, {"status": "error", "message": str(exc)})
            finally:
                REFRESH_LOCK.release()
            return
        self.send_error(404)

    def _send_json(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    print(f"[server] Serving NSE Moving Averages Swing Dashboard on http://127.0.0.1:{port}")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), SwingDashboardHandler).serve_forever()
