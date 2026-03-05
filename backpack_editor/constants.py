#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Global constants for the backpack grid editor.
"""

# --- Window ---
WINDOW_WIDTH = 960
WINDOW_HEIGHT = 720
WINDOW_TITLE = "Backpack Editor"
FPS = 60

# --- Grid ---
GRID_ROWS = 8
GRID_COLS = 8
CELL_SIZE = 64          # px per cell
GRID_LINE_WIDTH = 1     # px for inner grid lines
GRID_BORDER_WIDTH = 2   # px for outer border

# --- Grid position (top-left corner of the grid area on screen) ---
GRID_ORIGIN_X = 80
GRID_ORIGIN_Y = 80

# --- Colours (R, G, B) ---
COLOR_BG = (30, 30, 30)
COLOR_GRID_LINE = (80, 80, 80)
COLOR_GRID_BORDER = (200, 200, 200)
COLOR_CELL_BG = (45, 45, 48)
COLOR_CELL_HOVER = (70, 70, 80)
COLOR_COORD_TEXT = (180, 180, 180)
COLOR_TITLE_TEXT = (220, 220, 220)

# --- Font ---
COORD_FONT_SIZE = 14
TITLE_FONT_SIZE = 20
