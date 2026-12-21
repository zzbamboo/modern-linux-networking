"""IPv4 TCP endpoints for the isolated mln-left / mln-router / mln-right lab."""

import socket
import sys

# Linux v6.1.194 UAPI: linux/in.h and linux/netfilter_ipv4.h.
IP_TRANSPARENT = 19
SO_ORIGINAL_DST = 80
TARGET = ("198.51.100.2", 8080)


def serve(mode):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if mode == "tproxy":
            listener.setsockopt(socket.IPPROTO_IP, IP_TRANSPARENT, 1)
        listener.bind(TARGET if mode == "direct" else ("192.0.2.254", 18080))
        listener.listen(4)
        print("ready", mode, listener.getsockname(), flush=True)
        while True:
            conn, peer = listener.accept()
            with conn:
                print("peer", peer, "local", conn.getsockname(), flush=True)
                if mode == "redirect":
                    addr = conn.getsockopt(socket.IPPROTO_IP, SO_ORIGINAL_DST, 16)
                    print("original", socket.inet_ntoa(addr[4:8]),
                          int.from_bytes(addr[2:4], "big"), flush=True)
                conn.sendall((mode + "\n").encode("ascii"))


def request():
    with socket.create_connection(TARGET, timeout=3) as conn:
        with conn.makefile("rb") as response:
            result = response.readline(64)
            if result not in (b"direct\n", b"redirect\n", b"tproxy\n"):
                raise OSError("unexpected or incomplete lab response")
            print(result.decode("ascii").rstrip("\n"))


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("direct", "redirect", "tproxy", "request"):
        sys.exit("usage: probe.py direct|redirect|tproxy|request")
    try:
        if sys.argv[1] == "request":
            request()
        else:
            serve(sys.argv[1])
    except KeyboardInterrupt:
        pass
    except OSError as error:
        sys.exit(str(error))
