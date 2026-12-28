"""User-triggered transfers over the existing M1 → Pi SSH trust relationship.

Run the worker on M1. Its SSH child places a private Unix socket on the Pi.
Only the Pi lab process uses this socket. There is no second HTTP service,
new SSH credential, or automatic upload of recordings.
"""

from __future__ import annotations

import fcntl
import json
import os
from pathlib import Path
import re
from secrets import token_hex
import select
import shlex
import socket
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace

from tools import storage
from tools.lab import bridge, catalog, library, recordings


SOCKET = library.STATE / "publisher.sock"
HEARTBEAT = 5
EXPIRE = 4 * HEARTBEAT
SSH = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8",
       "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3", storage.PI]


def available():
    try:
        return SOCKET.is_socket() and time.time() - SOCKET.stat().st_mtime < EXPIRE
    except OSError:
        return False


def exchange(request, progress):
    """Pi side. The link relays only one bounded job at a time."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(5)
        try:
            client.connect(str(SOCKET))
        except OSError:
            raise ValueError("M1 is offline. Start the publisher on M1 and retry.") from None
        client.settimeout(1800)
        client.sendall((json.dumps(request) + "\n").encode())
        with client.makefile("rb") as responses:
            for line in responses:
                reply = json.loads(line)
                if "error" in reply:
                    raise ValueError(reply["error"])
                if "done" in reply:
                    return reply["done"]
                progress(reply["message"], reply["step"], reply["total"],
                         transfer_percent=reply.get("percent"))
        raise OSError("M1 disconnected. Your files are safe. Reconnect and retry.")


def forward(server, source, sink):
    """Keep the socket alive only while the M1 is sending heartbeats.

    An SSH connection can outlive a sleeping laptop by hours. Expire stale
    links even during transfers, so a reconnect can take the lock.
    """
    conn, pending = None, b""
    try:
        while True:
            ready, _, _ = select.select([source] if conn else [source, server], [], [], EXPIRE)
            if not ready:
                return
            if source in ready:
                chunk = os.read(source.fileno(), 16384)
                if not chunk:
                    return
                packets = (pending + chunk).split(b"\n")
                pending = packets.pop()
                if len(pending) > 16384:
                    raise ValueError("Invalid publisher response.")
                for reply in packets:
                    obj = json.loads(reply)
                    os.utime(SOCKET)
                    if obj.get("heartbeat"):
                        continue
                    if conn is None:
                        raise ValueError("Unexpected publisher response.")
                    conn.sendall(reply + b"\n")
                    if "done" in obj or "error" in obj:
                        conn.close()
                        conn = None
            if server in ready:
                conn, _ = server.accept()
                conn.settimeout(5)
                with conn.makefile("rb") as stream:
                    line = stream.readline(4096)
                if not line.endswith(b"\n"):
                    conn.close()
                    conn = None
                    continue
                sink.write(line)
                sink.flush()
    finally:
        if conn is not None:
            conn.close()


def relay(catalog_socket):
    """Small SSH stdio relay running as the existing Pi user."""
    bridge.location()
    forwarded = bridge.link_path(catalog_socket)
    with (SOCKET.parent / "publisher.lock").open("a") as lock, socket.socket(socket.AF_UNIX) as server:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            forwarded.unlink(missing_ok=True)
            return  # An existing connection holds the lock. The worker will retry.
        SOCKET.unlink(missing_ok=True)
        server.bind(str(SOCKET))
        SOCKET.chmod(0o600)
        os.utime(SOCKET, (0, 0))
        server.listen(1)
        try:
            library.save(bridge.LINK, {"socket": catalog_socket})
            forward(server, sys.stdin.buffer, sys.stdout.buffer)
        finally:
            bridge.LINK.unlink(missing_ok=True)
            forwarded.unlink(missing_ok=True)
            SOCKET.unlink(missing_ok=True)


def run(*args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True, timeout=1500)


def transfer(send, message, step, total, command, *args):
    """Forward rsync's cumulative file progress over the existing SSH link."""
    flags = ["--info=progress2", "--no-inc-recursive", "--outbuf=N", "--timeout=180",
             "-e", "ssh -o BatchMode=yes -o ConnectTimeout=8 -o ServerAliveInterval=15"]
    with subprocess.Popen([command, *flags, *args], stdout=subprocess.PIPE, text=True,
                          env=dict(os.environ, LC_ALL="C")) as process:
        last = -1
        try:
            for line in process.stdout:
                match = re.match(r"\s*([\d,]+)\s+(\d+)%", line)
                if not match:
                    continue
                sent = int(match[1].replace(",", ""))
                percent = int(match[2])
                if percent != last:
                    send(f"{message} · {sent / 1024**2:.1f} MiB · {percent}%", step, total, percent)
                    last = percent
            if process.wait():
                raise subprocess.CalledProcessError(process.returncode, process.args)
        finally:
            if process.poll() is None:
                process.terminate()


def restore_check(path, record):
    """Pull through a fresh, independent DVC cache and check every payload file."""
    with recordings.restored(path) as restored:
        files = library.read(record)["files"]
        storage.verify(restored, files)
        return library.digest(files)


def valid_report(name):
    parts = Path(name).parts
    if len(parts) == 1:
        return name in ("capture.json", "review.json")
    return (len(parts) == 2 and library.VERSION.fullmatch(parts[0])
            and parts[1] in library.EXPORTS)


