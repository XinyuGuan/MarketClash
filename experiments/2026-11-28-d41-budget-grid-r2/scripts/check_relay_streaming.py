"""Model-free regression: two relay layers must preserve upstream keepalive bytes."""
import importlib.util
import io
import json
import sys
import threading
import time
import urllib.error
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
import requests


def load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check():
    relay, client = load('relay'), load('relay_client')
    primary = ThreadingHTTPServer(('127.0.0.1', 0), relay.Handler)
    auxiliary = ThreadingHTTPServer(('127.0.0.1', 0), client.Handler)
    for server in (primary, auxiliary):
        threading.Thread(target=server.serve_forever, daemon=True).start()
    client.SSH = [sys.executable, '-c', f'''import socket,sys
body=sys.stdin.buffer.read()
with socket.create_connection(('127.0.0.1',{primary.server_port})) as s:
 s.sendall(body); s.shutdown(socket.SHUT_WR)
 while True:
  b=s.recv(65536)
  if not b:break
  sys.stdout.buffer.write(b);sys.stdout.buffer.flush()
''']
    payload = {'model': 'deepseek/deepseek-v4.1-flash', 'provider': {
        'only': ['deepinfra/fp8'], 'allow_fallbacks': False, 'require_parameters': True}}
    class Response:
        status = 200
        headers = {'Content-Type': 'application/json'}
        def __init__(self):self.chunks = iter([b' '] * 8 + [b'{"ok":true}', b''])
        def __enter__(self):return self
        def __exit__(self, *args):pass
        def read1(self, size):
            time.sleep(.15)
            return next(self.chunks)
    seen = []
    def upstream(req, timeout):
        seen.append(json.loads(req.data))
        return Response()
    try:
        with patch.dict('os.environ', {'OPENROUTER_API_KEY':'fake-local-test'}), patch.object(relay.urllib.request, 'urlopen', upstream):
            start = time.monotonic()
            result = requests.post(f'http://127.0.0.1:{auxiliary.server_port}/api/v1/chat/completions', json=payload, timeout=.6)
            assert result.json() == {'ok': True}
            assert time.monotonic() - start > 1.2
            assert seen == [payload]
        error = urllib.error.HTTPError('local', 429, 'rate limited', {'Content-Type':'application/json'}, io.BytesIO(b'{"error":"rate"}'))
        with patch.dict('os.environ', {'OPENROUTER_API_KEY':'fake-local-test'}), patch.object(relay.urllib.request, 'urlopen', side_effect=error):
            result=requests.post(f'http://127.0.0.1:{auxiliary.server_port}/api/v1/chat/completions', json=payload, timeout=2)
            assert result.status_code == 429 and result.json() == {'error':'rate'}
        print('PASS: response lasting > idle timeout, unchanged payload, HTTP error forwarding; zero API calls')
    finally:
        for server in (primary, auxiliary):server.shutdown();server.server_close()

if __name__ == '__main__':check()
