"""Catalog and temporary replay contracts. Run without SSH, DVC or a real camera."""

import csv
import hashlib
import http.client
import io
import json
from pathlib import Path
import shutil
import threading
from unittest.mock import Mock

import cv2
import pytest

from tests.synthetic import make_synthetic_view
from tools import storage
from tools.lab import archive, bridge, catalog, library, publisher, reanalysis, recordings
from tools.lab.studio import Studio
from tools.lab.web import server_for


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    archive.invalidate()
    yield tmp_path
    archive.invalidate()


def register(folder, status="imported"):
    inventory = storage.inventory(folder)
    record = storage.CATALOG / f"{folder}.json"
    library.save(record, {"path": str(folder), "files": inventory, "status": status})
    Path(f"{folder}.dvc").write_text("outs: []\n")
    return catalog.from_record(record)


@pytest.fixture
def experiment(workspace):
    path = Path("data/experiments/lamp-35mm-20261224-160716")
    (path / "frames").mkdir(parents=True)
    with (path / "frames.csv").open("w") as stream:
        stream.write("frame,file,elapsed_s\n")
        for i in range(4):
            name = f"frames/frame_{i:06d}.png"
            frame = make_synthetic_view(1)[0].copy()
            frame[300:400, 300:400] = i * 60
            assert cv2.imwrite(str(path / name), frame)
            stream.write(f"{i},{name},{i / 4}\n")
    library.save(path / "board.json", {"H": [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
                 "geometry": {"border_px": 50, "square_px": 100}})
    library.save(path / "intrinsics.json", {"image_size": [1024, 800]})
    catalog.STEP5.mkdir(parents=True, exist_ok=True)
    (catalog.STEP5 / "change_lighting.md").write_text("# Shared study\n")
    (catalog.STEP5 / "change_lighting_summary.csv").write_text(
        'condition,observation\nlamp,"first, second"\n' + "clear,ok\n" * 60)
    return register(path)


@pytest.fixture
def connected(workspace, monkeypatch):
    # Use a private Unix socket in place of the SSH-forwarded one.
    with bridge.serving() as address:
        library.save(bridge.LINK, {"socket": "catalog-0000000000000000.sock"})
        monkeypatch.setattr(bridge, "link_path", lambda name: address)
        monkeypatch.setattr(publisher, "available", lambda: True)
        yield


def test_browsing_is_metadata_only_and_works_without_a_checkout(experiment, connected, monkeypatch):
    shutil.rmtree(experiment.path)
    pull = Mock(side_effect=AssertionError("Browsing must not invoke DVC"))
    monkeypatch.setattr(recordings, "restored", pull)
    original = Path.read_bytes
    reads = []

    def record_read(path):
        reads.append(path)
        return original(path)

    monkeypatch.setattr(Path, "read_bytes", record_read)
    listing = archive.listing()
    assert listing["m1"]["online"] and len(listing["items"]) == 1
    assert {r["id"] for r in listing["reports"]} == {
        "report-pi", "report-board", "report-change", "report-data"
    }
    entry = listing["items"][0]
    assert entry["id"] == experiment.key and entry["frames"] == 4
    assert "reports" not in entry and "frame_000000" not in archive.INDEX.read_text()
    files = archive.detail(entry["id"])["reports"]
    assert len(files) == 2 and not reads
    by_name = {f["name"]: f["id"] for f in files}
    _, md = bridge.artifact(entry["id"], by_name["change_lighting.md"])
    assert md == b"# Shared study\n" and reads == [catalog.STEP5 / "change_lighting.md"]
    assert "# Shared study" not in archive.INDEX.read_text()
    filename = by_name["change_lighting_summary.csv"]
    desc, preview = bridge.artifact(entry["id"], filename, preview=True)
    table = json.loads(preview)
    assert desc["table"] and table["more"] and len(table["rows"]) == 51
    assert table["rows"][1] == ["lamp", "first, second"]
    _, full = bridge.artifact(entry["id"], filename)
    assert len(list(csv.reader(io.StringIO(full.decode())))) == 62
    pull.assert_not_called()
    assert not experiment.path.exists()


def test_cache_refresh_offline_and_no_persistent_result_payloads(experiment, connected, monkeypatch):
    initial = archive.listing()
    assert initial["items"][0]["report_count"] == 2
    (catalog.STEP5 / "change_lighting.md").unlink()
    assert archive.listing()["items"] == initial["items"]
    current = archive.listing(force=True)
    assert current["items"][0]["report_count"] == 1
    monkeypatch.setattr(publisher, "available", lambda: False)
    assert not archive.listing()["m1"]["online"]
    cached = archive.detail(experiment.key)
    assert cached["reports"] == [] and cached["online"] is False
    assert archive.listing(quick=True)["items"] == current["items"]
    with pytest.raises(bridge.Offline):
        Studio(None, None).submit("replay", experiment.key, {})
    with pytest.raises(bridge.Offline):
        archive.detail("arc-" + "0" * 24)


def test_local_capture_appears_once_and_wins_until_released(experiment, connected, monkeypatch):
    local = {"id": experiment.key, "name": "Pi edit", "local": True}
    monkeypatch.setattr(library, "experiments", lambda: {"items": [local], "unavailable": []})
    first = archive.listing()["items"]
    assert len(first) == 1 and first[0]["on_m1"] and first[0]["name"] == "Pi edit"
    local.update(local=False)
    released = archive.listing()["items"]
    assert len(released) == 1 and released[0]["archived"]
    assert released[0]["name"] == experiment.info["name"]


def test_skips_broken_catalog_record_and_blocks_symlinks(experiment):
    library.save(storage.CATALOG / "bad.json", {"path": "../etc"})
    data = catalog.entries()
    assert len(data["items"]) == 1 and data["unavailable"] == ["bad"]
    report = catalog.STEP5 / "change_lighting.md"
    report.unlink()
    report.symlink_to((experiment.path / "frames/frame_000000.png").resolve())
    assert report not in [path for path, _ in experiment.artifacts().values()]
    name = "frames/frame_000001.png"
    (experiment.path / name).unlink()
    (experiment.path / name).symlink_to((experiment.path / "frames/frame_000002.png").resolve())
    with pytest.raises(FileNotFoundError):
        recordings.verified(experiment, name)
    with pytest.raises(ValueError):
        recordings.verified(experiment, "../board.json")


@pytest.mark.parametrize("key", ["..", "../report-change", "lab-forged", "arc-0", "a/b", None])
def test_rejects_unknown_catalog_identifiers(key):
    with pytest.raises(ValueError):
        catalog.lookup(key)


@pytest.mark.parametrize("bounds", [{"first": -1}, {"last": 4}, {"first": 2, "last": 1},
                                    {"first": False}, {"reference": 4}, {"reference": "0"}])
def test_invalid_selections_never_fetch_experiments(experiment, bounds):
    with pytest.raises(ValueError):
        reanalysis.options(experiment.info, dict(bounds, tools=["squares"]))


def test_incomplete_and_read_only_items_never_invoke_dvc(experiment, monkeypatch):
    entry = register(experiment.path, "incomplete")
    pull = Mock()
    monkeypatch.setattr(recordings, "restored", pull)
    for item in (entry, catalog.report_entry("report-pi")):
        with pytest.raises(ValueError, match="no supported"):
            with recordings.source(item, {}):
                pytest.fail()
    pull.assert_not_called()


def test_stream_only_selected_frames_reuse_reference_and_keep_old_results(experiment, connected, monkeypatch):
    calls = []
    read = recordings.verified

    def track(entry, name):
        if name.endswith(".png"):
            calls.append(name)
        return read(entry, name)

    monkeypatch.setattr(recordings, "verified", track)
    settings = reanalysis.options(experiment.info, {"tools": ["motion", "squares"], "first": 1, "last": 3,
                                                   "reference": 2, "alignment": "fixed"})
    run = reanalysis.run(experiment.info, settings, Mock(), threading.Event())
    assert calls == ["frames/frame_000002.png", "frames/frame_000001.png", "frames/frame_000003.png"]
    folder = experiment.results / run
    assert {p.name for p in folder.iterdir()} == library.EXPORTS
    result = library.read(folder / "analysis.json")
    assert result["fingerprint"] == experiment.info["fingerprint"]
    assert [r["frame"] for r in result["rows"]] == [1, 2, 3]
    assert [r["seconds"] for r in result["rows"]] == [.25, .5, .75]
    assert result["options"]["reference"] == 2
    assert (catalog.STEP5 / "change_lighting.md").read_text() == "# Shared study\n"
    assert not list(library.STATE.glob("**/*.png"))
    assert not list(experiment.results.glob(".analysis-*"))
    with pytest.raises(ValueError, match="exists"):
        bridge.store(experiment, {"version": run, "fingerprint": result["fingerprint"]}, io.BytesIO())


def test_cancelled_or_corrupt_replay_never_saves_partial_results(experiment, connected):
    stop = threading.Event()
    settings = reanalysis.options(experiment.info, {"tools": ["motion"], "alignment": "fixed"})

    def cancel_after_first(message, done, total, **kw):
        if done == 1:
            stop.set()

    with pytest.raises(reanalysis.Cancelled):
        reanalysis.run(experiment.info, settings, cancel_after_first, stop)
    assert not experiment.results.exists()
    frame = experiment.path / "frames/frame_000001.png"
    data = frame.read_bytes()
    frame.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
    with pytest.raises(ValueError, match="SHA-256"):
        reanalysis.run(experiment.info, settings, Mock(), threading.Event())
    assert not experiment.results.exists()
    assert not list(library.STATE.glob("**/*.png"))


def test_fingerprint_mismatch_or_unauthorized_file_cannot_start_transfer(experiment, connected):
    bad = dict(experiment.info, fingerprint="wrong")
    with pytest.raises(ValueError, match="inventory changed"):
        reanalysis.run(bad, reanalysis.options(bad, {"tools": ["motion"]}), Mock(), threading.Event())
    frame = experiment.path / "frames/frame_000000.png"
    with pytest.raises(ValueError, match="unavailable"):
        bridge.artifact(experiment.key, catalog.short_id(str(frame)))
    with pytest.raises(ValueError, match="destination"):
        bridge.store(experiment, {"version": "../target"}, io.BytesIO())
    assert not experiment.results.exists()


def test_reject_partial_or_tampered_packets():
    stream = io.BytesIO()
    bridge.send(stream, {"index": 2}, b"data")
    packet = stream.getvalue()
    for data in (packet[:-1], packet[:-1] + b"x"):
        with pytest.raises(ValueError, match="corrupt"):
            bridge.receive(io.BytesIO(data), binary=True)
    with pytest.raises(ValueError):
        bridge.receive(io.BytesIO(b'{"size":9999999999}\n'), binary=True)


def test_large_result_roundtrip_does_not_store_a_second_copy(experiment, connected):
    payload = b"Large report\n" * 50000
    path = catalog.STEP5 / "change_lighting.md"
    path.write_bytes(payload)
    desc, result = bridge.artifact(experiment.key, catalog.short_id(str(path)))
    assert result == payload and desc["sha256"] == hashlib.sha256(payload).hexdigest()
    assert not list(library.STATE.rglob("*.md"))


def test_partial_save_never_becomes_a_visible_version(experiment):
    version = library.new_version()
    request = {"version": version, "fingerprint": experiment.info["fingerprint"]}
    part = io.BytesIO()
    bridge.send(part, {"name": "analysis.json"}, b"{}")
    part.seek(0)
    with pytest.raises(bridge.Offline):
        bridge.store(experiment, request, part)
    assert list(experiment.results.iterdir()) == []
    assert not any(f["version"] for f in experiment.detail()["reports"])


def test_guided_moves_follow_active_records_and_exclude_rebuild(workspace):
    path = Path("data/experiments/moves-35mm-20261224-163633")
    path.mkdir(parents=True)
    names = [f"frame-{i}.png" for i in range(51)]
    for name in names + ["withdrawn.png"]:
        (path / name).write_bytes(b"test")
    library.save(path / "board.json", {"geometry": {}})
    library.save(path / "intrinsics.json", {"image_size": [1024, 800]})
    library.save(path / "guided.json", {"start": names[0], "finished": True,
                 "records": [{"file": name, "uci": "e2e4"} for name in names[1:]],
                 "withdrawn": ["withdrawn.png"], "steps": [{"uci": "e2e4"}] * 50})
    entry = register(path)
    settings = reanalysis.options(entry.info, {"first": 14, "last": 16})
    meta, files = recordings.prepare(entry, settings)
    assert files == names and meta["rebuild"] == [15]
    assert list(recordings.indices(meta)) == [13, 14, 15, 16]
    assert meta["board"]["geometry"] == {"border_px": 50, "square_px": 100}
    common = set(recordings.empty_squares(recordings.START)) & set(recordings.empty_squares(recordings.AFTER_E4))
    assert len(common) == 31 and "e2" not in common and "e4" not in common


def test_archive_http_never_serves_raw_frames_and_rejects_foreign_posts(experiment, connected):
    with server_for(Studio(None, None), 0) as server:
        host = f"127.0.0.1:{server.server_port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def get(path, *, post=False):
            client = http.client.HTTPConnection(host, timeout=5)
            try:
                client.request("POST" if post else "GET", path, "{}" if post else None,
                               {"Origin": "http://other.site", "Content-Type": "application/json"})
                response = client.getresponse()
                assert response.getheader("Cache-Control") == "no-store"
                return response.status, response.read()
            finally:
                client.close()

        try:
            # Old tabs used the local detail URL for every row. Support it
            # only for metadata and keep all raw and mutation routes isolated.
            assert get("/experiments/")[0] == 200
            for key in (experiment.key, "report-change"):
                status, body = get("/experiments/" + key)
                assert status == 200
                item = json.loads(body)
                assert item["id"] == key and item["archived"] and item["local"] is False
                assert item["reports"]
                assert get("/experiments/" + key + "/frame/0")[0] == 400
            root = "/archive/" + experiment.key
            assert get(root + "/frame/0")[0] == 404
            assert get(root + "/files/../board.json")[0] == 404
            assert get(root + "/analyze")[0] == 404
            assert get(root + "/analyze", post=True)[0] == 403
            status, raw = get(root)
            assert status == 200
            report = next(file for file in json.loads(raw)["reports"] if file["name"].endswith(".md"))
            assert get(root + "/files/" + report["id"]) == (200, b"# Shared study\n")
        finally:
            server.shutdown()
            thread.join()


def test_rename_trash_restore_keep_archive_identity_and_files(experiment, connected):
    key = experiment.key
    original = storage.inventory(experiment.path)
    pointer = Path(f"{experiment.path}.dvc").read_bytes()
    studio = Studio(None, None)
    with pytest.raises(ValueError, match="1–80"):
        studio.manage(key, "rename", {"name": "  "})
    assert studio.manage(key, "rename", {"name": " Lamp controls "}) == {"saved": True}
    assert archive.detail(key)["name"] == "Lamp controls"
    with pytest.raises(ValueError, match="Confirm"):
        studio.manage(key, "trash", {"confirm": "report-change"})
    studio.manage(key, "trash", {"confirm": key})
    listing = archive.listing()
    assert not listing["items"]
    assert [(row["id"], row["name"]) for row in listing["trash"]] == [(key, "Lamp controls")]
    assert archive.detail(key)["trashed"]
    report_id = next(iter(experiment.artifacts()))
    with pytest.raises(ValueError, match="Restore"):
        bridge.artifact(key, report_id)
    studio.manage(key, "restore", {"confirm": key})
    assert not archive.listing()["trash"]
    assert archive.listing()["items"][0]["name"] == "Lamp controls"
    assert bridge.artifact(key, report_id)[1]
    assert storage.inventory(experiment.path) == original
    assert Path(f"{experiment.path}.dvc").read_bytes() == pointer
    assert archive.detail(key)["fingerprint"] == experiment.info["fingerprint"]


def test_manage_local_unpublished_experiment(experiment, connected):
    key = "lab-20261227-120000-abcdef01"
    capture = {"id": key, "name": "Original", "captured_at": "2026-12-27",
               "frames": 1, "times": [0], "steps": [], "notes": "", "empty": []}
    library.save(library.folder(key) / "capture.json", capture)
    library.raw(key).mkdir(parents=True)
    studio = Studio(None, None)
    studio.manage(key, "rename", {"name": "Renamed"})
    assert library.describe(key)["name"] == "Renamed"
    assert library.capture(key)["name"] == "Original"
    studio.manage(key, "trash", {"confirm": key})
    assert archive.listing()["trash"][0]["id"] == key
    with pytest.raises(ValueError, match="Restore"):
        studio.submit("publish", key, {})
    studio.manage(key, "restore", {"confirm": key})
    assert library.describe(key)["name"] == "Renamed"
    assert library.raw(key).exists()
