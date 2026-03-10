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
        tags: set[str] | Sequence[str] | None = None,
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

        # Tag set – lightweight labels for component-based interactions
        self.tags: set[str] = set(tags) if tags else set()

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
            "tags": sorted(self.tags),
        }

    def to_yaml_dict(self, item_id: str | None = None) -> dict:
        """
        Serialise the item to a YAML-schema-compatible dict.

        This produces a dict suitable for writing back to a
        ``data/items/*.yaml`` file.  Unlike :meth:`to_dict`, it uses
        the YAML field names (``id``, ``shape``, ``color``, etc.) and
        calls ``Component.to_yaml_dict()`` so that bound behavior
        names are included.

        Parameters
        ----------
        item_id : str, optional
            The ``id`` field in the YAML file.  When *None*, a slug is
            derived from the item name.
        """
        if item_id is None:
            item_id = self.name.lower().replace(" ", "_").replace("-", "_")

        d: dict = {
            "id": item_id,
            "name": self.name,
            "shape": [list(o) for o in self._base_offsets],
            "color": list(self.color),
        }
        if self.tags:
            d["tags"] = sorted(self.tags)
        if self.components:
            d["components"] = [c.to_yaml_dict() for c in self.components]
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "Item":
        """
        Reconstruct an Item from a dict produced by ``to_dict()``.
        """
        # Deserialise components (backward-compatible: missing key → [])
        comp_dicts = data.get("components", [])
        components = [component_from_dict(cd) for cd in comp_dicts]

        # Deserialise tags (backward-compatible: missing key → empty set)
        tags = set(data.get("tags", []))

        item = cls(
            name=data["name"],
            offsets=[tuple(o) for o in data["base_offsets"]],
            color=tuple(data["color"]),
            components=components,
            tags=tags,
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

    def has_tag(self, tag: str) -> bool:
        """Return *True* if this item carries the given tag."""
        return tag in self.tags

    def has_any_tag(self, tags: set[str] | Sequence[str]) -> bool:
        """Return *True* if this item has at least one of *tags*."""
        return bool(self.tags & set(tags))

    def has_all_tags(self, tags: set[str] | Sequence[str]) -> bool:
        """Return *True* if this item carries every tag in *tags*."""
        return set(tags) <= self.tags

    def __repr__(self) -> str:
        return (
            f"Item(name={self.name!r}, rotation={self.rotation}°, "
            f"offsets={self.offsets}, tags={sorted(self.tags)})"
        )


# =====================================================================
#  Pre-defined shapes (legacy hard-coded factories for backward compat)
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
        tags={"weapon", "metal"},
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
            TriggerComponent(
                event="on_adjacent",
                effect="double_damage",
                required_tags={"weapon"},
            ),
        ],
        tags={"magic"},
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
        tags={"consumable", "organic"},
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
        tags={"armor", "metal"},
    )


# =====================================================================
#  SHAPE_FACTORIES — data-driven from YAML with hard-coded fallback
# =====================================================================

def _build_shape_factories() -> dict[str, callable]:
    """
    Build the shape factory dict.

    Tries to load from YAML data files first.  If that fails (e.g.
    data/ directory missing), falls back to the legacy hard-coded
    factories above.
    """
    try:
        from backpack_editor.item_loader import get_item_registry
        registry = get_item_registry(strict=False)
        if registry:
            return {
                tmpl.name: tmpl.create
                for tmpl in registry.values()
            }
    except Exception:  # noqa: BLE001
        pass

    # Fallback: legacy hard-coded factories
    return {
        "L-Shape": create_l_shape,
        "T-Shape": create_t_shape,
        "Square":  create_square,
        "Bar":     create_bar,
    }


SHAPE_FACTORIES: dict[str, callable] = _build_shape_factories()
