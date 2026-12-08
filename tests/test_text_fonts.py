"""Font ids and in-place edits of text shapes (Penpot is mocked)."""

from __future__ import annotations

import copy
from unittest.mock import AsyncMock

import pytest

from penpot_mcp.services import changes
from penpot_mcp.tools import create, shapes, text

FILE_ID = "11111111-1111-4111-8111-111111111111"
PAGE_ID = "22222222-2222-4222-8222-222222222222"
SHAPE_ID = "33333333-3333-4333-8333-333333333333"
CUSTOM_FONT_ID = "55555555-5555-4555-8555-555555555555"
TEAM_FONT_VARIANTS = [{"font-id": CUSTOM_FONT_ID, "font-family": "Acme Grotesk"}]


def _run(text: str, weight: str, style: str, variant_id: str) -> dict:
    return {
        "text": text,
        "font-id": "gfont-roboto-mono",
        "font-family": "Roboto Mono",
        "font-variant-id": variant_id,
        "font-weight": weight,
        "font-style": style,
        "font-size": "13",
    }


def _nodes(content: dict) -> list[dict]:
    paragraphs = content["children"][0]["children"]
    return [node for p in paragraphs for node in (p, *p["children"])]


def _runs(content: dict) -> list[dict]:
    return [node for node in _nodes(content) if "text" in node]


@pytest.fixture
def stored() -> dict:
    paragraphs = [
        [_run("one ", "400", "normal", "regular"), _run("two", "700", "italic", "700italic")],
        [_run("three", "400", "normal", "regular")],
    ]
    paragraph_set = {
        "type": "paragraph-set",
        "children": [
            {"type": "paragraph", "text-align": "left", "children": runs}
            for runs in paragraphs
        ],
    }
    return {"type": "root", "children": [paragraph_set]}


@pytest.fixture
def applied(monkeypatch: pytest.MonkeyPatch, stored: dict) -> AsyncMock:
    apply_changes = AsyncMock()
    monkeypatch.setattr(create, "apply_changes", apply_changes)
    monkeypatch.setattr(text, "apply_changes", apply_changes)
    monkeypatch.setattr(
        changes.api, "command", AsyncMock(return_value=TEAM_FONT_VARIANTS)
    )
    monkeypatch.setattr(
        shapes, "get_shape_details", AsyncMock(return_value={"content": stored})
    )
    return apply_changes


def _written_content(applied: AsyncMock) -> dict:
    (change,) = applied.call_args.args[1]
    return change["operations"][0]["val"]


@pytest.mark.parametrize(
    ("font_id", "weight", "style", "variant_id"),
    [
        ("sourcesanspro", "400", "normal", "regular"),
        ("sourcesanspro", "700", "normal", "bold"),
        ("sourcesanspro", "700", "italic", "bolditalic"),
        ("sourcesanspro", "900", "normal", "black"),
        ("sourcesanspro", "300", "italic", "300italic"),
        ("gfont-roboto-mono", "400", "italic", "italic"),
        ("gfont-roboto-mono", "700", "italic", "700italic"),
        (f"custom-{CUSTOM_FONT_ID}", "400", "normal", "normal-400"),
    ],
)
def test_font_variant_id(
    font_id: str, weight: str, style: str, variant_id: str
) -> None:
    assert changes.font_variant_id(font_id, weight, style) == variant_id


@pytest.mark.parametrize(
    ("family", "weight", "font_id", "variant_id"),
    [
        ("sourcesanspro", "700", "sourcesanspro", "bold"),
        ("Roboto Mono", "400", "gfont-roboto-mono", "regular"),
        ("acme grotesk", "400", f"custom-{CUSTOM_FONT_ID}", "normal-400"),
    ],
)
async def test_create_text_writes_the_font_ids(
    applied: AsyncMock, family: str, weight: str, font_id: str, variant_id: str
) -> None:
    await create.create_text(
        FILE_ID, PAGE_ID, text="hi", font_family=family, font_weight=weight
    )

    (change,) = applied.call_args.args[1]
    (run,) = _runs(change["obj"]["content"])
    assert (run["font-id"], run["font-variant-id"]) == (font_id, variant_id)


def test_build_text_content_puts_paragraph_attributes_on_the_paragraph() -> None:
    content = changes.build_text_content(
        "hi", text_align="center", line_height=1.5, letter_spacing=2
    )

    paragraph = content["children"][0]["children"][0]
    assert paragraph["text-align"] == "center"
    assert paragraph["line-height"] == 1.5
    assert paragraph["letter-spacing"] == "2"


async def test_set_text_align_changes_only_the_alignment(
    applied: AsyncMock, stored: dict
) -> None:
    expected = copy.deepcopy(stored)
    for node in _nodes(expected):
        node["text-align"] = "center"

    await text.set_text_align(FILE_ID, PAGE_ID, SHAPE_ID, "center")

    assert _written_content(applied) == expected


async def test_set_text_style_renames_the_variant_of_every_run(
    applied: AsyncMock,
) -> None:
    await text.set_text_style(FILE_ID, PAGE_ID, SHAPE_ID, font_weight="700")

    runs = _runs(_written_content(applied))
    assert [run["text"] for run in runs] == ["one ", "two", "three"]
    assert [run["font-variant-id"] for run in runs] == ["700", "700italic", "700"]


async def test_set_font_keeps_the_weight_and_style_of_every_run(
    applied: AsyncMock,
) -> None:
    await text.set_font(FILE_ID, PAGE_ID, SHAPE_ID, "sourcesanspro")

    runs = _runs(_written_content(applied))
    assert {run["font-id"] for run in runs} == {"sourcesanspro"}
    assert [run["font-variant-id"] for run in runs] == ["regular", "bolditalic", "regular"]
