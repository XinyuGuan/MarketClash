"""Forced SSH command: forward stdin to only the loopback experiment relay."""
import socket
import sys

with socket.create_connection(('127.0.0.1', 18089), timeout=70) as stream:
    stream.sendall(sys.stdin.buffer.read())
    stream.shutdown(socket.SHUT_WR)
    while data := stream.recv(65536):
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
