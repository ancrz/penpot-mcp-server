"""Tests for the bounding box create_path stores."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from penpot_mcp.tools import create as create_tools


async def _stored_box(monkeypatch: pytest.MonkeyPatch, segments: list[dict]) -> tuple:
    apply_changes = AsyncMock()
    monkeypatch.setattr(create_tools, "apply_changes", apply_changes)
    await create_tools.create_path("file-id", "page-id", segments)
    obj = apply_changes.call_args.args[1][0]["obj"]
    return obj["x"], obj["y"], obj["width"], obj["height"]


async def test_box_contains_curve_bulge(monkeypatch: pytest.MonkeyPatch) -> None:
    arch = [
        {"command": "M", "x": 0, "y": 0},
        {"command": "C", "x": 100, "y": 0, "c1x": 0, "c1y": 100, "c2x": 100, "c2y": 100},
    ]
    assert await _stored_box(monkeypatch, arch) == (0, 0, 100, 75)


async def test_box_contains_both_extrema_of_s_curve(monkeypatch: pytest.MonkeyPatch) -> None:
    s_curve = [
        {"command": "M", "x": 0, "y": 0},
        {"command": "C", "x": 100, "y": 0, "c1x": 50, "c1y": 90, "c2x": 50, "c2y": -90},
    ]
    peak = 15 * 3**0.5
    assert await _stored_box(monkeypatch, s_curve) == pytest.approx((0, -peak, 100, 2 * peak))


async def test_straight_path_box_spans_end_points(monkeypatch: pytest.MonkeyPatch) -> None:
    line = [{"command": "M", "x": 100, "y": 50}, {"command": "L", "x": 300, "y": 50}]
    assert await _stored_box(monkeypatch, line) == (100, 50, 200, 1)
