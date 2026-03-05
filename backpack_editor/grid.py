#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Grid model and rendering for the backpack editor.

The grid is a 2-D array of cells.  Each cell knows its own
row / column index and the pixel rectangle it occupies on screen.
"""

from __future__ import annotations

import pygame

from backpack_editor.constants import (
    GRID_ROWS, GRID_COLS, CELL_SIZE,
    GRID_ORIGIN_X, GRID_ORIGIN_Y,
    GRID_LINE_WIDTH, GRID_BORDER_WIDTH,
    COLOR_GRID_LINE, COLOR_GRID_BORDER,
    COLOR_CELL_BG, COLOR_CELL_HOVER,
    COLOR_COORD_TEXT, COORD_FONT_SIZE,
    COLOR_PREVIEW_OK, COLOR_PREVIEW_BAD, COLOR_ITEM_BORDER,
)
from backpack_editor.item import Item


class Cell:
    """Represents a single cell in the backpack grid."""

    def __init__(self, row: int, col: int):
        self.row = row
        self.col = col
        # Pixel rectangle on screen
        self.rect = pygame.Rect(
            GRID_ORIGIN_X + col * CELL_SIZE,
            GRID_ORIGIN_Y + row * CELL_SIZE,
            CELL_SIZE,
            CELL_SIZE,
        )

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


class Grid:
    """
    The backpack grid.

    Holds *rows x cols* ``Cell`` objects and provides helpers for
    hit-testing and drawing.
    """

    def __init__(self, rows: int = GRID_ROWS, cols: int = GRID_COLS):
        self.rows = rows
        self.cols = cols
        self.cells: list[list[Cell]] = [
            [Cell(r, c) for c in range(cols)]
            for r in range(rows)
        ]
        # The bounding rectangle of the entire grid (including border)
        self.border_rect = pygame.Rect(
            GRID_ORIGIN_X - GRID_BORDER_WIDTH,
            GRID_ORIGIN_Y - GRID_BORDER_WIDTH,
            cols * CELL_SIZE + GRID_BORDER_WIDTH * 2,
            rows * CELL_SIZE + GRID_BORDER_WIDTH * 2,
        )
        self._coord_font: pygame.font.Font | None = None

        # --- Item placement tracking ---
        # Maps (row, col) → PlacedItem for occupied cells
        self._occupied: dict[tuple[int, int], PlacedItem] = {}
        # All placed items (preserves insertion order)
        self._placed_items: list[PlacedItem] = []

    # --- helpers ---------------------------------------------------------

    def _get_coord_font(self) -> pygame.font.Font:
        """Lazy-init the coordinate label font."""
        if self._coord_font is None:
            self._coord_font = pygame.font.SysFont("monospace", COORD_FONT_SIZE)
        return self._coord_font

    def cell_at_pixel(self, x: int, y: int) -> Cell | None:
        """Return the cell under pixel position *(x, y)*, or *None*."""
        for row in self.cells:
            for cell in row:
                if cell.rect.collidepoint(x, y):
                    return cell
        return None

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

    def place_item(self, item: Item, anchor_row: int, anchor_col: int) -> PlacedItem:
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

    # --- drawing ---------------------------------------------------------

    def draw(
        self,
        surface: pygame.Surface,
        mouse_pos: tuple[int, int],
        preview_item: Item | None = None,
        preview_anchor: tuple[int, int] | None = None,
    ) -> None:
        """
        Draw the full grid.

        Parameters
        ----------
        surface : pygame.Surface
        mouse_pos : pixel position of the mouse cursor
        preview_item : the item currently held by the cursor (or None)
        preview_anchor : (row, col) anchor for the preview (or None)
        """
        hover_cell = self.cell_at_pixel(*mouse_pos)
        self._draw_cells(surface, hover_cell)
        self._draw_items(surface)
        if preview_item is not None and preview_anchor is not None:
            self._draw_preview(surface, preview_item, preview_anchor)
        self._draw_grid_lines(surface)
        self._draw_border(surface)
        self._draw_coordinates(surface)

    def _draw_cells(self, surface: pygame.Surface, hover_cell: Cell | None) -> None:
        """Fill every cell; highlight the one under the cursor."""
        for row in self.cells:
            for cell in row:
                color = COLOR_CELL_HOVER if cell is hover_cell else COLOR_CELL_BG
                surface.fill(color, cell.rect)

    def _draw_items(self, surface: pygame.Surface) -> None:
        """Draw coloured blocks for every placed item."""
        INSET = 2  # px inset so adjacent items remain visually distinct
        for placed in self._placed_items:
            color = placed.item.color
            for r, c in placed.absolute_cells:
                cell = self.cells[r][c]
                item_rect = cell.rect.inflate(-INSET * 2, -INSET * 2)
                surface.fill(color, item_rect)
                # Thin white border for each block
                pygame.draw.rect(surface, COLOR_ITEM_BORDER, item_rect, 1)

    def _draw_preview(
        self,
        surface: pygame.Surface,
        item: Item,
        anchor: tuple[int, int],
    ) -> None:
        """
        Draw a semi-transparent preview overlay for *item* at *anchor*.

        Green tint if the placement is valid, red if it would collide
        or go out of bounds.
        """
        can = self.can_place(item, anchor[0], anchor[1])
        overlay_color = COLOR_PREVIEW_OK if can else COLOR_PREVIEW_BAD

        # We need a per-cell alpha surface
        cell_surf = pygame.Surface((CELL_SIZE, CELL_SIZE), pygame.SRCALPHA)
        cell_surf.fill(overlay_color)

        for dr, dc in item.offsets:
            r, c = anchor[0] + dr, anchor[1] + dc
            if 0 <= r < self.rows and 0 <= c < self.cols:
                dest = self.cells[r][c].rect.topleft
                surface.blit(cell_surf, dest)

    def _draw_grid_lines(self, surface: pygame.Surface) -> None:
        """Draw inner grid lines (horizontal + vertical)."""
        x0 = GRID_ORIGIN_X
        y0 = GRID_ORIGIN_Y
        total_w = self.cols * CELL_SIZE
        total_h = self.rows * CELL_SIZE

        # Horizontal lines
        for r in range(1, self.rows):
            y = y0 + r * CELL_SIZE
            pygame.draw.line(surface, COLOR_GRID_LINE,
                             (x0, y), (x0 + total_w, y), GRID_LINE_WIDTH)

        # Vertical lines
        for c in range(1, self.cols):
            x = x0 + c * CELL_SIZE
            pygame.draw.line(surface, COLOR_GRID_LINE,
                             (x, y0), (x, y0 + total_h), GRID_LINE_WIDTH)

    def _draw_border(self, surface: pygame.Surface) -> None:
        """Draw the outer border rectangle."""
        pygame.draw.rect(surface, COLOR_GRID_BORDER,
                         self.border_rect, GRID_BORDER_WIDTH)

    def _draw_coordinates(self, surface: pygame.Surface) -> None:
        """
        Draw coordinate labels around the grid.

        - Column indices (0 .. cols-1) above each column.
        - Row indices    (0 .. rows-1) to the left of each row.
        - "(row, col)" inside each cell, centred.
        """
        font = self._get_coord_font()

        # Column headers (above grid)
        for c in range(self.cols):
            label = font.render(str(c), True, COLOR_COORD_TEXT)
            lx = GRID_ORIGIN_X + c * CELL_SIZE + (CELL_SIZE - label.get_width()) // 2
            ly = GRID_ORIGIN_Y - label.get_height() - 6
            surface.blit(label, (lx, ly))

        # Row headers (left of grid)
        for r in range(self.rows):
            label = font.render(str(r), True, COLOR_COORD_TEXT)
            lx = GRID_ORIGIN_X - label.get_width() - 8
            ly = GRID_ORIGIN_Y + r * CELL_SIZE + (CELL_SIZE - label.get_height()) // 2
            surface.blit(label, (lx, ly))

        # In-cell coordinate text
        for row in self.cells:
            for cell in row:
                text = f"{cell.row},{cell.col}"
                label = font.render(text, True, COLOR_COORD_TEXT)
                lx = cell.rect.x + (CELL_SIZE - label.get_width()) // 2
                ly = cell.rect.y + (CELL_SIZE - label.get_height()) // 2
                surface.blit(label, (lx, ly))
