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

# --- Preview overlay colours (R, G, B, A) ---
COLOR_PREVIEW_OK = (80, 220, 80, 100)       # green tint  – can place
COLOR_PREVIEW_BAD = (220, 60, 60, 100)      # red tint    – cannot place
COLOR_ITEM_BORDER = (255, 255, 255)          # white outline on placed items
COLOR_SELECTION = (255, 220, 50)             # yellow outline for selected item

# --- Side panel ---
PANEL_X = 640                   # left edge of the right-side panel
PANEL_WIDTH = 280
PANEL_ITEM_SIZE = 20            # px per cell when drawing thumbnails in panel

# --- Property panel (below status bar) ---
PROP_PANEL_X = GRID_ORIGIN_X
PROP_PANEL_Y = GRID_ORIGIN_Y + GRID_ROWS * CELL_SIZE + 50
PROP_PANEL_WIDTH = GRID_COLS * CELL_SIZE
PROP_LABEL_WIDTH = 60           # width for "Name:" label column
PROP_ROW_HEIGHT = 32

# --- Component display in property panel ---
COMP_LIST_Y_OFFSET = 40         # extra gap between name row and component list
COMP_ROW_HEIGHT = 24            # px height for each component line

# --- Tag display in property panel ---
TAG_ROW_HEIGHT = 24             # px height for the tags line

# --- Font ---
COORD_FONT_SIZE = 14
TITLE_FONT_SIZE = 20
