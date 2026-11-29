"""Loopback-only model relay; access from other nodes is through restricted SSH."""
import json
import os
import shutil
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == '/artifacts/frozen-images.tar':
            artifact = Path('/opt/marketclash-generalization/frozen-images.tar')
            self.send_response(200)
            self.send_header('Content-Length', str(artifact.stat().st_size))
            self.end_headers()
            with artifact.open('rb') as source:
                shutil.copyfileobj(source, self.wfile)
            return
        self.send_response(200 if self.path == '/health' else 404)
        self.end_headers()
        self.wfile.write(b'loopback relay ready\n')

    def do_POST(self):
        if self.path != '/api/v1/chat/completions':
            self.send_error(404)
            return
        body = self.rfile.read(int(self.headers['Content-Length']))
        payload = json.loads(body)
        if (payload.get('model') != 'deepseek/deepseek-v4.1-flash'
                or payload.get('provider') != {
                    'only': ['deepinfra/fp8'], 'allow_fallbacks': False, 'require_parameters': True}):
            self.send_error(403, 'This relay serves only the frozen experiment route')
            return
        req = urllib.request.Request(
            'https://openrouter.ai/api/v1/chat/completions', data=body,
            headers={'Authorization': 'Bearer ' + os.environ['OPENROUTER_API_KEY'],
                     'Content-Type': 'application/json'})
        start = time.time()
        code = 502
        outcome = 'complete'
        headers_sent = False
        try:
            try:
                response = urllib.request.urlopen(req, timeout=60)
            except urllib.error.HTTPError as exc:
                response = exc
            with response:
                code = response.status
                self.send_response(code)
                self.send_header('Content-Type', response.headers.get('Content-Type', 'application/json'))
                # HTTP/1.0 connection-close framing: upstream may use chunked encoding.
                self.send_header('Connection', 'close')
                self.end_headers()
                self.wfile.flush()
                headers_sent = True
                while chunk := response.read1(65536):
                    self.wfile.write(chunk)
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            outcome = 'client_disconnected'
        except Exception as exc:
            outcome = type(exc).__name__
            if not headers_sent:
                self.send_error(502, 'Upstream relay failed')
        finally:
            self.close_connection = True
            print(json.dumps({'status': code, 'seconds': time.time() - start,
                              'outcome': outcome}), flush=True)


if __name__ == '__main__':
    ThreadingHTTPServer(('127.0.0.1', 18089), Handler).serve_forever()
