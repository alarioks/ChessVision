"""Replay the stored PNGs independently of the live camera and the browser."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import shutil

import cv2
import numpy as np

from chessvision.board import compute_homography, detect_markers
from chessvision.change import EdgeBand, StillnessDetector, compare_squares
from chessvision.config import BORDER_PX, SQUARE_PX, square_index, square_name
from chessvision.squares import all_squares, warp
from tools.lab import library, protocols
from tools.plot_motion import load_lock


class Agreement:
    """Step 5.13 fixed-position pilot, with the earlier cutoff frozen for fresh trials."""

    cutoff = 5.20

    def __init__(self, frame, H, empty):
        scale = 32 / SQUARE_PX
        shift = -scale * BORDER_PX + (scale - 1) / 2
        self.transform = np.array([[scale, 0, shift], [0, scale, shift], [0, 0, 1]]) @ H
        self.empty = np.array(empty)
        self.parity = (self.empty // 8 + self.empty % 8) % 2
        self.ref = self.tiles(frame).astype(np.float32)
        self.base = self.levels(self.ref)

    def tiles(self, frame):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        image = cv2.warpPerspective(gray, self.transform, (256, 256))
        # The original replay stored a8 first. Use a1 first to match the app controls.
        return image.reshape(8, 32, 8, 32).transpose(0, 2, 1, 3)[::-1].reshape(64, 32, 32)

    def levels(self, tiles):
        values = np.median(tiles[self.empty, 8:24, 8:24], axis=(1, 2))
        return [float(np.median(values[self.parity == i])) for i in (0, 1)]

    def score(self, frame):
        current = self.tiles(frame)
        now = self.levels(current)
        diff = self.base[1] - self.base[0]
        gain = (now[1] - now[0]) / diff if diff else 0
        if gain <= .05:
            return None
        corrected = (current - (now[0] - gain * self.base[0])) / gain
        return float(np.abs(corrected - self.ref).mean(axis=(1, 2)).max())


def image_at(key, i):
    frame = cv2.imread(str(library.frame_file(key, i)), cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError(f"Cannot decode frame {i + 1}.")
    return frame


def geometry(markers, locked, alignment):
    if alignment == "fixed":
        return locked
    if len(markers) == 4:
        try:
            return compute_homography(markers)[0]
        except ValueError:
            pass
    return None


def replay(meta, options, progress):
    key = meta["id"]
    source = library.raw(key)
    alignment = options["alignment"]
    locked = load_lock(source, alignment)
    image_size = library.read(source / "intrinsics.json")["image_size"]
    initial = image_at(key, options["reference"])
    frames = (image_at(key, i) for i in range(meta["frames"]))
    return measure(meta, options, progress, initial, locked, image_size, frames)


def measure(meta, options, progress, initial, locked, image_size, frames):
    """Use identical detectors for a local capture and an M1 frame stream."""
    tools, alignment = options["tools"], options["alignment"]
    if list(initial.shape[:2][::-1]) != image_size:
        raise ValueError("Unexpected reference image dimensions.")
    H = geometry(detect_markers(initial), locked, alignment)
    if H is None and ("squares" in tools or "edge" in tools):
        raise ValueError("Reference markers are unclear. Pick a clear frame or use fixed alignment.")
    empty = [square_index(s) for s in meta["empty"]]
    reference = all_squares(warp(initial, H)) if "squares" in tools else None
    edge = EdgeBand(H, initial) if "edge" in tools else None
    pilot = Agreement(initial, locked, empty) if "pilot" in tools else None
    motion = StillnessDetector() if "motion" in tools else None
    fixed_motion = StillnessDetector() if pilot else None
    rows = []
    count = len(meta["times"])
    for offset, image in enumerate(frames):
        i = meta.get("first", 0) + offset
        stamp = meta["times"][offset]
        if list(image.shape[:2][::-1]) != image_size:
            raise ValueError(f"Unexpected dimensions at frame {i + 1}.")
        markers = detect_markers(image)
        H = geometry(markers, locked, alignment)
        board = warp(image, H) if H is not None else None
        row = {"frame": i, "seconds": stamp, "markers": len(markers), "aligned": H is not None}
        if motion:
            sample = motion.update(board, stamp)
            row.update(motion=sample.motion, still=sample.still if sample.motion is not None else None)
        if board is not None and reference is not None:
            row.update(compare_squares(reference, all_squares(board), empty, options["region"]))
        if edge:
            # No automatic learning from a potentially obstructed board.
            sample = edge.update(image, stamp, still=bool(row.get("still")), square_changed=None)
            row.update(edge_score=sample.score, edge_warning=bool(sample.arm_present))
            if motion and row["still"] is not None:
                row["edge_clear"] = sample.clear
        if pilot:
            peak = pilot.score(image)
            fixed = fixed_motion.update(board if alignment == "fixed" else warp(image, locked), stamp)
            row.update(peak=peak, pilot_clear=None if fixed.motion is None or peak is None
                       else bool(fixed.still and peak <= pilot.cutoff))
        rows.append(row)
        progress(f"Analyzing frame {offset + 1} of {count}", offset + 1, count)
    if len(rows) != count:
        raise ValueError("The recording ended early. No analysis was saved.")
    return rows


def total(rows, field):
    measured = [r[field] for r in rows if r.get(field) is not None]
    return [sum(map(bool, measured)), len(measured)]


def summarize(rows, review, move=""):
    """Compare with operator-reviewed windows. Missing measurements have no vote."""
    windows = []
    recovery_pending = False
    for label in review["intervals"]:
        part = [r for r in rows if label["start"] <= r["seconds"] <= label["end"]]
        if not part:
            continue
        for row in part:
            row["label"] = label["label"]
            row["affected"] = label["squares"]
        window = dict(label, frames=len(part))
        windows.append(window)
        if label["label"] == "uncertain":
            continue
        expected = set(label["squares"].split())
        if label["label"] == "move" and not expected and move:
            expected = {move[:2], move[2:]}
            window["squares"] = " ".join(sorted(expected))
            for row in part:
                row["affected"] = window["squares"]
        scored = [r for r in part if r.get("lighting_ok") is True]
        if expected:
            hits = sum(len(expected.intersection(r["candidates"])) for r in scored)
            window["coverage"] = [hits, len(scored) * len(expected)]
            window["complete"] = [sum(expected.issubset(r["candidates"]) for r in scored), len(scored)]
        if label["label"] == "unchanged":
            window["false_candidates"] = [sum(bool(r["candidates"]) for r in scored), len(scored)]
        window["usable"] = len(scored)
        window["still"] = total(part, "still")
        for check in ("edge_clear", "pilot_clear"):
            window[check] = total(part, check)
            if recovery_pending and label["label"] != "obstructed":
                first = next((r for r in part if r.get(check)), None)
                if window[check][1]:
                    window[check + "_delay"] = round(first["seconds"] - part[0]["seconds"], 3) if first else None
        recovery_pending = label["label"] == "obstructed"
    visibility = {}
    for check in ("edge_clear", "pilot_clear"):
        obstructed = total([r for r in rows if r.get("label") == "obstructed"], check)
        clear, readable = total([r for r in rows if r.get("label") in ("unchanged", "move", "shadow")], check)
        if obstructed[1] or readable:
            visibility[check] = {"false_clear": obstructed, "missed_readable": [readable - clear, readable]}
    return {"windows": windows, "visibility": visibility, "frames": len(rows), "still": total(rows, "still"),
            "lighting": total(rows, "lighting_ok"), "edge": total(rows, "edge_warning"),
            "pilot": total(rows, "pilot_clear"), "missing_markers": sum(r["markers"] < 4 for r in rows),
            "skipped": sum(not r["aligned"] for r in rows),
            "changed_frames": sum(bool(r.get("candidates")) for r in rows if r.get("lighting_ok")),
            "reviewed": sum(bool(r.get("label")) for r in rows)}


def write_csv(path, rows):
    fields = ["frame", "seconds", "markers", "aligned", "motion", "still", "fit_error",
              "lighting_ok", "candidates", "edge_score", "edge_warning", "edge_clear",
              "peak", "pilot_clear", "label", "affected"]
    if "seconds" not in rows[0] or "displacement" in rows[0] or "shift" in rows[0]:
        fields = list(dict.fromkeys(k for row in rows for k in row if k != "scores"))
    names = [square_name(i) for i in range(64)] if any("scores" in r for r in rows) else []
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields + names, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            data = row.copy()
            if "scores" in data:
                data.update(zip(names, data.pop("scores")))
                data["candidates"] = " ".join(data["candidates"])
            writer.writerow(data)


def plot(rows):
    """Portable, script-free timelines. Gaps separate unavailable readings."""
    signals = [
        ("Image centre displacement (px)", [r.get("shift") for r in rows]),
        ("Shared marker displacement (px)", [r.get("displacement") for r in rows]),
        ("Visible markers", [r["markers"] if "displacement" in r else None for r in rows]),
        ("Motion", [r.get("motion") for r in rows]),
        ("Flagged squares", [len(r["candidates"]) if "candidates" in r else None for r in rows]),
        ("Lighting error", [r.get("fit_error") for r in rows]),
        ("Edge activity", [r.get("edge_score") for r in rows]),
        ("Peak difference", [r.get("peak") for r in rows]),
    ]
    signals = [(name, values) for name, values in signals if any(v is not None for v in values)]
    height = 90 + len(signals) * 156
    axis = "seconds" if "seconds" in rows[0] else "frame"
    first = rows[0][axis]
    duration = rows[-1][axis] - first
    unit = "s" if axis == "seconds" else "move" if "uci" in rows[0] else "index"
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 {height}" '
           f'width="960" height="{height}" font-family="sans-serif" fill="#132329">',
           '<title>Recorded signals</title>',
           '<rect width="100%" height="100%" fill="white"/>',
           '<text x="28" y="34" font-size="20" font-weight="bold">Recorded signals</text>']
    if not signals:
        svg.append('<text x="28" y="66">No measurements available</text>')
    for i, (name, values) in enumerate(signals):
        bottom = 178 + i * 156
        peak = max(max(v for v in values if v is not None), .01)
        svg.append(f'<text x="28" y="{bottom - 108}" font-size="16">{name}</text>')
        for level in (0, .5, 1):
            y = bottom - level * 90
            svg.append(f'<path d="M100 {y}h828" stroke="#cdd5dc"/>')
            svg.append(f'<text x="90" y="{y + 5}" text-anchor="end">{peak * level:.2f}</text>')
        segments = []
        connected = False
        for row, value in zip(rows, values):
            if value is None:
                connected = False
                continue
            x, y = 100 + 828 * (row[axis] - first) / (duration or 1), bottom - 90 * value / peak
            segments.append(f'{"L" if connected else "M"}{x:.2f},{y:.2f}h0')
            connected = True
        svg.append(f'<path d="{"".join(segments)}" fill="none" stroke="#006f63" '
                   'stroke-linecap="round" stroke-width="2"/>')
        ticks = 6 if axis == "seconds" and duration else min(6, int(duration))
        for tick in range(ticks + 1):
            step = duration * tick / (ticks or 1)
            value = f"{first + step:.2f} s" if axis == "seconds" else f"{unit} {first + round(step)}"
            x = 100 + 828 * (step if axis == "seconds" else round(step)) / (duration or 1)
            svg.append(f'<text x="{x}" y="{bottom + 20}" text-anchor="middle" '
                       f'font-size="13">{value}</text>')
    return "\n".join(svg + ["</svg>", ""])


def report(result):
    summary, config = result["summary"], result["options"]
    title = protocols.TESTS[result["test"]][0] if result["test"] in protocols.TESTS else result["name"]
    lines = [f"# {title} experiment", "",
             f"Recording `{result['id']}` captured {result['captured_at']}.",
             f"Capture revision `{result['capture_revision']}`. Stopped early — {result['stopped_early']}.",
             f"Planned move — {result['move'] or 'none'}.", "", f"Analyzed {result['analyzed_at']}",
             f"using revision {result['revision']}.", "",
             f"Tools — {', '.join(protocols.TOOLS[t][0] for t in config['tools'])}.",
             f"Alignment — {config['alignment']}. Region — {config['region']}.",
             f"Reference frame — {config['reference']} (zero based).",
             f"Empty controls — {', '.join(result['empty'])}.", "",
             f"Of {summary['frames']} frames, {summary['missing_markers']} had missing markers, "
             f"{summary['skipped']} lacked alignment and {summary['reviewed']} had manual labels.", ""]
    if "fingerprint" in result:
        lines.extend([f"M1 recording `{result['path']}` · original frame indices "
                      f"{config['first']}–{config['last']} (zero based).",
                      f"Inventory SHA-256 `{result['fingerprint']}`.", ""])
    for key, title in (("still", "Still"), ("lighting", "Lighting passed"),
                       ("edge", "Edge warning"), ("pilot", "Pilot passed")):
        hits, count = summary[key]
        if count:
            lines.append(f"- {title} on {hits}/{count} measured frames.")
    if summary["lighting"][1]:
        lines.append(f"- {summary['changed_frames']} frames contained candidates with a usable lighting fit.")
    lines += ["", "![Signals over time](plot.svg)", "", "## Manual review", "",
              "Coverage counts labeled squares flagged across usable frame pairs. Each rate excludes "
              "unavailable measurements. Recovery starts at the first reviewed readable frame after "
              "an obstructed interval. A clear check on an obstructed frame is a false clear.", ""]
    for check, counts in summary["visibility"].items():
        name = "Edge check" if check == "edge_clear" else "Readability pilot"
        for field, title in (("false_clear", "false clears"), ("missed_readable", "missed readable frames")):
            hits, count = counts[field]
            if count:
                lines.append(f"- {name} recorded {hits}/{count} {title}.")
    lines.append("")
    for w in summary["windows"]:
        lines.append(f"- {w['start']}–{w['end']} s · {protocols.LABELS[w['label']]} · {w['frames']} frames")
        for key, title in (("coverage", "Affected square coverage"), ("complete", "All affected squares flagged"),
                           ("false_candidates", "Frames with false candidates"), ("still", "Still"),
                           ("edge_clear", "Edge check clear"), ("pilot_clear", "Pilot clear")):
            if w.get(key) and w[key][1]:
                lines.append(f"  - {title} on {w[key][0]}/{w[key][1]}.")
            if key + "_delay" in w:
                delay = w[key + "_delay"]
                lines.append(f"  - {title} recovery " + (f"after {delay:g} s." if delay is not None else "not observed."))
    if not summary["windows"]:
        lines.append("No intervals were labeled. Detector outputs alone cannot establish visibility.")
    lines += ["", "Stillness only indicates low motion. Changes can be pieces, shadows or obstructions. "
              "The experimental pilot uses locked geometry and a fixed 5.20 cutoff from prior footage. "
              "It can reject a real move. No move was accepted automatically.", ""]
    return "\n".join(lines)


def analyze(meta, options, progress):
    key = meta["id"]
    review = library.annotations(key)
    rows = replay(meta, options, progress)
    return save_run(library.folder(key), meta, options, rows, review)


def save_run(parent, meta, options, rows, review, *, summary=None, describe=report):
    result = {"id": meta["id"], "name": meta["name"], "test": meta["test"], "move": meta["move"],
              "captured_at": meta["captured_at"], "capture_revision": meta["revision"],
              "stopped_early": meta["stopped_early"], "exports": sorted(library.EXPORTS),
              "options": options, "revision": protocols.revision(),
              "analyzed_at": datetime.now(timezone.utc).isoformat(),
              "empty": meta.get("empty", []), "rows": rows,
              "summary": summary if summary is not None else summarize(rows, review, meta["move"])}
    if summary is None:
        result["pilot_cutoff"] = Agreement.cutoff
    if "fingerprint" in meta:
        result.update({field: meta[field] for field in ("path", "fingerprint", "replay")})
    version = library.new_version()
    destination = parent / version
    temporary = destination.with_name("." + version)
    temporary.mkdir()
    try:
        library.save(temporary / "review.json", review)
        library.save(temporary / "analysis.json", result)
        write_csv(temporary / "scores.csv", rows)
        (temporary / "plot.svg").write_text(plot(rows))
        (temporary / "report.md").write_text(describe(result))
        temporary.rename(destination)
    except Exception:
        shutil.rmtree(temporary, ignore_errors=True)
        raise
    return version
