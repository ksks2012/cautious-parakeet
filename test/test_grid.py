#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for backpack_editor.grid
"""

import unittest
import pygame

from backpack_editor.constants import (
    GRID_ORIGIN_X, GRID_ORIGIN_Y, CELL_SIZE,
)
from backpack_editor.grid import Cell, Grid


class TestCell(unittest.TestCase):
    """Tests for the Cell dataclass-like object."""

    def test_cell_rect_position(self):
        """Cell rect should start at the correct pixel offset."""
        cell = Cell(row=2, col=3)
        expected_x = GRID_ORIGIN_X + 3 * CELL_SIZE
        expected_y = GRID_ORIGIN_Y + 2 * CELL_SIZE
        self.assertEqual(cell.rect.x, expected_x)
        self.assertEqual(cell.rect.y, expected_y)
        self.assertEqual(cell.rect.width, CELL_SIZE)
        self.assertEqual(cell.rect.height, CELL_SIZE)

    def test_cell_repr(self):
        cell = Cell(0, 0)
        self.assertIn("row=0", repr(cell))
        self.assertIn("col=0", repr(cell))


class TestGrid(unittest.TestCase):
    """Tests for the Grid container."""

    def setUp(self):
        # pygame.init() is needed for Rect and font; headless is fine
        pygame.init()
        self.grid = Grid(rows=4, cols=5)

    def tearDown(self):
        pygame.quit()

    def test_grid_dimensions(self):
        self.assertEqual(self.grid.rows, 4)
        self.assertEqual(self.grid.cols, 5)
        self.assertEqual(len(self.grid.cells), 4)
        self.assertEqual(len(self.grid.cells[0]), 5)

    def test_cell_at_pixel_inside(self):
        """Clicking the centre of cell (1, 2) should return that cell."""
        cell = self.grid.cells[1][2]
        cx = cell.rect.centerx
        cy = cell.rect.centery
        found = self.grid.cell_at_pixel(cx, cy)
        self.assertIs(found, cell)

    def test_cell_at_pixel_outside(self):
        """Clicking outside the grid should return None."""
        result = self.grid.cell_at_pixel(0, 0)
        self.assertIsNone(result)

    def test_cell_at_pixel_top_left_corner(self):
        """The very first pixel of cell (0,0) should still hit."""
        cell_00 = self.grid.cells[0][0]
        found = self.grid.cell_at_pixel(cell_00.rect.x, cell_00.rect.y)
        self.assertIs(found, cell_00)

    def test_border_rect_encloses_grid(self):
        """The border rect should be slightly larger than the grid area."""
        br = self.grid.border_rect
        grid_w = self.grid.cols * CELL_SIZE
        grid_h = self.grid.rows * CELL_SIZE
        self.assertGreaterEqual(br.width, grid_w)
        self.assertGreaterEqual(br.height, grid_h)


if __name__ == "__main__":
    unittest.main()
