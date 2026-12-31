"""Version complete experiment folders. Run from the ChessVision repository root."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


CATALOG = Path("storage/catalog")
INCOMING = Path(".storage/incoming")
PI = os.environ.get("CHESSVISION_PI_SSH_HOST", "cv-pi")
PI_ROOT = "ChessVision"
ROOTS = ("data/sessions", "data/setup", "data/experiments", "data/releases",
         "data/calibration", "runs", "models", "results/step-4-board-geometry")


def target(name):
    path = Path(name)
    if (str(path.parent) not in ROOTS and name != "data/phone_tests"
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", path.name)
            or str(path) != name or path.resolve() != Path.cwd() / path):
        raise ValueError("Use a repository-relative collection/id without symlinks")
    return path


def inventory(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"Expected a directory: {root}")
    files = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Unsupported link: {path}")
        if path.is_dir() or path.name == ".DS_Store":
            continue
        if not path.is_file() or path.name in {".env", ".gitignore", ".dvcignore"}:
            raise ValueError(f"Unexpected file: {path}")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        files[path.relative_to(root).as_posix()] = [path.stat().st_size, digest.hexdigest()]
    if not files:
        raise ValueError(f"Empty collection: {root}")
    return files


def run(*args):
    print("+", *args, flush=True)
    subprocess.run(args, check=True)


def verify(path, expected):
    actual = inventory(path)
    if actual != expected:
        raise ValueError(f"Content mismatch in {path}. Preserve both sources and assign a new ID.")
    print(f"Verified {path}: {len(actual)} files")


def capacity(files):
    size = sum(info[0] for info in files.values())
    if shutil.disk_usage(".").free < 20 * 1024**3 + 3 * size:
        raise ValueError("Insufficient free space for workspace, cache, store and 20 GiB reserve")


def remote_inventory(folder):
    # Reuse the same hashing routine without requiring project dependencies on the Pi.
    import inspect
    program = ("import hashlib, json\nfrom pathlib import Path\n" +
               inspect.getsource(inventory) + f"\nprint(json.dumps(inventory(Path({folder!r}))))")
    return json.loads(subprocess.check_output(
        ["ssh", PI, "python3 -"], input=program, text=True))


def ingest(path, dry, record, *, transfer=None):
    if not str(path).startswith(("data/sessions/", "data/setup/", "data/experiments/", "data/calibration/")):
        raise ValueError("Ingest accepts Pi capture folders only")
    source = f"{PI_ROOT}/{path}"
    files = remote_inventory(source)
    if record.exists() and json.loads(record.read_text())["files"] != files:
        raise ValueError("This ID already refers to different content in the catalog")
    if path.exists():
        verify(path, files)
        return
    capacity(files)
    if dry:
        print(f"Would copy {len(files)} files from {PI}:{source} to {path}")
        return
    staging = INCOMING / path
    staging.mkdir(parents=True, exist_ok=True)
    copy = transfer or run
    copy("rsync", "-art", "--checksum", "--partial", "--exclude=.DS_Store",
         f"{PI}:{source}/", f"{staging}/")
    verify(staging, files)
    if remote_inventory(source) != files:
        raise ValueError("Source changed during transfer. Wait until capture finishes.")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise ValueError("Destination appeared during transfer")
    staging.rename(path)


def publish(path, record, args):
    files = inventory(path)
    pointer = Path(f"{path}.dvc")
    if record.exists():
        verify(path, json.loads(record.read_text())["files"])
    elif pointer.exists():
        raise ValueError("Existing DVC pointer has no catalog entry. Inspect before importing.")
    if subprocess.check_output(["git", "ls-files", "--", str(path)]):
        raise ValueError("This folder contains Git-tracked files")
    if args.dry_run:
        print(f"Would publish {len(files)} files under {path} via {args.remote}")
        return
    if not record.exists():
        capacity(files)
        record.parent.mkdir(parents=True, exist_ok=True)
        info = dict(path=str(path), source=args.source, capture_revision=args.revision,
                    captured_at=args.captured_at, settings=[k for k in files if k.endswith(".json")],
                    status=args.status, files=files)
        with record.open("x") as out:
            json.dump(info, out, indent=2, sort_keys=True)
            out.write("\n")
    run("dvc", "add", "--no-relink", str(path))
    verify(path, files)
    run("dvc", "push", "-r", args.remote, str(pointer))
    ignore = path.parent / ".gitignore"
    run("git", "add", "--", record, pointer, *([ignore] if ignore.exists() else []))


def deploy(path, files, dry):
    if path.parent != Path("models") or not any(k.endswith(".onnx") for k in files):
        raise ValueError("Deploy requires a models/<id> release containing ONNX")
    verify(path, files)
    root = "ChessVision/models"
    temp = f"{root}/.incoming-{path.name}"
    if dry:
        print(f"Would deploy {path} to {PI} and switch {root}/current")
        return
    run("ssh", PI, f"mkdir -p {temp}")
    run("rsync", "-art", "--checksum", "--partial", "--exclude=.DS_Store",
        f"{path}/", f"{PI}:{temp}/")
    if remote_inventory(temp) != files:
        raise ValueError("Pi release failed verification")
    # Refuse an existing release ID. Rename the symlink atomically after verification.
    subprocess.run(["ssh", PI, "python3 -"], check=True, text=True, input=f"""
