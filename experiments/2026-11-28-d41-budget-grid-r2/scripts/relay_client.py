"""Local HTTP adapter for a forced-command SSH pipe; no general port forwarding."""
import subprocess
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = '/opt/marketclash-generalization'
SSH = ['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
       '-o', 'IdentitiesOnly=yes', '-o', 'StrictHostKeyChecking=yes',
       '-o', 'UserKnownHostsFile=' + BASE + '/relay_known_hosts',
       '-i', BASE + '/relay_ed25519', 'root@168.144.61.52']


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        request = b'GET /health HTTP/1.0\r\nConnection: close\r\n\r\n'
        self.forward(request)

    def do_POST(self):
        if self.path != '/api/v1/chat/completions':
            self.send_error(404)
            return
        body = self.rfile.read(int(self.headers['Content-Length']))
        request = (f'POST {self.path} HTTP/1.0\r\nContent-Type: application/json\r\n'
                   f'Content-Length: {len(body)}\r\nConnection: close\r\n\r\n').encode() + body
        self.forward(request)

    def forward(self, request):
        started = False
        try:
            # Forward headers and each available chunk immediately. Buffering the
            # whole generation turns a 60-second idle timeout into a total limit.
            with tempfile.TemporaryFile() as errors, subprocess.Popen(
                SSH, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors
            ) as proc:
                try:
                    proc.stdin.write(request)
                    proc.stdin.close()
                    first = proc.stdout.readline()
                    if not first.startswith(b'HTTP/'):
                        self.send_error(502, 'Restricted SSH relay unavailable')
                        return
                    started = True
                    self.wfile.write(first)
                    self.wfile.flush()
                    while chunk := proc.stdout.read1(65536):
                        self.wfile.write(chunk)
                        self.wfile.flush()
                    proc.wait(timeout=5)
                    if proc.returncode:
                        print('SSH relay exit', proc.returncode, flush=True)
                finally:
                    if proc.poll() is None:
                        proc.terminate()
                        try:
                            proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                            proc.wait()
        except (BrokenPipeError, ConnectionResetError):
            print('Relay caller disconnected', flush=True)
        except Exception as exc:
            print('Relay failed', type(exc).__name__, flush=True)
            if not started:
                self.send_error(502, type(exc).__name__)
        finally:
            self.close_connection = True


if __name__ == '__main__':
    ThreadingHTTPServer(('127.0.0.1', 18089), Handler).serve_forever()
