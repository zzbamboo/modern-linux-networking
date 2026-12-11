#!/usr/bin/env python3
"""在隔离命名空间中观察一次 TCP 连接；运行方法见同目录 README。"""

import argparse
import socket


ADDRESS = ("192.0.2.2", 39004)
TIMEOUT = 120


def receive_to_eof(connection):
    chunks = []
    while True:
        chunk = connection.recv(4096)
        if not chunk:
            return b"".join(chunks)
        chunks.append(chunk)


def serve():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.settimeout(TIMEOUT)
        listener.bind(ADDRESS)
        listener.listen(1)
        print("listening:", ADDRESS, flush=True)
        connection, peer = listener.accept()
        with connection:
            connection.settimeout(TIMEOUT)
            print("accepted:", peer, flush=True)
            data = receive_to_eof(connection)
            print("received EOF; payload:", data, flush=True)
            input("观察 CLOSE-WAIT 后按回车，发送响应并关闭：")
            connection.sendall(b"received:" + data)


def connect():
    with socket.create_connection(ADDRESS, timeout=TIMEOUT) as connection:
        print("connected:", connection.getsockname(), ADDRESS, flush=True)
        input("观察 ESTABLISHED 后按回车，发送数据并半关闭：")
        connection.sendall(b"hello-tcp")
        connection.shutdown(socket.SHUT_WR)
        print("write side closed; waiting for response and EOF", flush=True)
        print("response:", receive_to_eof(connection), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("server", "client"))
    args = parser.parse_args()
    try:
        if args.role == "server":
            serve()
        else:
            connect()
    except (OSError, EOFError) as exc:
        parser.exit(1, f"实验中断：{exc}\n")
    except KeyboardInterrupt:
        parser.exit(130, "实验已停止。\n")


if __name__ == "__main__":
    main()
