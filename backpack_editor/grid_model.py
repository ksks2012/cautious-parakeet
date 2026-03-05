#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pure-logic grid model for the backpack editor.

This module contains NO pygame or rendering dependencies.
All drawing is handled by ``backpack_editor.ui.grid_renderer``.
"""

from __future__ import annotations

from backpack_editor.item import Item


class Cell:
    """Represents a single cell in the backpack grid (logic only)."""

    def __init__(self, row: int, col: int) -> None:
        self.row = row
        self.col = col

    def __repr__(self) -> str:
        return f"Cell(row={self.row}, col={self.col})"


class PlacedItem:
    """
    Represents an item that has been placed on the grid.

    Attributes
    ----------
    item : Item
        The item definition (shape, colour, name …).
    anchor_row : int
        Grid row of the item's anchor (top-left of bounding box).
    anchor_col : int
        Grid column of the item's anchor.
    """

    def __init__(self, item: Item, anchor_row: int, anchor_col: int) -> None:
        self.item = item
        self.anchor_row = anchor_row
        self.anchor_col = anchor_col

    @property
    def absolute_cells(self) -> list[tuple[int, int]]:
        """Return the list of absolute (row, col) grid positions."""
        return [
            (self.anchor_row + dr, self.anchor_col + dc)
            for dr, dc in self.item.offsets
        ]

    def __repr__(self) -> str:
        return (
            f"PlacedItem({self.item.name!r}, anchor=({self.anchor_row}, "
            f"{self.anchor_col}), rot={self.item.rotation}°)"
        )


class GridModel:
    """
    Pure-logic backpack grid.

    Holds *rows × cols* ``Cell`` objects and provides placement /
    removal / query helpers.  Contains NO rendering code.
    """

    DEFAULT_ROWS = 8
    DEFAULT_COLS = 8

    def __init__(
        self,
        rows: int = DEFAULT_ROWS,
        cols: int = DEFAULT_COLS,
    ) -> None:
        self.rows = rows
        self.cols = cols
        self.cells: list[list[Cell]] = [
            [Cell(r, c) for c in range(cols)]
            for r in range(rows)
        ]

        # --- Item placement tracking ---
        # Maps (row, col) → PlacedItem for occupied cells
        self._occupied: dict[tuple[int, int], PlacedItem] = {}
        # All placed items (preserves insertion order)
        self._placed_items: list[PlacedItem] = []

    # --- item placement --------------------------------------------------

    @property
    def placed_items(self) -> list[PlacedItem]:
        """Read-only view of all items currently on the grid."""
        return list(self._placed_items)

    def can_place(self, item: Item, anchor_row: int, anchor_col: int) -> bool:
        """
        Return *True* if *item* can be placed at *(anchor_row, anchor_col)*
        without going out of bounds or overlapping an existing item.
        """
        for dr, dc in item.offsets:
            r, c = anchor_row + dr, anchor_col + dc
            if r < 0 or r >= self.rows or c < 0 or c >= self.cols:
                return False
            if (r, c) in self._occupied:
                return False
        return True

    def place_item(
        self, item: Item, anchor_row: int, anchor_col: int,
    ) -> PlacedItem:
        """
        Place *item* at *(anchor_row, anchor_col)*.

        Raises ``ValueError`` if the placement is invalid.
        Returns the ``PlacedItem`` wrapper.
        """
        if not self.can_place(item, anchor_row, anchor_col):
            raise ValueError(
                f"Cannot place {item.name!r} at ({anchor_row}, {anchor_col})"
            )
        placed = PlacedItem(item, anchor_row, anchor_col)
        for r, c in placed.absolute_cells:
            self._occupied[(r, c)] = placed
        self._placed_items.append(placed)
        return placed

    def remove_item(self, placed: PlacedItem) -> None:
        """Remove a previously placed item from the grid."""
        for r, c in placed.absolute_cells:
            self._occupied.pop((r, c), None)
        self._placed_items.remove(placed)

    def item_at(self, row: int, col: int) -> PlacedItem | None:
        """Return the ``PlacedItem`` occupying *(row, col)*, or *None*."""
        return self._occupied.get((row, col))

    def clear(self) -> None:
        """Remove every placed item."""
        self._occupied.clear()
        self._placed_items.clear()

    def rename_item(self, placed: PlacedItem, new_name: str) -> None:
        """
        Rename a placed item.

        Raises ``ValueError`` if *new_name* is empty or blank.
        """
        stripped = new_name.strip()
        if not stripped:
            raise ValueError("Item name must not be empty")
        placed.item.name = stripped

    # --- serialisation ---------------------------------------------------

    def to_dict(self) -> dict:
        """
        Serialise the full grid state (dimensions + placed items) to a
        JSON-friendly dict.
        """
        items_data = []
        for placed in self._placed_items:
            items_data.append({
                "item": placed.item.to_dict(),
                "anchor_row": placed.anchor_row,
                "anchor_col": placed.anchor_col,
            })
        return {
            "rows": self.rows,
            "cols": self.cols,
            "placed_items": items_data,
        }

    def load_from_dict(self, data: dict) -> None:
        """
        Restore grid state from a dict produced by ``to_dict()``.

        The grid dimensions (rows, cols) must match; placed items are
        cleared and re-populated.
        """
        if data["rows"] != self.rows or data["cols"] != self.cols:
            raise ValueError(
                f"Grid size mismatch: file has {data['rows']}x{data['cols']}, "
                f"but current grid is {self.rows}x{self.cols}"
            )
        self.clear()
        for entry in data["placed_items"]:
            item = Item.from_dict(entry["item"])
            self.place_item(item, entry["anchor_row"], entry["anchor_col"])
