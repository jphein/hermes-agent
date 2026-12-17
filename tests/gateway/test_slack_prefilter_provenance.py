"""The adapter records an event's poster ids before any filter can drop it (plan row a388ee55)."""
import asyncio
from types import SimpleNamespace

from gateway import event_provenance as ep
from plugins.platforms.slack.adapter import SlackAdapter


def test_prefilter_records_ids_even_when_the_bot_filter_drops_the_event():
    a = object.__new__(SlackAdapter)
    a._dedup = SimpleNamespace(is_duplicate=lambda _k: False)
    a._is_ignored_channel = lambda _c: False
    a._event_team_id = lambda *_a, **_k: "T1"
    a._workspace_event_id = lambda t, ts: f"{t}:{ts}"

    async def drop(_e):
        return True
    a._drop_bot_sender = drop
    ev = {"type": "message", "ts": "77.7", "user": "U04GRDBE2UC", "channel": "D0C8BVCDCP8", "app_id": "A0CLAUDE"}
    assert asyncio.run(a._prefilter_inbound(ev, None)) is None
    assert ep.lookup("D0C8BVCDCP8", "77.7") == ("A0CLAUDE", "", False)
