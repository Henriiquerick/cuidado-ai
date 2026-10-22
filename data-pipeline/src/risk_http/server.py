"""Development HTTP server: loopback by default, explicitly validated LAN opt-in."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
import sys
from time import perf_counter
import uuid

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from risk_http.application import Application, error_response
from risk_http.lan import bind_host

LOGGER = logging.getLogger('cuidado_ai.risk_http')


class Handler(BaseHTTPRequestHandler):
    # Closing each HTTP connection keeps request framing simple and bounded;
    # database lifetime is independently one lookup per connection.
    protocol_version = 'HTTP/1.0'

    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def handle_one_request(self):
        self.request_id = uuid.uuid4().hex
        self.started = perf_counter()
        self.recorded = False
        try:
            super().handle_one_request()
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            if not self.recorded:
                self.record('CLIENT_DISCONNECTED', None)

    def log_message(self, *args):
        # BaseHTTPRequestHandler logs request targets (including coordinates).
        # Every completed response is logged explicitly via record() instead.
        pass

    def record(self, status, snapshot_id):
        self.recorded = True
        LOGGER.info(json.dumps({'request_id': self.request_id, 'status': status,
                               'duration_ms': round((perf_counter() - self.started) * 1000, 3),
                               'snapshot_id': snapshot_id}, separators=(',', ':'), allow_nan=False))

    def send_error(self, code, message=None, explain=None):
        # Parser/unsupported-method errors must not reflect paths or input.
        self.respond(error_response(405 if code == 501 else code, 'INVALID_HTTP_REQUEST'))

    def respond(self, response):
        try:
            payload = b'' if response.body is None else json.dumps(
                response.body, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')
        except (ValueError, TypeError):
            response = error_response(500, 'INTERNAL_ERROR')
            payload = b'{"error":{"code":"INTERNAL_ERROR"}}'
        self.send_response_only(response.http_status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Request-ID', self.request_id)
        self.send_header('Connection', 'close')
        for key, value in response.headers:
            self.send_header(key, value)
        self.end_headers()
        self.close_connection = True
        self.record(response.status, response.snapshot_id)
        if self.command != 'HEAD':
            self.wfile.write(payload)

    def route(self):
        self.respond(self.server.application.dispatch(self.command, self.path, self.headers))

    do_GET = do_OPTIONS = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = route


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, application, port=0, dev_lan_host=None):
        self.application = application
        super().__init__((bind_host(dev_lan_host), port), Handler)

    def handle_error(self, request, client_address):
        # Never use socketserver's default traceback/request-address logger.
        LOGGER.error(json.dumps({'request_id': uuid.uuid4().hex, 'status': 'TRANSPORT_ERROR',
                                 'duration_ms': None, 'snapshot_id': None}))


def main():
    parser = argparse.ArgumentParser(description='Read-only development Risk Query HTTP API.')
    parser.add_argument('--port', type=int, default=8080)
    parser.add_argument('--dev-lan-host', help='Explicit private IPv4 on a local active Ethernet/Wi-Fi interface.')
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error('Port must be between 0 and 65535.')
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    try:
        app = Application.from_environment()
        with Server(app, args.port, args.dev_lan_host) as server:
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (ValueError, OSError):
        print('HTTP startup failed; check local configuration and port.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
