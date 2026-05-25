"""Track B regression tests for Meeting Console wired controls."""

from __future__ import annotations

from html.parser import HTMLParser

import pytest

from tests.acceptance.product_contract_helpers import body_markup, seed_product_acceptance_aircraft


class _ButtonParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.buttons: list[dict] = []
        self._current: dict | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "button":
            return
        self._current = {"attrs": {name: value or "" for name, value in attrs}, "text": ""}

    def handle_data(self, data: str) -> None:
        if self._current is not None:
            self._current["text"] += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "button" and self._current is not None:
            self._current["text"] = " ".join(self._current["text"].split())
            self.buttons.append(self._current)
            self._current = None


def _buttons(html: str) -> list[dict]:
    parser = _ButtonParser()
    parser.feed(html)
    return parser.buttons


def _wired(button: dict) -> bool:
    attrs = button["attrs"]
    if attrs.get("type", "").lower() == "submit":
        return True
    if attrs.get("onclick", "").strip() and attrs.get("onclick", "").strip() != "return false;":
        return True
    if any(name.startswith("hx-") for name in attrs):
        return True
    if "disabled" in attrs or attrs.get("aria-disabled") == "true":
        return bool(attrs.get("title") or attrs.get("aria-label"))
    return False


@pytest.mark.asyncio
async def test_meeting_console_has_no_inert_or_placeholder_controls(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    markup = body_markup(resp.text)

    failures = [button["text"] or str(button["attrs"]) for button in _buttons(markup) if not _wired(button)]
    assert failures == []
    forbidden = ("prompt(", "return false;", "placeholder button", "read-only placeholder")
    assert not [fragment for fragment in forbidden if fragment in markup]
