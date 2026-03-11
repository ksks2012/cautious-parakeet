#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Global constants for the backpack grid editor.
"""

# --- Window ---
WINDOW_WIDTH = 1100
WINDOW_HEIGHT = 1000
WINDOW_TITLE = "Backpack Editor"
FPS = 60

# --- Grid ---
GRID_ROWS = 8
GRID_COLS = 8
CELL_SIZE = 64          # px per cell
GRID_LINE_WIDTH = 1     # px for inner grid lines
GRID_BORDER_WIDTH = 2   # px for outer border

# --- Grid position (top-left corner of the grid area on screen) ---
GRID_ORIGIN_X = 230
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

# --- Left-side item list panel ---
ITEM_LIST_X = 10                # left edge of the item list
ITEM_LIST_Y = 80                # top of the item list area
ITEM_LIST_WIDTH = 200           # width of the item list panel
ITEM_LIST_ROW_HEIGHT = 44       # height per item entry
ITEM_PREVIEW_SIZE = 8           # px per cell in the small shape preview
ITEM_PREVIEW_X_OFFSET = 8      # px inset for the preview from the button left
ITEM_PREVIEW_Y_OFFSET = 6      # px inset for the preview from the button top

# --- Right-side panel (file ops + property panel) ---
PANEL_X = GRID_ORIGIN_X + GRID_COLS * CELL_SIZE + 20
PANEL_WIDTH = WINDOW_WIDTH - PANEL_X - 10
PANEL_ITEM_SIZE = 20            # px per cell when drawing thumbnails in panel

# --- Property panel (below status bar) ---
PROP_PANEL_X = GRID_ORIGIN_X
PROP_PANEL_Y = GRID_ORIGIN_Y + GRID_ROWS * CELL_SIZE + 50
PROP_PANEL_WIDTH = GRID_COLS * CELL_SIZE
PROP_LABEL_WIDTH = 60           # width for "Name:" label column
PROP_ROW_HEIGHT = 28

# --- Component display in property panel ---
COMP_LIST_Y_OFFSET = 12         # gap between tags row and component list
COMP_ROW_HEIGHT = 22            # px height for each component line

# --- Tag display in property panel ---
TAG_ROW_HEIGHT = 22             # px height for the tags line

# --- Validation overlay ---
COLOR_ERROR_TEXT = (255, 80, 80)        # red for error messages
COLOR_SUCCESS_TEXT = (80, 220, 80)      # green for success messages

# --- Font ---
COORD_FONT_SIZE = 14
TITLE_FONT_SIZE = 20
