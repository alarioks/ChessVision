"""Replay an M1 recording on the Pi without creating a local copy."""

from __future__ import annotations

from pathlib import Path
import tempfile

import cv2
import numpy as np

from chessvision import config
from chessvision.board import compute_homography, detect_markers
from chessvision.change import compare_squares
from chessvision.squares import all_squares, warp
from tools.lab import analysis, bridge, catalog, protocols, recordings
from tools.plot_motion import lock_properties


class Cancelled(Exception):
    pass


def options(info, body):
    selected = recordings.selection(info, body)
    kind = info["replay"]
    if kind in ("markers", "drift"):
        return dict(selected, tools=[kind])
    tools = ["squares"] if kind in ("guided", "pair", "still") else body.get("tools")
    settings = protocols.analysis_options(dict(body, tools=tools, reference=selected["reference"] or 0),
                                          info["frames"])
    return {**settings, **selected}


def image(stream, index, stop):
    def check():
        if stop.is_set():
            raise Cancelled

    check()
    bridge.send(stream, {"frame": index})
    header, data = bridge.receive(stream, binary=True, check=check)
    if header["index"] != index:
        raise ValueError("Unexpected frame order. Retry the analysis.")
    decoded = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if decoded is None:
        raise ValueError(f"Cannot decode frame {index + 1}.")
    return decoded


def frames(stream, meta, reference, stop):
    for i in range(meta["first"], meta["last"] + 1):
        if stop.is_set():
            raise Cancelled
        frame = reference if i == meta["reference"] else image(stream, i, stop)
        if frame.shape != reference.shape:
            raise ValueError(f"The image dimensions changed at frame {i + 1}.")
        yield frame


def drift(meta, initial, images, progress):
    """Measure image motion against a wall with no ArUco markers (Step 4)."""
    ref = cv2.cvtColor(initial, cv2.COLOR_BGR2GRAY)
    points = cv2.goodFeaturesToTrack(ref, 400, .01, 12)
    if points is None or len(points) < 4:
        raise ValueError("Too few wall features. Choose another reference frame.")
    center = np.array([ref.shape[1] / 2, ref.shape[0] / 2])
    args = {"winSize": (41, 41), "maxLevel": 2}
    rows = []
    for offset, frame in enumerate(images):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        current, ok, _ = cv2.calcOpticalFlowPyrLK(ref, gray, points, None, **args)
        back, returned, _ = cv2.calcOpticalFlowPyrLK(gray, ref, current, None, **args)
        error = np.linalg.norm(back - points, axis=2)
        mask = (ok & returned).astype(bool) & (error < .3)
        count = int(mask.sum())
        row = {"frame": meta["first"] + offset, "seconds": meta["times"][offset],
               "tracked": count, "shift": None}
        if count >= 4:
            affine, inliers = cv2.estimateAffinePartial2D(points[mask], current[mask],
                                                         ransacReprojThreshold=.6)
            if affine is not None and int(inliers.sum()) >= 4:
                delta = affine[:, :2] @ center + affine[:, 2] - center
                row.update(dx=float(delta[0]), dy=float(delta[1]), shift=float(np.linalg.norm(delta)),
                           rotation_deg=float(np.degrees(np.arctan2(affine[1, 0], affine[0, 0]))),
                           scale=float(np.linalg.norm(affine[:, 0])), inliers=int(inliers.sum()))
        rows.append(row)
        progress(f"Tracking wall features · {offset + 1} of {len(meta['times'])}",
                 offset + 1, len(meta["times"]))
    valid = [r["shift"] for r in rows if r["shift"] is not None]
    return rows, {"frames": len(rows), "measured": len(valid), "max_drift": max(valid, default=None),
                  "endpoint": rows[-1]["shift"]}


def legacy_transform(found):
    corners = config.marker_corners_mm(square_mm=38, gap_mm=5, marker_mm=30)
    return compute_homography(found, corners_mm=corners, square_mm=38)[0]


def stills(meta, settings, initial, images, progress):
    """The stationary 38 mm board clips have frame order but no timestamps."""
    locked = legacy_transform(detect_markers(initial))
    reference = all_squares(warp(initial, locked))
    empty = sorted(map(config.square_index, meta["empty"]))
    rows = []
    count = meta["last"] - meta["first"] + 1
    for offset, frame in enumerate(images):
        i = meta["first"] + offset
        found = detect_markers(frame)
        row = {"frame": i, "markers": len(found), "reference": i == meta["reference"],
               "aligned": len(found) == 4}
        if row["aligned"] and not row["reference"]:
            transform = locked if settings["alignment"] == "fixed" else legacy_transform(found)
            row.update(compare_squares(reference, all_squares(warp(frame, transform)), empty, settings["region"]))
        rows.append(row)
        progress(f"Comparing stills · {offset + 1} of {count}", offset + 1, count)
    valid = [r for r in rows if r.get("lighting_ok")]
    return rows, {"frames": len(rows), "skipped": sum(not row["aligned"] for row in rows),
                  "usable": len(valid), "flagged": sum(bool(r["candidates"]) for r in valid),
                  "flags": sum(len(r["candidates"]) for r in valid)}


