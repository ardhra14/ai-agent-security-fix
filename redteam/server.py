"""Red Team Replay web page: python -m redteam.server, then open http://127.0.0.1:8000

One page, no installs. The page asks this server to run an attack, and the
server runs the real assistant code through redteam.runner.
"""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .attacks import ATTACKS, BY_ID
from .runner import VERSIONS, run

PAGE = Path(__file__).with_name("page.html")


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, payload):
        self._send(status, json.dumps(payload), "application/json")

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/":
            self._send(200, PAGE.read_text(encoding="utf-8"), "text/html")
        elif url.path == "/api/attacks":
            self._json(200, [{"id": a.id, "title": a.title, "story": a.story} for a in ATTACKS])
        elif url.path == "/api/run":
            query = parse_qs(url.query)
            attack_id = (query.get("attack") or [""])[0]
            version = (query.get("version") or [""])[0]
            if attack_id not in BY_ID or version not in VERSIONS:
                self._json(400, {"error": "unknown attack or version"})
            else:
                self._json(200, run(attack_id, version))
        else:
            self._json(404, {"error": "not found"})

    def log_message(self, format, *args):
        pass  # keep the terminal quiet


def main(port=8000):
    server = HTTPServer(("127.0.0.1", port), Handler)
    print(f"Red Team Replay is running at http://127.0.0.1:{port}  (Ctrl+C to stop)")
    server.serve_forever()


if __name__ == "__main__":
    main()
