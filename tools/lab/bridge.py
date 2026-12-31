"""Private catalog requests multiplexed over the M1 publisher's SSH connection.

Both endpoints use owner-only Unix sockets. Only the M1 side resolves file
names. The Pi gets summary metadata, an explicitly requested result, or a
bounded stream of verified frames for a running analysis.
"""

from __future__ import annotations

from contextlib import contextmanager
import csv
import hashlib
import io
import itertools
import json
import logging
import os
import sys
from pathlib import Path
import re
import socket
import socketserver
import subprocess
import tempfile
import threading

from tools import storage
from tools.lab import catalog, library, recordings

LINK = library.STATE / "catalog-link.json"
LINK_NAME = re.compile(r"catalog-[0-9a-f]{16}\.sock")
MAX_HEADER = 1024**2
WINDOW = 256 * 1024  # Cap queued image data on the shared SSH connection.
OFFLINE = "M1 is unavailable. Reconnect the M1 publisher and retry."


class Offline(ValueError):
    pass


def send(stream, header, data=None, *, acknowledgments=None):
    if data is not None:
        if not 0 < len(data) <= recordings.MAX_FILE:
            raise ValueError("File exceeds the transfer limit or is empty.")
        header = dict(header, size=len(data), sha256=hashlib.sha256(data).hexdigest())
        if acknowledgments is not None and len(data) > WINDOW:
            header["window"] = WINDOW
    line = json.dumps(header, allow_nan=False, separators=(",", ":")).encode() + b"\n"
    if len(line) > MAX_HEADER:
        raise ValueError("Catalog message too large.")
    stream.write(line)
    if data is not None:
        window = header.get("window", len(data))
        for start in range(0, len(data), window):
            if start and receive(acknowledgments) != {"received": start}:
                raise ValueError("Unexpected transfer offset.")
            stream.write(memoryview(data)[start:start + window])
            stream.flush()
    stream.flush()


def receive(stream, *, binary=False, check=None):
    line = stream.readline(MAX_HEADER + 1)
    if not line:
        raise Offline(OFFLINE)
    if not line.endswith(b"\n") or len(line) > MAX_HEADER:
        raise ValueError("Invalid M1 response.")
    header = json.loads(line)
    if not isinstance(header, dict):
        raise ValueError("Unexpected catalog response.")
    if "error" in header:
        raise ValueError(header["error"])
    if not binary:
        if "size" in header:
            raise ValueError("Unexpected file transfer.")
        return header
    size = header.get("size")
    if type(size) is not int or not 0 < size <= recordings.MAX_FILE:
        raise ValueError("Invalid transfer size.")
    if "window" in header:
        if header["window"] != WINDOW or not stream.writable():
            raise ValueError("Invalid transfer window.")
        data = bytearray()
        for start in range(0, size, WINDOW):
            if check:
                check()
            if start:
                send(stream, {"received": start})
            amount = min(WINDOW, size - start)
            block = stream.read(amount)
            if len(block) != amount:
                raise Offline(OFFLINE)
            data.extend(block)
    else:
        data = stream.read(size)
    if len(data) != size or hashlib.sha256(data).hexdigest() != header["sha256"]:
        raise ValueError("Interrupted or corrupt transfer. Retry with M1 connected.")
    return header, data


def location():
    folder = library.STATE
    if folder.resolve() != Path.cwd() / folder:
        raise ValueError("Unexpected publisher location.")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    return folder.resolve()


def link_path(name):
    if not isinstance(name, str) or not LINK_NAME.fullmatch(name):
        raise ValueError("Invalid catalog link.")
    path = library.STATE / name
    if path.is_symlink() or not path.is_socket():
        raise Offline(OFFLINE)
    return path


