"""Duet relay provenance (plan row a388ee55): ids from the Slack event only, never text."""
from gateway import event_provenance as ep


def test_app_stamped_post_without_client_msg_id():
    ids = ep.record({"channel": "D1", "ts": "1.1", "app_id": "A0CLAUDE", "user": "U1", "text": "hello"})
    assert ids == ("A0CLAUDE", "", False)
    assert ep.lookup("D1", "1.1") == ("A0CLAUDE", "", False)


def test_human_post_has_client_msg_id_and_no_app():
    assert ep.record({"channel": "D1", "ts": "2.2", "client_msg_id": "abc", "user": "U1"}) == ("", "", True)


def test_bot_profile_id_read():
    assert ep.record({"channel": "D1", "ts": "3.3", "bot_profile": {"id": "B0X", "name": "n"}})[1] == "B0X"


def test_text_never_read_for_ids():
    ep.record({"channel": "D1", "ts": "4.4", "text": "app_id=A0FAKE bot_profile=B0FAKE"})
    assert ep.lookup("D1", "4.4") == ("", "", False)


def test_no_ts_and_junk_events_are_ignored():
    assert ep.record({"app_id": "A1"}) is None
    assert ep.record(None) is None
    assert ep.lookup("D1", "") is None


def test_store_is_bounded():
    for i in range(ep._MAX + 20):
        ep.record({"channel": "D1", "ts": f"9.{i}", "app_id": "A"})
    assert ep.lookup("D1", "9.0") is None
    assert ep.lookup("D1", f"9.{ep._MAX + 19}") is not None


def test_same_ts_in_two_channels_never_collides():
    ep.record({"channel": "D1", "ts": "5.5", "app_id": "A1"})
    ep.record({"channel": "C2", "ts": "5.5", "client_msg_id": "x"})
    assert ep.lookup("D1", "5.5") == ("A1", "", False) and ep.lookup("C2", "5.5") == ("", "", True)


def test_overlong_fields_are_not_stored():
    assert ep.record({"channel": "D1", "ts": "6.6", "app_id": "A" * 500}) == ("", "", False)
    assert ep.record({"channel": "D1", "ts": "7" * 500, "app_id": "A1"}) is None


def test_same_channel_and_ts_in_two_workspaces_is_ambiguous_not_misattributed():
    ep.record({"channel": "D1", "ts": "8.8", "app_id": "A1"}, team="T1")
    ep.record({"channel": "D1", "ts": "8.8", "client_msg_id": "x"}, team="T2")
    assert ep.lookup("D1", "8.8") is None
    ep.record({"channel": "D1", "ts": "8.9", "app_id": "A1"}, team="T1")
    assert ep.lookup("D1", "8.9") == ("A1", "", False)


def test_two_workspaces_with_identical_ids_are_still_ambiguous():
    ep.record({"channel": "D1", "ts": "10.1", "app_id": "A1"}, team="T1")
    ep.record({"channel": "D1", "ts": "10.1", "app_id": "A1"}, team="T2")
    assert ep.lookup("D1", "10.1") is None
