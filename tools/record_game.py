"""Guide a physical PGN replay from the terminal with the same session and preview as Collect."""

import argparse
from contextlib import contextmanager
import http.client
import json
from pathlib import Path
import threading
import time


def request(path, body=None):
    host = "127.0.0.1:8096"
    client = http.client.HTTPConnection(host, timeout=10)
    try:
        payload = None if body is None else json.dumps(body, ensure_ascii=False).encode()
        client.request("GET" if body is None else "POST", "/" + path, payload,
                       {"Content-Type": "application/json", "Origin": "http://" + host})
        response = client.getresponse()
        data = json.loads(response.read())
        if response.status >= 400:
            raise ValueError(data.get("error", "Workspace request failed."))
        return data
    finally:
        client.close()


@contextmanager
def workspace():
    """Use the service if present. Otherwise own a temporary loopback workspace on the Pi."""
    try:
        request("sessions")
    except ConnectionRefusedError:
        import cv2
        import picamera2  # noqa: F401 - fail early before starting a camera retry loop
        from chessvision.camera import PiCamera
        from tools.lab.studio import Studio
        from tools.lab.web import server_for
        from tools.live_preview import Pipeline

        cv2.setNumThreads(2)
        studio = Studio(Pipeline(), PiCamera)
        with server_for(studio) as server:
            camera = threading.Thread(target=studio.camera_loop, daemon=True)
            web = threading.Thread(target=server.serve_forever, daemon=True)
            web.start()
            camera.start()
            try:
                deadline = time.monotonic() + 15
                while not studio.status()["fresh"]:
                    if time.monotonic() > deadline:
                        raise ValueError("Camera unavailable. Check the Pi and any other preview service.")
                    time.sleep(.2)
                yield
            finally:
                studio.shutdown.set()
                studio.stop_capture.set()
                server.shutdown()
                camera.join(timeout=5)
                web.join(timeout=5)
    else:
        yield


def guide(job):
    key = job["id"]
    path = "sessions/" + key
    print(f"Preview and intended board at http://localhost:8096/#collect/{key}")
    print("Use the SSH tunnel for remote viewing. Check every photo before accepting.")
    try:
        while job["state"] == "running":
            if job["phase"] in ("lock", "sampling"):
                time.sleep(.25)
                current = request("status")["job"]
                if not current or current["token"] != job["token"]:
                    raise ValueError("The session stopped. Check Collect → Sessions before resuming.")
                job = current
                continue
            detail = request(path)
            if not detail.get("job") or detail["job"]["token"] != job["token"]:
                return
            job = detail["job"]
            if job["state"] != "running" or job["phase"] in ("lock", "sampling"):
                continue
            if job["phase"] == "end":
                print(f"Saved {detail['frames']} photos. Skipped plies: {detail['skipped']}.")
                prompt = "[f] Finish, [u] undo, [q] pause"
                choices = {"f": "finish", "u": "undo"}
            else:
                step = detail["steps"][job["ply"]]
                print(f"\n*** {step['san']} ***  {step['instruction']}  ({job['ply']}/{detail['plies']})")
                if job.get("problem"):
                    print(job["problem"])
                if job.get("suspect"):
                    print("Check these squares on ranks 3–6:", " ".join(job["suspect"]))
                if job["phase"] == "review":
                    if job.get("moving"):
                        print("Motion detected. Check for blur and obstructions.")
                    prompt = "[y] Photos clear and position correct, [r] retake, [q] pause"
                    choices = {"y": "accept", "r": "retake"}
                else:
                    still = request("status").get("still")
                    print("Board still. Inspect the move." if still else "Motion detected. Check visibility.")
                    prompt = "[Enter] Capture, [q] pause"
                    choices = {"": "capture"}
                    if job["ply"]:
                        prompt += ", [u] undo, [s] skip this photo"
                        choices.update(u="undo", s="skip")
            choices["q"] = "pause"
            action = choices.get(input(prompt + " > ").strip().lower())
            if not action:
                continue
            if action in ("skip", "undo", "finish") and input(f"Confirm {action} [y/N] > ").lower() != "y":
                continue
            try:
                job = request(path + "/" + action, dict(token=job["token"], version=job["version"],
                                                       confirmed=True, candidate=job.get("candidate")))
            except ValueError as e:
                print(e)
                current = request("status")["job"]
                if not current or current["token"] != job["token"]:
                    return
                job = current
        if job["state"] == "failed":
            raise ValueError(job["message"])
        print(job["message"])
        result = request(path)
        print(f"data/sessions/{key} · {result['frames']} photos · {result['bytes'] / 1024**2:.2f} MiB")
    except (KeyboardInterrupt, EOFError):
        current = request("status")["job"]
        if current and current["token"] == job["token"] and current["state"] == "running":
            request(path + "/pause", dict(token=current["token"], version=current["version"]))
        print(f"Stopped. Check Collect → Sessions for {key}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--pgn", type=Path, help="One standard-start game")
    group.add_argument("--resume", help="Paused session ID")
    parser.add_argument("--session", help="Display name")
    parser.add_argument("--lighting", help="Pilot assignment or a label for a custom game")
    parser.add_argument("--position", help="Camera position label")
    parser.add_argument("--set", dest="chess_set", help="Chess set label")
    parser.add_argument("--samples", type=int, choices=(1, 2, 3), default=1, help="Photos per position")
    args = parser.parse_args()
    if args.pgn and not all((args.session, args.lighting, args.position, args.chess_set)):
        parser.error("A new recording needs --session, --lighting, --position and --set.")
    try:
        with workspace():
            if args.resume:
                if "/" in args.resume or not args.resume.startswith("game-"):
                    raise ValueError("Use the session ID shown by Collect.")
                job = request("sessions/" + args.resume + "/resume", {})
            else:
                source = args.pgn.read_text(encoding="utf-8-sig")
                print(f"{args.session} · {args.lighting} · {args.position} · {args.chess_set}")
                if input("All 32 pieces in the starting position and hands clear? [y/N] > ").lower() != "y":
                    return
                job = request("sessions", dict(pgn=source, name=args.session, confirmed=True, samples=args.samples,
                                               lighting=args.lighting, position=args.position, set=args.chess_set))
            guide(job)
    except (OSError, ImportError, ValueError, http.client.HTTPException) as exc:
        parser.exit(1, str(exc) + "\n")


if __name__ == "__main__":
    main()