@contextmanager
def connect(request, timeout=5):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        try:
            sock.settimeout(3)
            try:
                address = link_path(library.read(LINK)["socket"])
            except (ValueError, TypeError, KeyError) as exc:
                raise Offline(OFFLINE) from exc
            sock.connect(str(address))
            sock.settimeout(timeout)
            with sock.makefile("rwb") as stream:
                send(stream, request)
                yield stream
        except OSError as exc:
            raise Offline(OFFLINE) from exc


def query(op, key=None):
    with connect({"op": op, "id": key}) as conn:
        return receive(conn)


def artifact(key, file_id, preview=False):
    with connect({"op": "file", "id": key, "file": file_id, "preview": preview}, timeout=30) as conn:
        return receive(conn, binary=True)


def save_reports(meta, folder):
    """The ack covers all five reports and the exact source inventory."""
    request = {"op": "save", "id": meta["id"], "version": folder.name,
               "fingerprint": meta["fingerprint"]}
    checksums = {}
    with connect(request, timeout=60) as conn:
        for name in sorted(library.EXPORTS):
            data = (folder / name).read_bytes()
            checksums[name] = hashlib.sha256(data).hexdigest()
            send(conn, {"name": name}, data)
        if receive(conn) != {"saved": folder.name, "checksums": checksums}:
            raise ValueError("Could not verify the new reports on M1. Refresh the catalog.")


def store(entry, request, source):
    version = request["version"]
    if not entry.info["replay"] or not library.VERSION.fullmatch(version):
        raise ValueError("Invalid analysis destination.")
    if request["fingerprint"] != entry.info["fingerprint"]:
        raise ValueError("The recording changed during replay. No results saved.")
    parent = entry.results
    if parent.resolve() != Path.cwd() / parent:
        raise ValueError("Unexpected analysis folder.")
    parent.mkdir(parents=True, exist_ok=True)
    destination = parent / version
    if destination.exists() or destination.is_symlink():
        raise ValueError("That analysis already exists. Earlier results were preserved.")
    checksums = {}
    with tempfile.TemporaryDirectory(dir=parent, prefix=".analysis-") as tmp:
        for name in sorted(library.EXPORTS):
            header, data = receive(source, binary=True)
            if header["name"] != name:
                raise ValueError("Unexpected report file.")
            file = Path(tmp) / name
            file.write_bytes(data)
            checksums[name] = hashlib.sha256(file.read_bytes()).hexdigest()
            if checksums[name] != header["sha256"]:
                raise ValueError("Report verification failed.")
        result = library.read(Path(tmp) / "analysis.json")
        if result["id"] != entry.key or result["fingerprint"] != entry.info["fingerprint"]:
            raise ValueError("Analysis and recording identifiers disagree.")
        Path(tmp).rename(destination)
    return {"saved": version, "checksums": checksums}


def result_file(entry, request):
    selected = entry.artifacts().get(request["file"])
    if not selected:
        raise ValueError("That result is unavailable. Refresh the catalog.")
    path, descriptor = selected
    if descriptor["bytes"] > recordings.MAX_FILE:
        raise ValueError("This report is too large for the browser. Open it on M1.")
    if descriptor["version"] == "Derived files":
        data = recordings.verified(entry, path.relative_to(entry.path).as_posix())
    else:
        data = path.read_bytes()
    if path.suffix == ".csv" and request.get("preview") is True:
        stream = io.StringIO(data.decode("utf-8-sig"), newline="")
        rows = list(itertools.islice(csv.reader(stream), 52))
        # Preserve complete rows (including quoted delimiters and embedded newlines).
        data = json.dumps({"rows": [r[:64] for r in rows[:51]], "more": len(rows) > 51,
                           "columns": max((len(row) for row in rows), default=0)}).encode()
        return dict(descriptor, table=True), data
    return descriptor, data


