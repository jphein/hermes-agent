"""Who posted a Slack event: ids only, never text (Duet relay, plan row a388ee55).

A message Claude Duet posts through JP's Slack connector is stamped by Slack with the posting app's ``app_id`` and
carries no ``client_msg_id``. The Slack adapter records those ids by message ts as the event arrives (before any
bot filter), so the hermes ``sender_id`` plugin can pass them to the bridge as headers under its Bearer key. The ids
come from the Slack event, never from message text. Bounded, in memory, per process.
"""
from __future__ import annotations

import threading
from collections import OrderedDict

_MAX = 512
_lock = threading.Lock()
_seen: "OrderedDict[str, tuple[str, str, bool]]" = OrderedDict()


def _id(value) -> str:
    return value.strip() if isinstance(value, str) else ""


def record(event: dict) -> tuple[str, str, bool] | None:
    """Remember (app_id, bot_profile id, has client_msg_id) for this event's ts; None when there is no ts."""
    if not isinstance(event, dict):
        return None
    ts = _id(event.get("ts"))
    if not ts:
        return None
    profile = event.get("bot_profile")
    ids = (_id(event.get("app_id")),
           _id(profile.get("id")) if isinstance(profile, dict) else "",
           bool(_id(event.get("client_msg_id"))))
    with _lock:
        _seen[ts] = ids
        _seen.move_to_end(ts)
        while len(_seen) > _MAX:
            _seen.popitem(last=False)
    return ids


def lookup(ts: str) -> tuple[str, str, bool] | None:
    """The ids recorded for a message ts, or None."""
    with _lock:
        return _seen.get(_id(ts))
