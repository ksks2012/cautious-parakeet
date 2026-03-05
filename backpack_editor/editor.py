#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Main editor application – ties together the grid, UI, and game loop.
"""

import pygame
import pygame_gui

from backpack_editor.constants import (
    WINDOW_WIDTH, WINDOW_HEIGHT, WINDOW_TITLE, FPS,
    COLOR_BG, COLOR_TITLE_TEXT, TITLE_FONT_SIZE,
    GRID_ORIGIN_X, GRID_ORIGIN_Y, GRID_ROWS, GRID_COLS, CELL_SIZE,
)
from backpack_editor.grid import Grid


class Editor:
    """Top-level editor class that owns the pygame window and main loop."""

    def __init__(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption(WINDOW_TITLE)
        self.clock = pygame.time.Clock()

        # pygame_gui manager (theme can be customised later)
        self.ui_manager = pygame_gui.UIManager(
            (WINDOW_WIDTH, WINDOW_HEIGHT),
        )

        self.grid = Grid(GRID_ROWS, GRID_COLS)
        self._title_font = pygame.font.SysFont("monospace", TITLE_FONT_SIZE, bold=True)
        self.running = True

        # Status label – shows the cell the cursor is hovering over
        self._status_label = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(
                GRID_ORIGIN_X,
                GRID_ORIGIN_Y + GRID_ROWS * CELL_SIZE + 16,
                GRID_COLS * CELL_SIZE,
                28,
            ),
            text="Hover over a cell to see its coordinates",
            manager=self.ui_manager,
        )

    # -----------------------------------------------------------------
    #  Main loop
    # -----------------------------------------------------------------

    def run(self) -> None:
        """Enter the main event / draw loop."""
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            self._handle_events(dt)
            self._update(dt)
            self._draw()
        pygame.quit()

    # -----------------------------------------------------------------
    #  Event handling
    # -----------------------------------------------------------------

    def _handle_events(self, dt: float) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

            # Let pygame_gui process the event first
            self.ui_manager.process_events(event)

        # Update the UI manager each frame
        self.ui_manager.update(dt)

    # -----------------------------------------------------------------
    #  Logic update
    # -----------------------------------------------------------------

    def _update(self, dt: float) -> None:  # noqa: ARG002 – dt reserved for future use
        mouse_pos = pygame.mouse.get_pos()
        cell = self.grid.cell_at_pixel(*mouse_pos)
        if cell is not None:
            self._status_label.set_text(
                f"Cell  row={cell.row}  col={cell.col}  |  "
                f"pixel=({cell.rect.x}, {cell.rect.y})"
            )
        else:
            self._status_label.set_text("Hover over a cell to see its coordinates")

    # -----------------------------------------------------------------
    #  Drawing
    # -----------------------------------------------------------------

    def _draw(self) -> None:
        self.screen.fill(COLOR_BG)

        # Title
        title_surf = self._title_font.render(
            "Backpack Editor – Grid View", True, COLOR_TITLE_TEXT,
        )
        self.screen.blit(title_surf, (GRID_ORIGIN_X, 20))

        # Grid (with hover highlight)
        mouse_pos = pygame.mouse.get_pos()
        self.grid.draw(self.screen, mouse_pos)

        # pygame_gui overlay
        self.ui_manager.draw_ui(self.screen)

        pygame.display.flip()
