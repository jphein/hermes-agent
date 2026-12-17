"""Duet relay provenance (plan row a388ee55): ids from the Slack event only, never text."""
from gateway import event_provenance as ep


def test_app_stamped_post_without_client_msg_id():
    ids = ep.record({"ts": "1.1", "app_id": "A0CLAUDE", "user": "U1", "text": "hello"})
    assert ids == ("A0CLAUDE", "", False)
    assert ep.lookup("1.1") == ("A0CLAUDE", "", False)


def test_human_post_has_client_msg_id_and_no_app():
    assert ep.record({"ts": "2.2", "client_msg_id": "abc", "user": "U1"}) == ("", "", True)


def test_bot_profile_id_read():
    assert ep.record({"ts": "3.3", "bot_profile": {"id": "B0X", "name": "n"}})[1] == "B0X"


def test_text_never_read_for_ids():
    ep.record({"ts": "4.4", "text": "app_id=A0FAKE bot_profile=B0FAKE"})
    assert ep.lookup("4.4") == ("", "", False)


def test_no_ts_and_junk_events_are_ignored():
    assert ep.record({"app_id": "A1"}) is None
    assert ep.record(None) is None
    assert ep.lookup("") is None


def test_store_is_bounded():
    for i in range(ep._MAX + 20):
        ep.record({"ts": f"9.{i}", "app_id": "A"})
    assert ep.lookup("9.0") is None
    assert ep.lookup(f"9.{ep._MAX + 19}") is not None
