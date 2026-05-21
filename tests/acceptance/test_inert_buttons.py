"""Regression tests for inert visible controls in reorganized SSR pages."""

from __future__ import annotations

from html.parser import HTMLParser

import pytest


ROUTES_TO_SCAN = [
    "/control/aircraft",
    "/control/meeting",
    "/control/queues",
    "/control/manpower",
    "/control/archive",
    "/floor/today",
    "/floor/check-in",
    "/floor/assignments",
    "/floor/ot",
    "/floor/attendance",
    "/system/people",
    "/system/shops",
    "/system/reference",
    "/system/periods",
    "/system/settings",
    "/system/notifications",
    "/system/audit",
]


class _ButtonParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.buttons: list[dict] = []
        self._current: dict | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "button":
            return
        attr = {name: value or "" for name, value in attrs}
        self._current = {"attrs": attr, "text": ""}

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


def _has_delegated_handler(html: str, attrs: dict[str, str]) -> bool:
    for name in attrs:
        if not name.startswith("data-"):
            continue
        selector = f"[{name}]"
        if selector in html or f"button{selector}" in html:
            return True
    return False


def _is_wired_or_disabled(html: str, button: dict) -> bool:
    attrs: dict[str, str] = button["attrs"]
    if "disabled" in attrs or attrs.get("aria-disabled") == "true":
        return True
    if attrs.get("type", "").lower() == "submit":
        return True
    if any(name in attrs for name in ("hx-get", "hx-post", "hx-patch", "hx-delete")):
        return True
    onclick = attrs.get("onclick", "").strip()
    if onclick and onclick != "return false;":
        return True
    if _has_delegated_handler(html, attrs):
        return True
    return False


@pytest.mark.asyncio
async def test_visible_buttons_are_wired_or_explicitly_disabled(async_client):
    failures: list[str] = []

    for route in ROUTES_TO_SCAN:
        resp = await async_client.get(route)
        assert resp.status_code == 200, route
        for button in _buttons(resp.text):
            if not _is_wired_or_disabled(resp.text, button):
                failures.append(f"{route}: {button['text'] or button['attrs']}")

    assert failures == []