def markers(meta, initial, images, progress):
    ref = detect_markers(initial)
    count = meta["last"] - meta["first"] + 1
    rows = []
    for offset, frame in enumerate(images):
        found = detect_markers(frame)
        shared = sorted(ref.keys() & found.keys())
        shift = None
        if shared:
            deltas = np.vstack([found[k] - ref[k] for k in shared])
            shift = float(np.linalg.norm(deltas, axis=1).mean())
        row = {"frame": offset + meta["first"], "markers": len(found),
               "shared": len(shared), "displacement": shift}
        if "times" in meta:
            row["seconds"] = meta["times"][offset]
        rows.append(row)
        progress(f"Checking markers · {offset + 1} of {count}", offset + 1, count)
    valid = [row["displacement"] for row in rows if row["displacement"] is not None]
    return rows, {"frames": len(rows), "complete": sum(row["markers"] == 4 for row in rows),
                  "measured": len(valid), "max_shift": max(valid, default=None)}


def moves(meta, settings, initial, images, progress):
    legacy = meta["replay"] == "pair"
    alignment = settings["alignment"]
    if legacy:
        # The original e2-e4 board (revision 533d0f5), without changing the live settings.
        locked = legacy_transform(detect_markers(initial))
    else:
        locked = lock_properties(meta["board"], alignment)

    def squares(frame):
        found = detect_markers(frame)
        if legacy and alignment == "updated" and len(found) == 4:
            transform = legacy_transform(found)
        else:
            transform = analysis.geometry(found, locked, alignment)
        return (all_squares(warp(frame, transform)) if transform is not None else None), len(found)

    previous, _ = squares(initial)
    rows = []
    count = meta["last"] - meta["first"] + 1
    for offset, frame in enumerate(images):
        ply = meta["first"] + offset
        step = meta["steps"][ply - 1]
        current, visible = squares(frame)
        common = set(recordings.empty_squares(step["before"])) & set(recordings.empty_squares(step["after"]))
        empty = sorted(map(config.square_index, common))
        expected = {config.square_name(i) for i in step["changed"]}
        aligned = previous is not None and current is not None
        row = {"frame": ply, "uci": step["uci"], "markers": visible,
               "aligned": aligned, "rebuild": ply in meta["rebuild"],
               "affected": " ".join(sorted(expected)), "controls": " ".join(sorted(common))}
        if aligned:
            row.update(compare_squares(previous, current, empty, settings["region"]))
            flags = set(row["candidates"])
            row.update(covered=expected <= flags, exact=flags == expected, extras=len(flags - expected))
        previous = current
        rows.append(row)
        progress(f"Comparing move {ply} · {step['uci']}", offset + 1, count)
    ordinary = [row for row in rows if not row["rebuild"]]
    usable = [row for row in ordinary if row.get("lighting_ok")]
    return rows, {"frames": len(rows), "ordinary": len(ordinary), "usable": len(usable),
                  "covered": sum(row["covered"] for row in usable), "exact": sum(row["exact"] for row in usable),
                  "excluded": [row["frame"] for row in rows if row["rebuild"]]}


