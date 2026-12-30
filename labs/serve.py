"""Local HTTP fixture. Readiness deliberately says nothing about report validity."""
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path


def scheduled(now):
    return now.replace(minute=now.minute // 10 * 10, second=0, microsecond=0)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ('/health', '/report'):
            self.send_error(404)
            return
        self.send_response(200)
        if self.path == '/report':
            self.send_header('X-Inventory-Source', 'inventory')
            self.send_header('X-Scheduled-UTC', self.server.window.isoformat())
        self.end_headers()
        self.wfile.write(self.server.body if self.path == '/report' else b'ok\n')


if __name__ == '__main__':
    with HTTPServer(('0.0.0.0', 8080), Handler) as server:
        server.timeout = 0.5
        server.window = None
        while True:
            window = scheduled(datetime.now(timezone.utc))
            if window != server.window:
                server.body = (b'101\n102\n102\n' if os.environ['CONFIG_REVISION'] == 'cfg-bad'
                               else Path('/app/good.txt').read_bytes())
                server.window = window
            server.handle_request()
