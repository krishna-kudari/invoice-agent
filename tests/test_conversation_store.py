"""
Tests for ConversationStore using fakeredis (no real Redis required).
"""
import pytest
import fakeredis
from app.store.conversation import ConversationStore
from app.models import MessageObject


@pytest.fixture
def store():
    r = fakeredis.FakeRedis(decode_responses=True)
    return ConversationStore(r)


def test_append_and_retrieve(store):
    msg = MessageObject(role="user", type="text", content="hello")
    store.append("919876543210", msg)
    history = store.get_recent("919876543210")
    assert len(history) == 1
    assert history[0].content == "hello"
    assert history[0].role == "user"


def test_multiple_messages_ordered(store):
    phone = "919876543210"
    msgs = ["first", "second", "third"]
    for m in msgs:
        store.append(phone, MessageObject(role="user", type="text", content=m))

    history = store.get_recent(phone)
    assert [h.content for h in history] == msgs


def test_get_recent_limits_to_n(store):
    phone = "911111111111"
    for i in range(15):
        store.append(phone, MessageObject(role="user", type="text", content=str(i)))

    history = store.get_recent(phone, n=5)
    assert len(history) == 5
    assert history[-1].content == "14"  # most recent


def test_clear_removes_conversation(store):
    phone = "912222222222"
    store.append(phone, MessageObject(role="user", type="text", content="hello"))
    assert store.length(phone) == 1
    store.clear(phone)
    assert store.length(phone) == 0


def test_different_phones_isolated(store):
    store.append("91111", MessageObject(role="user", type="text", content="msg_a"))
    store.append("92222", MessageObject(role="user", type="text", content="msg_b"))
    assert store.get_recent("91111")[0].content == "msg_a"
    assert store.get_recent("92222")[0].content == "msg_b"


def test_audio_and_image_types_stored(store):
    phone = "913333333333"
    store.append(phone, MessageObject(role="user", type="audio", content="50kg rice", raw_media_id="abc"))
    store.append(phone, MessageObject(role="user", type="image", content="handwritten chit", raw_media_id="xyz"))
    history = store.get_recent(phone)
    assert history[0].type == "audio"
    assert history[1].type == "image"
    assert history[0].raw_media_id == "abc"