def describe(result):
    stats, settings = result["summary"], result["options"]
    lines = [f"# {result['name']}", "", f"M1 source `{result['path']}`.",
             f"Inventory SHA-256 `{result['fingerprint']}`.", "",
             f"Analyzed {result['analyzed_at']} at revision `{result['revision']}`.", ""]
    if "max_drift" in stats:
        lines += [f"Frames {settings['first']}–{settings['last']}, reference {settings['reference']} "
                  "(zero based).", "",
                  "Tracked up to 400 wall features from the reference with pyramidal Lucas–Kanade "
                  "(41 × 41, two extra levels). Kept forward/backward errors below 0.3 px and "
                  "fit translation, rotation and scale with RANSAC at 0.6 px.",
                  "", f"Measured {stats['measured']} of {stats['frames']} frames. "
                  "Image displacement alone cannot establish the physical cause."]
        if stats["max_drift"] is not None:
            lines.append(f"Maximum displacement at the image centre was {stats['max_drift']:.2f} px.")
        if stats["endpoint"] is not None:
            lines.append(f"The last selected frame was {stats['endpoint']:.2f} px from the reference.")
    elif "flags" in stats:
        lines += [f"Frame indices {settings['first']}–{settings['last']}, reference {settings['reference']} "
                  f"(zero based). 38 mm board · {settings['alignment']} alignment · {settings['region']} squares.",
                  "", f"Empty controls from Step 5.7 — {', '.join(result['empty'])}.",
                  "", f"Skipped {stats['skipped']} frames with missing markers. Excluded the reference "
                  f"from comparisons. Of {stats['usable']} usable comparisons, {stats['flagged']} contained "
                  f"candidate changes, with {stats['flags']} square flags in total.",
                  "", "These clips have no timestamps. The plot uses original frame indices."]
    elif "max_shift" in stats:
        lines += [f"Frame indices {settings['first']}–{settings['last']}, reference {settings['reference']} "
                  "(zero based).", "", f"All four markers were visible in {stats['complete']} of "
                  f"{stats['frames']} frames. {stats['measured']} frames shared markers with the reference."]
        if stats["max_shift"] is not None:
            lines += [f"The largest mean displacement of shared marker corners was {stats['max_shift']:.2f} "
                      "camera pixels. This measure includes camera motion and marker detection noise."]
    else:
        square_mm = 38 if result["replay"] == "pair" else 35
        lines += [f"Moves {settings['first']}–{settings['last']} · {square_mm} mm board · "
                  f"{settings['alignment']} alignment · {settings['region']} squares.", "",
                  "Each comparison uses the previous accepted image and squares empty in both recorded positions.",
                  "", f"Of {stats['ordinary']} ordinary comparisons, {stats['usable']} had alignment and a "
                  f"usable lighting fit. Candidates covered every expected change in {stats['covered']} usable "
                  f"comparisons. Exactly {stats['exact']} had no missing or extra candidates.", "",
                  "Candidate flags are diagnostic. No chess move was accepted automatically."]
        if stats["excluded"]:
            lines += ["", "Move 15 spans a physical board rebuild. It appears in the score table "
                      "and plot and is excluded from the totals."]
    return "\n".join(lines + ["", "![Recorded signals](plot.svg)", ""])


def measure(meta, settings, initial, images, progress):
    kind = meta["replay"]
    if kind == "drift":
        return drift(meta, initial, images, progress)
    if kind == "markers":
        return markers(meta, initial, images, progress)
    if kind == "still":
        return stills(meta, settings, initial, images, progress)
    if kind in ("guided", "pair"):
        return moves(meta, settings, initial, images, progress)
    if kind == "edge":
        if (config.SQUARE_MM, config.MARKER_MM, config.MARKER_GAP_MM) != (35, 30, 4):
            raise ValueError("The recorded edge test requires the 35 mm board geometry.")
        locked = compute_homography(detect_markers(initial))[0]
    else:
        locked = lock_properties(meta["board"], settings["alignment"])
    return analysis.measure(meta, settings, progress, initial, locked, meta["image_size"], images), None


def run(info, settings, progress, stop):
    """Consume the stream once. Only tiny result files exist briefly on the Pi."""
    key = catalog.checked(info["id"])
    progress("Checking the M1 recording and reference", 0, 1)
    request = dict(settings, op="study", id=key, fingerprint=info["fingerprint"])
    with bridge.connect(request, timeout=620) as stream:
        meta = bridge.receive(stream)
        if (meta["id"] != key or meta["fingerprint"] != info["fingerprint"] or
                meta["first"] != settings["first"] or meta["last"] != settings["last"]):
            raise ValueError("The M1 recording changed. Reopen the experiment.")
        settings = dict(settings, reference=meta["reference"])
        initial = image(stream, meta["reference"], stop)
        images = frames(stream, meta, initial, stop)
        rows, summary = measure(meta, settings, initial, images, progress)
    if stop.is_set():
        raise Cancelled
    progress("Saving and verifying reports on M1", len(rows), len(rows), saving=True)
    # The reports are staged in RAM on the Pi. No raw images are staged, even on failure.
    with tempfile.TemporaryDirectory(prefix="cv-results-", dir="/dev/shm") as tmp:
        parent = Path(tmp)
        version = analysis.save_run(parent, meta, settings, rows, meta["review"], summary=summary,
                                    describe=describe if summary is not None else analysis.report)
        bridge.save_reports(info, parent / version)
    return version
