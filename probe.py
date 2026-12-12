"""Read Eos OSC 1.0 over a Console Lab loopback forward."""
import socket
import struct
import time


def string(value):
    data = value.encode() + b'\0'
    return data + b'\0' * (-len(data) % 4)


def send(sock, address, *args):
    message = string(address) + string(',' + 's' * len(args)) + b''.join(map(string, args))
    sock.sendall(struct.pack('>I', len(message)) + message)


def read(sock, size, deadline):
    buf = bytearray()
    while len(buf) < size:
        sock.settimeout(max(0.01, deadline - time.monotonic()))
        piece = sock.recv(size - len(buf))
        if not piece:
            raise ConnectionError("Console disconnected")
        buf += piece
    return bytes(buf)


def receive(sock, deadline):
    length, = struct.unpack('>I', read(sock, 4, deadline))
    if not 0 < length <= 1048576:
        raise ValueError("Expected OSC 1.0 packet length headers")
    return read(sock, length, deadline)


if __name__ == "__main__":
    import sys
    with socket.create_connection(('127.0.0.1', int(sys.argv[1])), 4) as client:
        send(client, '/eos/ping', 'console-lab')
        send(client, '/eos/get/show/path')
        send(client, '/eos/get/version')
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            try:
                print(receive(client, deadline)[:250])
            except socket.timeout:
                break
