from http.server import BaseHTTPRequestHandler
from pathlib import Path


class handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        try:
            body = Path("public/index.html").read_bytes()
        except FileNotFoundError:
            body = b"Marketing Agentic RAG OS preview"

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