def receive_reports(key, expected):
    """Copy only app reports, never clobber a locally modified analysis version."""
    dest = library.folder(key)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".incoming-") as tmp:
        run("rsync", "-rt", "--checksum", f"{storage.PI}:{storage.PI_ROOT}/{dest}/", f"{tmp}/")
        files = storage.inventory(Path(tmp))
        if (library.digest(files) != expected or "capture.json" not in files
                or not all(valid_report(name) for name in files)):
            raise ValueError("Report files changed during transfer. Check the recording and retry.")
        if dest.exists():
            old = storage.inventory(dest)
            # M1 can also have newer versions created by streamed reanalysis.
            for name in old.keys() & files.keys():
                if name != "review.json" and old[name] != files[name]:
                    raise ValueError("Different reports already exist on M1. Preserved both sources.")
        dest.mkdir(exist_ok=True)
        for name in files:
            target = dest / name
            target.parent.mkdir(exist_ok=True)
            (Path(tmp) / name).replace(target)
        saved = storage.inventory(dest)
        if any(saved.get(name) != info for name, info in files.items()):
            raise ValueError("Analysis reports did not verify on M1.")
    return library.digest(files)


def perform(request, send):
    """M1 accepts only server-generated IDs. Never execute browser-supplied commands."""
    operation = request["op"]
    if operation not in ("publish", "publish-session"):
        raise ValueError("Unknown archive operation.")
    guided = operation == "publish-session"
    key = request["id"]
    path = library.session(key) if guided else library.raw(key)
    record = storage.CATALOG / f"{path}.json"
    display_id = catalog.identity(path)
    settings = library.display(display_id)
    if settings.get("trashed"):
        raise ValueError("Restore this experiment from Trash first.")
    name = request.get("name")
    if name is not None:
        name = library.checked_name(name)
    send("Copying and verifying the recording", 1, 4)
    storage.ingest(path, False, record, transfer=lambda *args: transfer(
        send, "Copying the recording to M1", 1, 4, *args))
    files = storage.inventory(path)
    if library.digest(files) != request["raw"]:
        raise ValueError("The recording changed during transfer. Neither source was removed.")
    meta = library.read(path / ("session.json" if guided else "experiment.json"))
    if meta["id"] != key or (guided and meta.get("complete") is not True):
        raise ValueError("Unexpected recording identity.")
    send("Publishing to the M1 DVC store", 2, 4)
    storage.publish(path, record, SimpleNamespace(
        revision=meta["revision"], source="pi", captured_at=meta["captured_at"],
        status="guided" if guided else "lab", remote="m1", dry_run=False))
    send("Restoring into a fresh cache and checking SHA-256", 3, 4)
    verified = restore_check(path, record)
    if verified != request["raw"]:
        raise ValueError("DVC restore check failed. The Pi copy is unchanged.")
    if guided:
        send("Verifying the guided session", 4, 4)
        reports = None
    else:
        send("Verifying the analysis reports", 4, 4)
        reports = receive_reports(key, request["reports"])
    if name is not None and "name" not in settings:
        library.change_display(display_id, {"name": name})
    return {"raw": verified, "reports": reports, "files": len(files),
            "pointer": str(path) + ".dvc", "dvc": Path(f"{path}.dvc").read_text()}


def serve_link(link):
    finished = threading.Event()
    writing = threading.Lock()

    def respond(body):
        with writing:
            link.stdin.write(json.dumps(body) + "\n")
            link.stdin.flush()

    def heartbeat():
        try:
            while not finished.is_set():
                respond({"heartbeat": True})
                finished.wait(HEARTBEAT)
        except (OSError, ValueError):
            link.terminate()

    sender = threading.Thread(target=heartbeat, daemon=True)
    sender.start()
    try:
        handle_requests(link.stdout, respond)
    finally:
        finished.set()
        sender.join(timeout=2)


def handle_requests(requests, respond):
    def progress(message, step, total, percent=None):
        respond({"message": message, "step": step, "total": total, "percent": percent})

    for line in requests:
        try:
            done = perform(json.loads(line), progress)
        except subprocess.CalledProcessError as exc:
            print(f"Publisher failed: {exc}", file=sys.stderr)
            respond({"error": f"{exc.cmd[0]} failed on M1. Check storage and the connection, then retry."})
        except (ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired) as exc:
            respond({"error": str(exc)[:400]})
        else:
            respond({"done": done})


def worker():
    """Maintain one outgoing SSH connection for publication and catalog requests."""
    command = f"cd {shlex.quote(storage.PI_ROOT)} && exec python3 -u -m tools.lab.publisher"
    with bridge.serving() as address:
        while True:
            try:
                directory = subprocess.check_output([*SSH, command + " location"], text=True,
                                                    timeout=20).strip()
                if not directory.startswith("/") or any(c in directory for c in ":\r\n"):
                    raise ValueError("Unexpected catalog socket directory.")
                name = f"catalog-{token_hex(8)}.sock"
                forward_socket = f"{directory}/{name}:{address}"
                args = [*SSH[:-1], "-o", "ExitOnForwardFailure=yes", "-R", forward_socket,
                        SSH[-1], f"{command} link {name}"]
                with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      text=True) as link:
                    try:
                        serve_link(link)
                    finally:
                        link.terminate()
            except (subprocess.SubprocessError, OSError, ValueError) as exc:
                print(f"Reconnecting to Pi: {exc}", file=sys.stderr)
            time.sleep(5)


if __name__ == "__main__":
    if sys.argv[1:] == ["location"]:
        print(bridge.location())
    elif len(sys.argv) == 3 and sys.argv[1] == "link":
        relay(sys.argv[2])
    elif sys.argv[1:] == ["worker"]:
        worker()
    else:
        raise SystemExit("Use python3 -m tools.lab.publisher worker on M1.")
