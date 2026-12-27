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
            record.update(group="experiment", on_m1=key in items)
            items[key] = record
    return {"items": sorted(items.values(), key=lambda row: row.get("captured_at") or "", reverse=True),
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