from pathlib import Path
root = Path('{root}')
release = root / '{path.name}'
current = root / 'current'
if release.exists() or release.is_symlink() or (current.exists() and not current.is_symlink()):
    raise SystemExit('Conflicting Pi release or current directory')
Path('{temp}').rename(release)
if current.is_symlink():
    backup = root / '.previous-link'
    backup.symlink_to(current.readlink())
    backup.replace(root / 'previous')
link = root / '.current-link'
link.symlink_to(release.name)
link.replace(current)
""")


def configure(role):
    if role == "m1":
        root = Path.home() / "chessvision-storage"
        for folder in ("dvc-store", "incoming", "inventories", "archives"):
            (root / folder).mkdir(parents=True, exist_ok=True, mode=0o700)
        url = str(root / "dvc-store")
    else:
        home = subprocess.check_output(["ssh", "cv-m1", "pwd"], text=True).strip()
        if not re.fullmatch(r"/[A-Za-z0-9_./-]+", home):
            raise ValueError("Expected the M1 login directory")
        url = f"ssh://cv-m1{home}/chessvision-storage/dvc-store"
    run("dvc", "remote", "add", "--local", "-d", "m1", url)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["configure", "status", "list", "ingest", "publish",
                                            "fetch", "verify", "deploy", "rollback"])
    parser.add_argument("id", nargs="?", help="Collection/id, e.g. data/setup/specs-30deg")
    parser.add_argument("--remote", default="m1")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source", choices=["pi", "m1", "m4", "unknown"], default="unknown")
    parser.add_argument("--revision", default="unknown")
    parser.add_argument("--captured-at", default="unknown")
    parser.add_argument("--status", default="imported")
    args = parser.parse_args()
    if not Path(".dvc").is_dir():
        parser.error("Run from the DVC project root")
    if args.command == "configure":
        if args.id not in ("m1", "m4") or args.dry_run:
            parser.error("Usage: configure m1 or configure m4")
        configure(args.id)
        return
    if args.command == "rollback":
        if args.dry_run:
            print("Would restore the Pi's previous model release")
            return
        subprocess.run(["ssh", PI, "python3 -"], check=True, text=True, input="""
from pathlib import Path
root = Path('ChessVision/models')
previous = root / 'previous'
if not previous.is_symlink() or not previous.is_dir():
    raise SystemExit('No previous model release')
link = root / '.rollback-link'
link.symlink_to(previous.readlink())
link.replace(root / 'current')
""")
        return
    if args.command == "status":
        print(f"Local free: {shutil.disk_usage('.').free / 1024**3:.1f} GiB")
        print("Pending:", [str(p) for p in INCOMING.glob("**/*") if p.is_file()][:20])
        run("dvc", "remote", "list")
        for host in ("cv-m1", PI):
            subprocess.run(["ssh", "-oBatchMode=yes", "-oConnectTimeout=5", host, "df -h ."])
        return
    if args.command == "list":
        for record in sorted(CATALOG.rglob("*.json")):
            print(json.loads(record.read_text())["path"])
        return
    if not args.id:
        parser.error("A collection/id is required")
    path = target(args.id)
    if path.parent == Path("models") and path.name in {"current", "previous"}:
        parser.error("Reserved release name")
    record = CATALOG / f"{path}.json"
    if args.command == "ingest":
        ingest(path, args.dry_run, record)
    elif args.command == "publish":
        publish(path, record, args)
    else:
        files = json.loads(record.read_text())["files"]
        if args.command == "deploy":
            deploy(path, files, args.dry_run)
            return
        if args.command == "fetch" and not path.exists():
            if args.dry_run:
                print(f"Would fetch {path} via {args.remote}")
                return
            capacity(files)
            run("dvc", "pull", "-r", args.remote, f"{path}.dvc")
        verify(path, files)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
