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
_LIMIT = 40  # Slack ids and ts are short; anything longer is not stored (bounds the bytes, not only the entries)
_lock = threading.Lock()
_seen: "OrderedDict[tuple[str, str, str], tuple[str, str, bool]]" = OrderedDict()


def _id(value) -> str:
    v = value.strip() if isinstance(value, str) else ""
    return v if len(v) <= _LIMIT else ""


def record(event: dict, team: str = "") -> tuple[str, str, bool] | None:
    """Remember (app_id, bot_profile id, has client_msg_id) for this event, keyed by (channel, ts); None without both."""
    if not isinstance(event, dict):
        return None
    key = (_id(team), _id(event.get("channel")), _id(event.get("ts")))
    if not all(key[1:]):
        return None
    profile = event.get("bot_profile")
    ids = (_id(event.get("app_id")),
           _id(profile.get("id")) if isinstance(profile, dict) else "",
           bool(_id(event.get("client_msg_id"))))
    with _lock:
        _seen[key] = ids
        _seen.move_to_end(key)
        while len(_seen) > _MAX:
            _seen.popitem(last=False)
    return ids


def lookup(channel: str, ts: str) -> tuple[str, str, bool] | None:
    """The ids recorded for a message in a channel, or None. The sender_id plugin has no workspace id, so when two
    workspaces recorded the same (channel, ts) the answer is ambiguous and None (the bridge then fails closed)."""
    c, t = _id(channel), _id(ts)
    with _lock:
        found = {v for (_team, ch, tt), v in _seen.items() if ch == c and tt == t}
    return found.pop() if len(found) == 1 else None
