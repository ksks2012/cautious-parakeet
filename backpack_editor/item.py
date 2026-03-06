#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Item model for the backpack editor.

An item is defined by:
  - A name (e.g. "L-Shape", "T-Shape").
  - A colour used when rendering.
  - A set of *cell offsets* relative to an anchor point (0, 0).
    Each offset is a (row, col) tuple.
  - A rotation state (0, 90, 180, 270 degrees clockwise).

Rotation is done purely by transforming offsets — no pixel math needed.
"""

from __future__ import annotations

from typing import Sequence

from backpack_editor.component import Component, component_from_dict


# Type alias: a cell offset is (row_offset, col_offset)
Offset = tuple[int, int]


class Item:
    """
    A placeable item described by relative cell offsets.

    Parameters
    ----------
    name : str
        Human-readable name.
    offsets : sequence of (row, col) tuples
        The cells the item occupies, relative to the anchor (0, 0).
        Must contain (0, 0).
    color : tuple[int, int, int]
        RGB colour for rendering.
    """

    def __init__(
        self,
        name: str,
        offsets: Sequence[Offset],
        color: tuple[int, int, int] = (100, 180, 255),
        components: Sequence[Component] | None = None,
    ) -> None:
        self.name = name
        self.color = color

        # Normalise: store as a frozenset for fast membership tests,
        # and also keep a sorted list for deterministic iteration.
        self._base_offsets: list[Offset] = sorted(set(offsets))
        if (0, 0) not in self._base_offsets:
            raise ValueError("offsets must contain the anchor (0, 0)")

        # Component list – gameplay behaviour attached to this item
        self.components: list[Component] = list(components or [])

        # Current rotation index: 0 → 0°, 1 → 90° CW, 2 → 180°, 3 → 270° CW
        self._rotation: int = 0
        # Cache rotated offsets per rotation index
        self._rotated_cache: dict[int, list[Offset]] = {0: list(self._base_offsets)}

    # -----------------------------------------------------------------
    #  Public properties
    # -----------------------------------------------------------------

    @property
    def rotation(self) -> int:
        """Current rotation in degrees (0, 90, 180, 270)."""
        return self._rotation * 90

    @property
    def offsets(self) -> list[Offset]:
        """Cell offsets after applying the current rotation."""
        return self._get_rotated(self._rotation)

    @property
    def width(self) -> int:
        """Bounding-box width (columns) of the current rotation."""
        cols = [c for _, c in self.offsets]
        return max(cols) - min(cols) + 1

    @property
    def height(self) -> int:
        """Bounding-box height (rows) of the current rotation."""
        rows = [r for r, _ in self.offsets]
        return max(rows) - min(rows) + 1

    # -----------------------------------------------------------------
    #  Rotation helpers
    # -----------------------------------------------------------------

    def rotate_cw(self) -> None:
        """Rotate the item 90° clockwise."""
        self._rotation = (self._rotation + 1) % 4

    def rotate_ccw(self) -> None:
        """Rotate the item 90° counter-clockwise."""
        self._rotation = (self._rotation - 1) % 4

    def _get_rotated(self, rotation: int) -> list[Offset]:
        """Return offsets for the given rotation index (0–3), with caching."""
        if rotation in self._rotated_cache:
            return self._rotated_cache[rotation]

        # Build from base offsets by applying *rotation* quarter-turns CW.
        # 90° CW transform: (r, c) → (c, -r)
        rotated = list(self._base_offsets)
        for _ in range(rotation):
            rotated = [(c, -r) for r, c in rotated]

        # Re-anchor so the minimum row and col are both 0,
        # then shift so that (0, 0) is the top-left of the bounding box.
        rotated = self._normalise(rotated)
        self._rotated_cache[rotation] = rotated
        return rotated

    @staticmethod
    def _normalise(offsets: list[Offset]) -> list[Offset]:
        """
        Shift offsets so the bounding box starts at (0, 0),
        then sort for deterministic order.
        """
        min_r = min(r for r, _ in offsets)
        min_c = min(c for _, c in offsets)
        return sorted((r - min_r, c - min_c) for r, c in offsets)

    # -----------------------------------------------------------------
    #  Serialisation
    # -----------------------------------------------------------------

    def to_dict(self) -> dict:
        """
        Serialise the item to a JSON-friendly dict.

        The dict stores the *base* (unrotated) offsets and the current
        rotation index so the exact state can be restored.
        """
        return {
            "name": self.name,
            "color": list(self.color),
            "base_offsets": [list(o) for o in self._base_offsets],
            "rotation": self._rotation,
            "components": [c.to_dict() for c in self.components],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Item":
        """
        Reconstruct an Item from a dict produced by ``to_dict()``.
        """
        # Deserialise components (backward-compatible: missing key → [])
        comp_dicts = data.get("components", [])
        components = [component_from_dict(cd) for cd in comp_dicts]

        item = cls(
            name=data["name"],
            offsets=[tuple(o) for o in data["base_offsets"]],
            color=tuple(data["color"]),
            components=components,
        )
        # Apply stored rotation
        rot = data.get("rotation", 0)
        for _ in range(rot):
            item.rotate_cw()
        return item

    # -----------------------------------------------------------------
    #  Utility
    # -----------------------------------------------------------------

    def cell_count(self) -> int:
        """Number of cells the item occupies."""
        return len(self._base_offsets)

    def __repr__(self) -> str:
        return (
            f"Item(name={self.name!r}, rotation={self.rotation}°, "
            f"offsets={self.offsets})"
        )


# =====================================================================
#  Pre-defined shapes
# =====================================================================

from backpack_editor.component import (
    DamageComponent,
    HealComponent,
    TriggerComponent,
    BuffComponent,
)


def create_l_shape() -> Item:
    """
    L-shape (4 cells)::

        X .
        X .
        X X
    """
    return Item(
        name="L-Shape",
        offsets=[(0, 0), (1, 0), (2, 0), (2, 1)],
        color=(230, 160, 50),   # orange
        components=[DamageComponent(amount=3)],
    )


def create_t_shape() -> Item:
    """
    T-shape (4 cells)::

        X X X
        . X .
    """
    return Item(
        name="T-Shape",
        offsets=[(0, 0), (0, 1), (0, 2), (1, 1)],
        color=(180, 80, 220),   # purple
        components=[
            TriggerComponent(event="on_adjacent", effect="double_damage"),
        ],
    )


def create_square() -> Item:
    """
    Square / O-shape (4 cells)::

        X X
        X X
    """
    return Item(
        name="Square",
        offsets=[(0, 0), (0, 1), (1, 0), (1, 1)],
        color=(80, 200, 80),    # green
        components=[HealComponent(amount=2)],
    )


def create_bar() -> Item:
    """
    Bar / I-shape (4 cells)::

        X
        X
        X
        X
    """
    return Item(
        name="Bar",
        offsets=[(0, 0), (1, 0), (2, 0), (3, 0)],
        color=(60, 180, 230),   # cyan
        components=[BuffComponent(stat="armor", value=5)],
    )


# Convenience: all built-in shape factories in one dict
SHAPE_FACTORIES: dict[str, callable] = {
    "L-Shape": create_l_shape,
    "T-Shape": create_t_shape,
    "Square":  create_square,
    "Bar":     create_bar,
}
