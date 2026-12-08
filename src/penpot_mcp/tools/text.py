"""Text-specific modification tools."""

from __future__ import annotations

from penpot_mcp.services.changes import (
    apply_changes,
    build_text_content,
    change_mod_obj,
    font_variant_id,
    resolve_font,
    set_op,
)


async def set_text_content(
    file_id: str,
    page_id: str,
    shape_id: str,
    text: str,
    font_family: str | None = None,
    font_size: int | None = None,
    font_weight: str | None = None,
    fill_color: str | None = None,
    text_align: str | None = None,
) -> dict:
    """Replace the text content of a text shape.

    Args:
        file_id: The file UUID.
        page_id: The page UUID.
        shape_id: The text shape UUID.
        text: New text content.
        font_family: Optional font family override.
        font_size: Optional font size override.
        font_weight: Optional font weight override ("400", "700", etc.).
        fill_color: Optional text color override (hex).
        text_align: Optional text alignment override ("left", "center", "right", "justify").
    """
    font_id, font_family = await resolve_font(file_id, font_family or "sourcesanspro")
    content = build_text_content(
        text=text,
        font_id=font_id,
        font_family=font_family,
        font_size=str(font_size or 16),
        font_weight=font_weight or "400",
        fill_color=fill_color or "#000000",
        text_align=text_align or "left",
    )
    ops = [set_op("content", content)]
    change = change_mod_obj(page_id, shape_id, ops)
    await apply_changes(file_id, [change])
    return {"shape_id": shape_id, "text": text}


async def set_font(
    file_id: str,
    page_id: str,
    shape_id: str,
    font_family: str,
) -> dict:
    """Change the font family of a text shape.

    Args:
        file_id: The file UUID.
        page_id: The page UUID.
        shape_id: The text shape UUID.
        font_family: Font family name (e.g., "sourcesanspro", "roboto").
    """
    font_id, family = await resolve_font(file_id, font_family)
    attrs = {"font-id": font_id, "font-family": family}
    error = await _set_text_attrs(file_id, page_id, shape_id, attrs)
    return error or {"shape_id": shape_id, "font_family": font_family}


async def set_font_size(
    file_id: str,
    page_id: str,
    shape_id: str,
    font_size: int,
) -> dict:
    """Change the font size of a text shape.

    Args:
        file_id: The file UUID.
        page_id: The page UUID.
        shape_id: The text shape UUID.
        font_size: Font size in pixels.
    """
    attrs = {"font-size": str(font_size)}
    error = await _set_text_attrs(file_id, page_id, shape_id, attrs)
    return error or {"shape_id": shape_id, "font_size": font_size}


async def set_text_align(
    file_id: str,
    page_id: str,
    shape_id: str,
    align: str,
) -> dict:
    """Set text alignment of a text shape.

    Args:
        file_id: The file UUID.
        page_id: The page UUID.
        shape_id: The text shape UUID.
        align: Text alignment — "left", "center", "right", or "justify".
    """
    error = await _set_text_attrs(file_id, page_id, shape_id, {"text-align": align})
    return error or {"shape_id": shape_id, "text_align": align}


async def set_text_style(
    file_id: str,
    page_id: str,
    shape_id: str,
    font_weight: str | None = None,
    font_style: str | None = None,
    text_decoration: str | None = None,
) -> dict:
    """Set text styling (bold, italic, underline) of a text shape.

    Args:
        file_id: The file UUID.
        page_id: The page UUID.
        shape_id: The text shape UUID.
        font_weight: Font weight — "400" (normal), "700" (bold), etc. (optional).
        font_style: Font style — "normal" or "italic" (optional).
        text_decoration: Text decoration — "none", "underline", "line-through" (optional).
    """
    attrs: dict = {}
    if font_weight:
        attrs["font-weight"] = font_weight
    if font_style:
        attrs["font-style"] = font_style
    if text_decoration:
        attrs["text-decoration"] = text_decoration

    error = await _set_text_attrs(file_id, page_id, shape_id, attrs)
    return error or {
        "shape_id": shape_id,
        "font_weight": font_weight,
        "font_style": font_style,
        "text_decoration": text_decoration,
    }


async def _set_text_attrs(
    file_id: str, page_id: str, shape_id: str, attrs: dict
) -> dict | None:
    """Set attrs on every paragraph and text run of a text shape."""
    from penpot_mcp.tools.shapes import get_shape_details
    shape = await get_shape_details(file_id, page_id, shape_id)
    if "error" in shape:
        return shape
    content = shape.get("content")
    if not content:
        return {"error": f"Shape {shape_id} has no text content"}

    for paragraph_set in content.get("children") or []:
        for paragraph in paragraph_set["children"]:
            for node in (paragraph, *paragraph["children"]):
                node.update(attrs)
                if "font-id" in node:
                    node["font-variant-id"] = font_variant_id(
                        node["font-id"],
                        node.get("font-weight", "400"),
                        node.get("font-style", "normal"),
                    )
    # Penpot draws a text from its cached position-data until that is cleared.
    ops = [set_op("content", content), set_op("position-data", None)]
    change = change_mod_obj(page_id, shape_id, ops)
    await apply_changes(file_id, [change])
    return None
