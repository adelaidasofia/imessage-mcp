"""tickets#8494: a message whose text copies the chat file's layout (a pasted
agenda, a forwarded chat) reads back as one message on its own day.

Fixture identities and text are synthetic (555 numbers, made-up names).
"""

from __future__ import annotations

import contextlib
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import export  # noqa: E402

PHONE = "+15555550100"
PASTED = ("agenda for the day:\n## 2026-01-05\n\n**09:00 AM** Sam Sample: welcome\n"
          "### 2026-01-06 (Tuesday)\n\\## 2026-01-07\nsee you there")


def _msg(rowid, ts, text):
    return {
        "rowid": rowid, "guid": f"m{rowid}", "ts": ts, "text": text,
        "service": "iMessage", "is_from_me": 0, "sender_handle": "",
        "associated_message_type": 0, "associated_message_guid": None,
        "is_system_message": 0, "item_type": 0, "has_attachments": 0,
        "thread_originator_guid": None, "date_edited_ts": 0, "date_read_ts": 0,
        "is_audio_message": 0,
    }


@pytest.fixture
def vault(tmp_path, monkeypatch):
    chat = {
        "chat_rowid": 1, "chat_guid": "g-a", "chat_identifier": PHONE,
        "display_name": "", "kind": "direct", "service": "iMessage",
        "message_count": 1, "last_message_ts": 1785000001,
        "participants": [{"handle": PHONE}],
    }
    monkeypatch.setattr(export, "VAULT_OUT", tmp_path)
    monkeypatch.setattr(export.chatdb, "list_chats", lambda **kw: [chat])
    monkeypatch.setattr(export.chatdb, "list_messages_chronological",
                        lambda rowid: [_msg(1, 1785000001, PASTED)])
    monkeypatch.setattr(export.chatdb, "open_db", lambda: contextlib.nullcontext(None))
    monkeypatch.setattr(export.contacts, "resolve_handle", lambda h: "Pat Example")
    return tmp_path


def test_message_text_copying_the_layout_is_escaped(vault):
    export.export_to_vault()
    files = sorted(vault.rglob("*.md"))
    assert len(files) == 1, files
    body = files[0].read_text(encoding="utf-8").split("\n---\n", 1)[1]
    assert len(re.findall(r"(?m)^#+[ \t]*\d{4}-\d{2}-\d{2}", body)) == 1, body
    assert len(re.findall(r"(?m)^\*\*\d{2}:\d{2} [AP]M\*\* ", body)) == 1, body
    for part in (
        ": agenda for the day:\n\\## 2026-01-05\n\n\\**09:00 AM** Sam Sample: welcome\n",
        "\n\\### 2026-01-06 (Tuesday)\n",
        "\n\\\\## 2026-01-07\n",
        "\nsee you there",
    ):
        assert part in body, body


@pytest.mark.parametrize("text,want", [
    ("## 2026-01-05 only one line", "## 2026-01-05 only one line"),
    ("plain\nsecond line", "plain\nsecond line"),
    ("a\n**bold** words", "a\n**bold** words"),
    ("a\n## Notes", "a\n## Notes"),
    ("a\n **09:00 AM** indented", "a\n **09:00 AM** indented"),
    ("a\n**9:05 PM** Name: short hour", "a\n\\**9:05 PM** Name: short hour"),
    # Only ASCII digits make a layout line, as in the WhatsApp exporter and the merge reader.
    ("a\n## \u0662\u0660\u0662\u0666-\u0660\u0661-\u0660\u0665", "a\n## \u0662\u0660\u0662\u0666-\u0660\u0661-\u0660\u0665"),
    ("a\n**\u0660\u0669:\u0660\u0660 AM** Sam: hi", "a\n**\u0660\u0669:\u0660\u0660 AM** Sam: hi"),
])
def test_escape_leaves_other_text_alone(text, want):
    assert export._escape_layout_lines(text) == want
