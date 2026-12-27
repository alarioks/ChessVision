"""Pi-side library. The only persistent M1 cache is a small catalog index."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
import threading
import time

from tools.lab import bridge, catalog, library, publisher

INDEX = library.STATE / "catalog-index.json"
TTL = 15
_lock = threading.Lock()
_last_query = None


def invalidate():
    global _last_query
    with _lock:
        _last_query = None


def snapshot(force=False):
    """Keep the last known list across restarts and M1 outages, without caching results."""
    global _last_query
    with _lock:
        data = {"items": [], "reports": [], "unavailable": [], "updated_at": None}
        cached = cached_index()
        if isinstance(cached, dict) and all(field in cached for field in data):
            data = cached
        online = publisher.available()
        if not online:
            _last_query = None
        elif force or _last_query is None or not data["updated_at"] or time.monotonic() - _last_query > TTL:
            try:
                fresh = bridge.query("list")
                data = dict(fresh, updated_at=data["updated_at"])
                if data != cached or not data["updated_at"]:
                    data["updated_at"] = datetime.now(timezone.utc).isoformat()
                    try:
                        library.save(INDEX, data)
                    except OSError:
                        logging.warning("Could not save the local M1 index")
                _last_query = time.monotonic()
            except (OSError, KeyError, TypeError, ValueError):
                online = False
                _last_query = None
        return data, online


def cached_index():
    try:
        return library.read(INDEX)
    except (OSError, TypeError, ValueError):
        return None


def listing(force=False, quick=False):
    local = library.experiments()
    remote = cached_index() if quick and not force else None
    if not isinstance(remote, dict) or not {"items", "reports", "updated_at", "unavailable"} <= remote.keys():
        remote, online = snapshot(force)
        checking = False
    else:
        online = publisher.available()
        checking = online and (_last_query is None or time.monotonic() - _last_query > TTL)
    items = {record["id"]: record for record in remote["items"]}
    for record in local["items"]:
        key = record["id"]
        if record["local"] or key not in items:
            # Until removal, the local review can include unpublished edits.
            archived = items.get(key)
            if archived:
                record["trashed"] = archived.get("trashed", False)
                if archived.get("renamed"):
                    record["name"] = archived["name"]
            record.update(group="experiment", on_m1=archived is not None)
            items[key] = record
    ordered = sorted(items.values(), key=lambda row: row.get("captured_at") or "", reverse=True)
    return {"items": [item for item in ordered if not item.get("trashed")],
            "trash": [item for item in ordered if item.get("trashed")],
            "unavailable": local["unavailable"] + remote["unavailable"], "reports": remote["reports"],
            "m1": {"online": online, "updated_at": remote["updated_at"], "checking": checking}}


def detail(key):
    key = catalog.checked(key)
    can_repeat = bool(library.RUN_ID.fullmatch(key) and (library.folder(key) / "capture.json").is_file())
    if publisher.available():
        try:
            return dict(bridge.query("detail", key), online=True, can_repeat=can_repeat)
        except bridge.Offline:
            pass
    cache = cached_index() or {}
    for item in cache.get("items", []) + cache.get("reports", []):
        if item["id"] == key:
            return dict(item, online=False, reports=[], can_repeat=can_repeat)
    raise bridge.Offline(bridge.OFFLINE)

def manage(key, action, body):
    """Use M1 for archived entries, and keep Pi-only names ready for publication."""
    key = catalog.checked(key)
    if key in catalog.REPORTS:
        raise ValueError("Study reports cannot be managed.")
    if action == "rename":
        changes = {"name": library.checked_name(body.get("name"))}
    elif action in ("trash", "restore") and body.get("confirm") == key:
        changes = {"trashed": action == "trash"}
    else:
        raise ValueError("Confirm the selected experiment.")
    lab = bool(library.RUN_ID.fullmatch(key))
    local = lab and (library.raw(key).is_dir() or (library.folder(key) / "capture.json").is_file())
    # Check M1 directly, even if a previous publish failed before issuing a receipt.
    with bridge.connect(dict(op="manage", id=key, action=action, **changes)) as link:
        result = bridge.receive(link)
    if not result["found"] and not local:
        raise FileNotFoundError
    if local:
        if not result["found"] and action == "rename" and library.display(key).get("trashed"):
            raise ValueError("Restore this experiment before renaming it.")
        library.change_display(key, result["display"] if result["found"] else changes)
    if result["found"]:
        with _lock:
            cached = cached_index()
            if cached:
                for item in cached["items"]:
                    if item["id"] == key:
                        item.update(library.with_display(item, result["display"]))
                        library.save(INDEX, cached)
                        break
    invalidate()
