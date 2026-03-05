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
from backpack_editor.item import (
    create_l_shape, create_t_shape, create_square, create_bar,
)


class TestCell(unittest.TestCase):
    """Tests for the Cell dataclass-like object."""

    def setUp(self):
        pygame.init()

    def tearDown(self):
        pygame.quit()

    def test_cell_rect_position(self):
        """Cell rect (attached by GridRenderer) should start at the correct pixel offset."""
        grid = Grid(rows=4, cols=5)
        cell = grid.cells[2][3]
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


class TestGridItemPlacement(unittest.TestCase):
    """Tests for placing / removing items on the grid."""

    def setUp(self):
        pygame.init()
        self.grid = Grid(rows=8, cols=8)

    def tearDown(self):
        pygame.quit()

    # -- can_place --------------------------------------------------------

    def test_can_place_in_empty_grid(self):
        item = create_square()
        self.assertTrue(self.grid.can_place(item, 0, 0))

    def test_cannot_place_out_of_bounds_right(self):
        item = create_square()  # 2x2
        self.assertFalse(self.grid.can_place(item, 0, 7))  # col 7+1 = 8 → out

    def test_cannot_place_out_of_bounds_bottom(self):
        item = create_bar()  # 4x1 vertical
        self.assertFalse(self.grid.can_place(item, 6, 0))  # row 6+3 = 9 → out

    def test_cannot_overlap_existing_item(self):
        sq = create_square()
        self.grid.place_item(sq, 0, 0)
        sq2 = create_square()
        self.assertFalse(self.grid.can_place(sq2, 0, 0))
        # Partially overlapping
        self.assertFalse(self.grid.can_place(sq2, 1, 1))

    def test_can_place_adjacent_without_overlap(self):
        sq = create_square()
        self.grid.place_item(sq, 0, 0)
        sq2 = create_square()
        self.assertTrue(self.grid.can_place(sq2, 0, 2))

    # -- place_item -------------------------------------------------------

    def test_place_item_registers_cells(self):
        item = create_l_shape()
        placed = self.grid.place_item(item, 0, 0)
        for r, c in placed.absolute_cells:
            self.assertIs(self.grid.item_at(r, c), placed)

    def test_place_item_invalid_raises(self):
        item = create_bar()
        with self.assertRaises(ValueError):
            self.grid.place_item(item, 6, 0)  # out of bounds

    # -- remove_item ------------------------------------------------------

    def test_remove_item_frees_cells(self):
        item = create_square()
        placed = self.grid.place_item(item, 2, 2)
        self.grid.remove_item(placed)
        for r, c in placed.absolute_cells:
            self.assertIsNone(self.grid.item_at(r, c))
        self.assertEqual(len(self.grid.placed_items), 0)

    # -- item_at ----------------------------------------------------------

    def test_item_at_empty_cell(self):
        self.assertIsNone(self.grid.item_at(0, 0))

    # -- clear ------------------------------------------------------------

    def test_clear_removes_all(self):
        self.grid.place_item(create_square(), 0, 0)
        self.grid.place_item(create_bar(), 0, 4)
        self.grid.clear()
        self.assertEqual(len(self.grid.placed_items), 0)
        self.assertIsNone(self.grid.item_at(0, 0))

    # -- rotated placement ------------------------------------------------

    def test_place_rotated_bar(self):
        """A bar rotated 90° CW (horizontal) should occupy 1 row, 4 cols."""
        bar = create_bar()
        bar.rotate_cw()
        placed = self.grid.place_item(bar, 0, 0)
        expected = [(0, 0), (0, 1), (0, 2), (0, 3)]
        self.assertEqual(sorted(placed.absolute_cells), expected)

    def test_place_rotated_l_shape(self):
        """Rotated L-shape should still be placeable and track correctly."""
        l_item = create_l_shape()
        l_item.rotate_cw()
        placed = self.grid.place_item(l_item, 0, 0)
        self.assertEqual(len(placed.absolute_cells), 4)
        for r, c in placed.absolute_cells:
            self.assertIs(self.grid.item_at(r, c), placed)


if __name__ == "__main__":
    unittest.main()