def manage(key, request):
    if key in catalog.REPORTS:
        raise ValueError("Study reports cannot be managed.")
    if library.RUN_ID.fullmatch(key):
        record = storage.CATALOG / f"{library.raw(key)}.json"
        if not record.is_file():
            return {"found": False}
    catalog.lookup(key)
    action = request.get("action")
    if action == "rename":
        if library.display(key).get("trashed"):
            raise ValueError("Restore this experiment before renaming it.")
        changes = {"name": library.checked_name(request.get("name"))}
    elif action in ("trash", "restore"):
        changes = {"trashed": action == "trash"}
    else:
        raise ValueError("Unknown catalog action.")
    return {"found": True, "display": library.change_display(key, changes)}


def respond(request, source, sink):
    op = request["op"]
    if op in ("model-list", "model-file"):
        roots = (Path("models"), Path("runs"), Path(".storage/research-guild/runs"))
        def checked_model(value):
            if not isinstance(value, str) or len(value) > 500:
                raise ValueError("Invalid model path.")
            path = Path(value)
            if path.is_absolute() or ".." in path.parts or path.suffix.lower() != ".onnx":
                raise ValueError("Choose an ONNX file from a model folder.")
            resolved = path.resolve(strict=True)
            if not any(resolved.is_relative_to(root.resolve()) for root in roots):
                raise ValueError("Model is outside the available folders.")
            if not resolved.is_file() or not 0 < resolved.stat().st_size <= recordings.MAX_FILE:
                raise ValueError("M1 model must be a nonempty ONNX file up to 32 MiB.")
            return resolved
        if op == "model-list":
            files = []
            for root in roots:
                if root.is_dir():
                    for path in root.rglob("*.onnx"):
                        try:
                            checked = checked_model(str(path))
                            files.append({"path": str(path), "bytes": checked.stat().st_size})
                        except (OSError, ValueError):
                            continue
                        if len(files) >= 500:
                            break
                if len(files) >= 500:
                    break
            return send(sink, {"files": files})
        model = checked_model(request.get("path"))
        data = model.read_bytes()
        return send(sink, {"path": str(request["path"])}, data)
    if op == "list":
        return send(sink, catalog.entries())
    key = catalog.checked(request["id"])
    if op == "manage":
        return send(sink, manage(key, request))
    entry = catalog.lookup(key)
    if op == "detail":
        return send(sink, entry.detail())
    if entry.info.get("trashed"):
        raise ValueError("Restore this experiment from Trash first.")
    if op == "file":
        return send(sink, *result_file(entry, request), acknowledgments=source)
    if op == "study":
        with recordings.source(entry, request) as recording:
            meta, names = recordings.prepare(recording, request)
            send(sink, meta)
            for index in recordings.indices(meta):
                # The Pi requests only the next frame it is ready to process.
                if receive(source) != {"frame": index}:
                    raise ValueError("Unexpected frame request.")
                data = recordings.verified(recording, names[index])
                send(sink, {"index": index}, data, acknowledgments=source)
        return
    if op == "save":
        return send(sink, store(entry, request, source))
    raise ValueError("Unsupported catalog operation.")


class CatalogHandler(socketserver.StreamRequestHandler):
    timeout = 120

    def handle(self):
        try:
            respond(receive(self.rfile), self.rfile, self.wfile)
        except (ConnectionError, TimeoutError, Offline):
            return  # The operator cancelled the replay or closed a report.
        except Exception as exc:
            logging.exception("Catalog request failed")
            message = str(exc) if isinstance(exc, ValueError) else "Check the collection and reports on M1."
            if isinstance(exc, subprocess.SubprocessError):
                message = "M1 could not retrieve the recording from its DVC store."
            try:
                send(self.wfile, {"error": message[:400]})
            except OSError:
                pass


@contextmanager
def serving():
    """A private SSH target on M1. Catalog reads stay responsive during transfers."""
    with tempfile.TemporaryDirectory(prefix="cv-catalog-") as folder:
        address = Path(folder) / "catalog.sock"
        with socketserver.ThreadingUnixStreamServer(str(address), CatalogHandler) as server:
            address.chmod(0o600)
            server.daemon_threads = True
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield address
            finally:
                server.shutdown()
                thread.join()
