"""Small local diagnostics. Only predefined result codes leave this module."""
from ipaddress import ip_address, IPv4Address
import os
from pathlib import Path
from queue import Empty, Queue
import socket
import subprocess
import sys
import threading

LOOPBACK = "127.0.0.1"
LIMIT = 4


def loopback():
    """Exchange a marker between a local TCP client and a temporary listener."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind((LOOPBACK, 0))
            listener.listen(1)
            listener.settimeout(2)
            with socket.create_connection(listener.getsockname(), timeout=2) as client:
                with listener.accept()[0] as peer:
                    peer.settimeout(2)
                    if peer.getpeername() != client.getsockname():
                        return "tcp_error"
                    client.sendall(b"N")
                    if peer.recv(1) != b"N":
                        return "tcp_error"
                    peer.sendall(b"K")
                    if client.recv(1) != b"K":
                        return "tcp_error"
        return "tcp_ok"
    except OSError:
        return "tcp_error"


def _resolve(local):
    # The trailing dot keeps the public query independent of DNS search suffixes.
    name = "localhost" if local else "example.org."
    try:
        answers = socket.getaddrinfo(name, None, family=socket.AF_UNSPEC, type=socket.SOCK_STREAM)
        addresses = [ip_address(row[4][0]) for row in answers]
        if addresses and local:
            return "local_ok" if all(a.is_loopback for a in addresses) else "local_other"
        if addresses:
            return "dns_ok" if any(a.is_global for a in addresses) else "dns_other"
    except (OSError, ValueError):
        pass
    return "local_error" if local else "dns_error"


def resolve(local):
    mailbox = Queue(maxsize=1)
    worker = threading.Thread(target=lambda: mailbox.put(_resolve(local)), daemon=True)
    worker.start()
    try:
        return mailbox.get(timeout=LIMIT)
    except Empty:
        return "local_timeout" if local else "dns_timeout"


def _default(routes):
    if not routes:
        return "no_default"
    best = min(metric for metric, _ in routes)
    choices = {via for metric, via in routes if metric == best}
    if len(choices) > 1:
        return "mixed_routes"
    return "via_router" if choices.pop() else "direct_route"


def windows_routes(table):
    """Parse active route.exe rows. Persistent routes lack the interface column."""
    routes = []
    active_rows = 0
    for line in table.splitlines():
        columns = line.split()
        if len(columns) < 5:
            continue
        try:
            network = IPv4Address(columns[0])
            mask = IPv4Address(columns[1])
            IPv4Address(columns[-2])
            metric = int(columns[-1])
        except ValueError:
            continue
        active_rows += 1
        if int(network) or int(mask):
            continue
        try:
            via = bool(int(IPv4Address(" ".join(columns[2:-2]))))
        except ValueError:
            # Localized On-link labels may consist of several words.
            via = False
        routes.append((metric, via))
    return _default(routes) if active_rows else "route_unknown"


def linux_routes(table):
    """Read the kernel IPv4 route table, skipping rejected and inactive entries."""
    lines = table.splitlines()
    if not lines or lines[0].split()[:4] != ["Iface", "Destination", "Gateway", "Flags"]:
        return "route_unknown"
    routes = []
    for line in lines[1:]:
        fields = line.split()
        if not fields:
            continue
        if len(fields) < 8:
            return "route_unknown"
        try:
            flags = int(fields[3], 16)
            if not (flags & 1) or flags & 0x200:
                continue
            if int(fields[1], 16) or int(fields[7], 16):
                continue
            routes.append((int(fields[6]), bool(int(fields[2], 16))))
        except ValueError:
            return "route_unknown"
    return _default(routes)


def route():
    try:
        if sys.platform == "win32":
            command = Path(os.environ["SystemRoot"]) / "System32" / "route.exe"
            result = subprocess.run(
                [str(command), "print", "-4"], check=True, timeout=LIMIT,
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            )
            return windows_routes(result.stdout.decode("ascii", errors="replace"))
        if sys.platform.startswith("linux"):
            return linux_routes(Path("/proc/net/route").read_text(encoding="ascii", errors="replace"))
    except (KeyError, OSError, subprocess.SubprocessError):
        pass
    return "route_unknown"


def diagnose(public_dns=False):
    return {
        "tcp": loopback(),
        "localhost": resolve(True),
        "route": route(),
        "dns": resolve(False) if public_dns else "dns_skipped",
    }
