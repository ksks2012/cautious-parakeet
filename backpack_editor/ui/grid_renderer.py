#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Grid renderer – all pygame drawing code for the backpack grid.

This module wraps a :class:`~backpack_editor.grid_model.GridModel` and
adds pixel-level helpers (cell rectangles, hit-testing, drawing).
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
    COLOR_SELECTION,
)
from backpack_editor.grid_model import GridModel, Cell, PlacedItem
from backpack_editor.item import Item


def _cell_rect(row: int, col: int) -> pygame.Rect:
    """Return the pixel rectangle for a given grid cell."""
    return pygame.Rect(
        GRID_ORIGIN_X + col * CELL_SIZE,
        GRID_ORIGIN_Y + row * CELL_SIZE,
        CELL_SIZE,
        CELL_SIZE,
    )


class GridRenderer:
    """
    Rendering layer on top of a :class:`GridModel`.

    Owns the pixel-level rectangles and all ``pygame.draw`` calls.
    The underlying :attr:`model` holds the pure placement logic.
    """

    def __init__(
        self,
        model: GridModel | None = None,
        rows: int = GRID_ROWS,
        cols: int = GRID_COLS,
    ) -> None:
        if model is None:
            model = GridModel(rows, cols)
        self.model = model

        # Pre-compute pixel rects for every cell
        self._cell_rects: list[list[pygame.Rect]] = [
            [_cell_rect(r, c) for c in range(self.model.cols)]
            for r in range(self.model.rows)
        ]

        # Attach a ``rect`` attribute to each Cell so that code which
        # previously relied on the old monolithic Grid class (where Cell
        # owned its own pygame.Rect) keeps working transparently.
        for r in range(self.model.rows):
            for c in range(self.model.cols):
                self.model.cells[r][c].rect = self._cell_rects[r][c]  # type: ignore[attr-defined]

        # The bounding rectangle of the entire grid (including border)
        self.border_rect = pygame.Rect(
            GRID_ORIGIN_X - GRID_BORDER_WIDTH,
            GRID_ORIGIN_Y - GRID_BORDER_WIDTH,
            self.model.cols * CELL_SIZE + GRID_BORDER_WIDTH * 2,
            self.model.rows * CELL_SIZE + GRID_BORDER_WIDTH * 2,
        )

        self._coord_font: pygame.font.Font | None = None

    # --- convenience delegation ------------------------------------------
    # Expose the most-used model attributes so the editor doesn't have
    # to say ``renderer.model.xxx`` for common operations.

    @property
    def rows(self) -> int:
        return self.model.rows

    @property
    def cols(self) -> int:
        return self.model.cols

    @property
    def cells(self):
        """Expose the model's cell grid (cells carry a ``.rect`` added at init)."""
        return self.model.cells

    @property
    def placed_items(self):
        return self.model.placed_items

    def can_place(self, item: Item, anchor_row: int, anchor_col: int) -> bool:
        return self.model.can_place(item, anchor_row, anchor_col)

    def place_item(self, item: Item, anchor_row: int, anchor_col: int):
        return self.model.place_item(item, anchor_row, anchor_col)

    def remove_item(self, placed) -> None:
        self.model.remove_item(placed)

    def item_at(self, row: int, col: int):
        return self.model.item_at(row, col)

    def clear(self) -> None:
        self.model.clear()

    def rename_item(self, placed, new_name: str) -> None:
        self.model.rename_item(placed, new_name)

    def to_dict(self) -> dict:
        return self.model.to_dict()

    def load_from_dict(self, data: dict) -> None:
        self.model.load_from_dict(data)

    # --- pixel helpers ---------------------------------------------------

    def cell_rect(self, row: int, col: int) -> pygame.Rect:
        """Return the pixel rectangle for the cell at *(row, col)*."""
        return self._cell_rects[row][col]

    def cell_at_pixel(self, x: int, y: int) -> Cell | None:
        """Return the :class:`Cell` under pixel *(x, y)*, or *None*."""
        for r in range(self.model.rows):
            for c in range(self.model.cols):
                if self._cell_rects[r][c].collidepoint(x, y):
                    return self.model.cells[r][c]
        return None

    # --- lazy font -------------------------------------------------------

    def _get_coord_font(self) -> pygame.font.Font:
        if self._coord_font is None:
            self._coord_font = pygame.font.SysFont("monospace", COORD_FONT_SIZE)
        return self._coord_font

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
        for r in range(self.model.rows):
            for c in range(self.model.cols):
                cell = self.model.cells[r][c]
                rect = self._cell_rects[r][c]
                color = COLOR_CELL_HOVER if cell is hover_cell else COLOR_CELL_BG
                surface.fill(color, rect)

    def _draw_items(self, surface: pygame.Surface) -> None:
        """Draw coloured blocks for every placed item."""
        INSET = 2  # px inset so adjacent items remain visually distinct
        for placed in self.model._placed_items:
            color = placed.item.color
            for r, c in placed.absolute_cells:
                rect = self._cell_rects[r][c]
                item_rect = rect.inflate(-INSET * 2, -INSET * 2)
                surface.fill(color, item_rect)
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
        can = self.model.can_place(item, anchor[0], anchor[1])
        overlay_color = COLOR_PREVIEW_OK if can else COLOR_PREVIEW_BAD

        cell_surf = pygame.Surface((CELL_SIZE, CELL_SIZE), pygame.SRCALPHA)
        cell_surf.fill(overlay_color)

        for dr, dc in item.offsets:
            r, c = anchor[0] + dr, anchor[1] + dc
            if 0 <= r < self.model.rows and 0 <= c < self.model.cols:
                dest = self._cell_rects[r][c].topleft
                surface.blit(cell_surf, dest)

    def _draw_grid_lines(self, surface: pygame.Surface) -> None:
        """Draw inner grid lines (horizontal + vertical)."""
        x0 = GRID_ORIGIN_X
        y0 = GRID_ORIGIN_Y
        total_w = self.model.cols * CELL_SIZE
        total_h = self.model.rows * CELL_SIZE

        for r in range(1, self.model.rows):
            y = y0 + r * CELL_SIZE
            pygame.draw.line(
                surface, COLOR_GRID_LINE,
                (x0, y), (x0 + total_w, y), GRID_LINE_WIDTH,
            )

        for c in range(1, self.model.cols):
            x = x0 + c * CELL_SIZE
            pygame.draw.line(
                surface, COLOR_GRID_LINE,
                (x, y0), (x, y0 + total_h), GRID_LINE_WIDTH,
            )

    def _draw_border(self, surface: pygame.Surface) -> None:
        """Draw the outer border rectangle."""
        pygame.draw.rect(
            surface, COLOR_GRID_BORDER,
            self.border_rect, GRID_BORDER_WIDTH,
        )

    def _draw_coordinates(self, surface: pygame.Surface) -> None:
        """
        Draw coordinate labels around the grid.

        - Column indices (0 .. cols-1) above each column.
        - Row indices    (0 .. rows-1) to the left of each row.
        - "(row, col)" inside each cell, centred.
        """
        font = self._get_coord_font()

        # Column headers (above grid)
        for c in range(self.model.cols):
            label = font.render(str(c), True, COLOR_COORD_TEXT)
            lx = GRID_ORIGIN_X + c * CELL_SIZE + (CELL_SIZE - label.get_width()) // 2
            ly = GRID_ORIGIN_Y - label.get_height() - 6
            surface.blit(label, (lx, ly))

        # Row headers (left of grid)
        for r in range(self.model.rows):
            label = font.render(str(r), True, COLOR_COORD_TEXT)
            lx = GRID_ORIGIN_X - label.get_width() - 8
            ly = (
                GRID_ORIGIN_Y
                + r * CELL_SIZE
                + (CELL_SIZE - label.get_height()) // 2
            )
            surface.blit(label, (lx, ly))

        # In-cell coordinate text
        for r in range(self.model.rows):
            for c in range(self.model.cols):
                text = f"{r},{c}"
                label = font.render(text, True, COLOR_COORD_TEXT)
                rect = self._cell_rects[r][c]
                lx = rect.x + (CELL_SIZE - label.get_width()) // 2
                ly = rect.y + (CELL_SIZE - label.get_height()) // 2
                surface.blit(label, (lx, ly))

    def draw_selection(
        self,
        surface: pygame.Surface,
        placed: PlacedItem,
    ) -> None:
        """
        Draw a highlight border around every cell occupied by *placed*.

        Used to indicate the currently selected item in the editor.
        """
        THICKNESS = 3
        for r, c in placed.absolute_cells:
            if 0 <= r < self.model.rows and 0 <= c < self.model.cols:
                rect = self._cell_rects[r][c]
                pygame.draw.rect(surface, COLOR_SELECTION, rect, THICKNESS)
