#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Grid model and rendering for the backpack editor.

The grid is a 2-D array of cells.  Each cell knows its own
row / column index and the pixel rectangle it occupies on screen.
"""

import pygame

from backpack_editor.constants import (
    GRID_ROWS, GRID_COLS, CELL_SIZE,
    GRID_ORIGIN_X, GRID_ORIGIN_Y,
    GRID_LINE_WIDTH, GRID_BORDER_WIDTH,
    COLOR_GRID_LINE, COLOR_GRID_BORDER,
    COLOR_CELL_BG, COLOR_CELL_HOVER,
    COLOR_COORD_TEXT, COORD_FONT_SIZE,
)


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

    # --- drawing ---------------------------------------------------------

    def draw(self, surface: pygame.Surface, mouse_pos: tuple[int, int]) -> None:
        """Draw the full grid with coordinate labels and hover highlight."""
        hover_cell = self.cell_at_pixel(*mouse_pos)
        self._draw_cells(surface, hover_cell)
        self._draw_grid_lines(surface)
        self._draw_border(surface)
        self._draw_coordinates(surface)

    def _draw_cells(self, surface: pygame.Surface, hover_cell: Cell | None) -> None:
        """Fill every cell; highlight the one under the cursor."""
        for row in self.cells:
            for cell in row:
                color = COLOR_CELL_HOVER if cell is hover_cell else COLOR_CELL_BG
                surface.fill(color, cell.rect)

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
