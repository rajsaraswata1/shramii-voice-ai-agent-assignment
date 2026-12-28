"""Local browser demo for the mock voice agent. No real calls are made."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "web" / "index.html"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/index.html"):
            self.send_error(404)
            return
        body = PAGE.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/api/run":
            self.send_error(404)
            return
        result = subprocess.run([sys.executable, "-m", "app.run", "day"], cwd=ROOT,
                                capture_output=True, text=True, timeout=90)
        body = (result.stdout if result.returncode == 0 else result.stderr).encode("utf-8")
        self.send_response(200 if result.returncode == 0 else 500)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("[web] " + fmt % args)


if __name__ == "__main__":
    # Keep the UI and API on one origin/port so the browser can post /api/run
    # without a second local service or cross-origin requests.
    print("Voice agent demo: http://127.0.0.1:5500")
    ThreadingHTTPServer(("127.0.0.1", 5500), Handler).serve_forever()
