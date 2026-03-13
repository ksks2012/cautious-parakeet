#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for ToolbarPanel.

Tests widget construction, button dispatch, and callback wiring.
"""

import pytest
import pygame
import pygame_gui

from backpack_editor.ui.toolbar_panel import ToolbarPanel


# -----------------------------------------------------------------
#  Fixtures
# -----------------------------------------------------------------

@pytest.fixture(autouse=True)
def _init_pygame():
    """Ensure pygame is initialized / torn down for every test."""
    pygame.init()
    screen = pygame.display.set_mode((800, 600))
    yield
    pygame.quit()


@pytest.fixture()
def manager():
    return pygame_gui.UIManager((800, 600))


# -----------------------------------------------------------------
#  Construction
# -----------------------------------------------------------------

class TestConstruction:
    def test_creates_without_callbacks(self, manager):
        panel = ToolbarPanel(manager)
        assert panel is not None

    def test_creates_with_all_callbacks(self, manager):
        panel = ToolbarPanel(
            manager,
            on_save=lambda: None,
            on_load=lambda: None,
            on_clear=lambda: None,
            on_reload=lambda: None,
            on_new_blank=lambda: None,
            on_new_copy=lambda: None,
            on_delete=lambda: None,
        )
        assert panel is not None

    def test_buttons_exist(self, manager):
        panel = ToolbarPanel(manager)
        assert panel._btn_save is not None
        assert panel._btn_load is not None
        assert panel._btn_clear is not None
        assert panel._btn_reload is not None
        assert panel._btn_new_blank is not None
        assert panel._btn_new_copy is not None
        assert panel._btn_delete_item is not None


# -----------------------------------------------------------------
#  Button dispatch
# -----------------------------------------------------------------

class TestHandleButtonEvent:
    def test_save_fires(self, manager):
        calls = []
        panel = ToolbarPanel(manager, on_save=lambda: calls.append("save"))
        assert panel.handle_button_event(panel._btn_save) is True
        assert calls == ["save"]

    def test_load_fires(self, manager):
        calls = []
        panel = ToolbarPanel(manager, on_load=lambda: calls.append("load"))
        assert panel.handle_button_event(panel._btn_load) is True
        assert calls == ["load"]

    def test_clear_fires(self, manager):
        calls = []
        panel = ToolbarPanel(manager, on_clear=lambda: calls.append("clear"))
        assert panel.handle_button_event(panel._btn_clear) is True
        assert calls == ["clear"]

    def test_reload_fires(self, manager):
        calls = []
        panel = ToolbarPanel(
            manager, on_reload=lambda: calls.append("reload"),
        )
        assert panel.handle_button_event(panel._btn_reload) is True
        assert calls == ["reload"]

    def test_new_blank_fires(self, manager):
        calls = []
        panel = ToolbarPanel(
            manager, on_new_blank=lambda: calls.append("new_blank"),
        )
        assert panel.handle_button_event(panel._btn_new_blank) is True
        assert calls == ["new_blank"]

    def test_new_copy_fires(self, manager):
        calls = []
        panel = ToolbarPanel(
            manager, on_new_copy=lambda: calls.append("new_copy"),
        )
        assert panel.handle_button_event(panel._btn_new_copy) is True
        assert calls == ["new_copy"]

    def test_delete_fires(self, manager):
        calls = []
        panel = ToolbarPanel(
            manager, on_delete=lambda: calls.append("delete"),
        )
        assert panel.handle_button_event(panel._btn_delete_item) is True
        assert calls == ["delete"]

    def test_unknown_element_returns_false(self, manager):
        panel = ToolbarPanel(manager)
        dummy = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(0, 0, 50, 50),
            text="?",
            manager=manager,
        )
        assert panel.handle_button_event(dummy) is False

    def test_no_callback_returns_false(self, manager):
        """If on_save is None, clicking Save should not dispatch."""
        panel = ToolbarPanel(manager)  # all callbacks None
        assert panel.handle_button_event(panel._btn_save) is False

    def test_multiple_callbacks(self, manager):
        """All callbacks can fire independently."""
        calls = []
        panel = ToolbarPanel(
            manager,
            on_save=lambda: calls.append("save"),
            on_load=lambda: calls.append("load"),
            on_clear=lambda: calls.append("clear"),
            on_reload=lambda: calls.append("reload"),
            on_new_blank=lambda: calls.append("new_blank"),
            on_new_copy=lambda: calls.append("new_copy"),
            on_delete=lambda: calls.append("delete"),
        )
        panel.handle_button_event(panel._btn_save)
        panel.handle_button_event(panel._btn_load)
        panel.handle_button_event(panel._btn_clear)
        panel.handle_button_event(panel._btn_reload)
        panel.handle_button_event(panel._btn_new_blank)
        panel.handle_button_event(panel._btn_new_copy)
        panel.handle_button_event(panel._btn_delete_item)
        assert calls == [
            "save", "load", "clear", "reload",
            "new_blank", "new_copy", "delete",
        ]
