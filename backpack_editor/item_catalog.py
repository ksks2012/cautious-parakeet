#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Item catalog — pure-logic layer for managing item templates.

Encapsulates all YAML load / save / create / copy / delete operations
with **no** pygame or UI dependency.  The UI panels call into this
object and react to the results.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from backpack_editor.item import Item
from backpack_editor.item_loader import (
    ItemTemplate,
    reload_item_registry,
    save_item_yaml,
    item_yaml_path_for_id,
    delete_item_yaml,
)
from backpack_editor.component import component_from_dict
from backpack_editor.validation import (
    validate_item,
    validate_item_id,
)

logger = logging.getLogger(__name__)


# =====================================================================
#  Result containers (simple value objects, no UI knowledge)
# =====================================================================

class CatalogResult:
    """
    Return value from catalog operations.

    Attributes
    ----------
    ok : bool
        Whether the operation succeeded.
    message : str
        Human-readable status / error message.
    item : Item | None
        The item created or affected (when relevant).
    template_id : str | None
        The resolved template id (when relevant).
    """

    __slots__ = ("ok", "message", "item", "template_id")

    def __init__(
        self,
        ok: bool,
        message: str,
        item: Item | None = None,
        template_id: str | None = None,
    ) -> None:
        self.ok = ok
        self.message = message
        self.item = item
        self.template_id = template_id


# =====================================================================
#  ItemCatalog
# =====================================================================

class ItemCatalog:
    """
    Manages item templates loaded from YAML files.

    Provides create / copy / delete / save operations.
    All methods are pure logic — no pygame or widget references.
    """

    def __init__(self) -> None:
        self._templates: dict[str, ItemTemplate] = {}
        self._load_errors: list[str] = []

    # -----------------------------------------------------------------
    #  Properties
    # -----------------------------------------------------------------

    @property
    def templates(self) -> dict[str, ItemTemplate]:
        """Read-only view of the currently loaded templates."""
        return dict(self._templates)

    @property
    def load_errors(self) -> list[str]:
        """Errors from the most recent load / reload."""
        return list(self._load_errors)

    @property
    def template_count(self) -> int:
        return len(self._templates)

    @property
    def error_count(self) -> int:
        return len(self._load_errors)

    # -----------------------------------------------------------------
    #  Load / Reload
    # -----------------------------------------------------------------

    def load_all(self) -> None:
        """
        Load (or reload) all YAML item definitions.

        Uses ``strict=False`` so invalid files produce warnings
        instead of raising.  Errors are collected in :attr:`load_errors`.
        """
        self._load_errors = []
        try:
            self._templates = reload_item_registry(strict=False)
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to load item data: %s", exc)
            self._load_errors.append(str(exc))
            self._templates = {}

    def reload(self) -> None:
        """Alias for :meth:`load_all` (symmetry with old API)."""
        self.load_all()

    # -----------------------------------------------------------------
    #  Template queries
    # -----------------------------------------------------------------

    def get_template(self, tmpl_id: str) -> ItemTemplate | None:
        """Return a template by id, or *None*."""
        return self._templates.get(tmpl_id)

    def resolve_template_id(self, item: Item) -> str:
        """
        Find the template id that corresponds to *item*.

        First checks if the item name matches any known template.
        Falls back to a slug derived from the item name.
        """
        for tmpl_id, tmpl in self._templates.items():
            if tmpl.name == item.name:
                return tmpl_id
        # Fallback: slugify the name
        return item.name.lower().replace(" ", "_").replace("-", "_")

    def existing_names(self) -> set[str]:
        """Return the set of all template names."""
        return {t.name for t in self._templates.values()}

    # -----------------------------------------------------------------
    #  Create blank item
    # -----------------------------------------------------------------

    def create_blank(self) -> CatalogResult:
        """
        Create a new blank item with a unique name, save its YAML,
        and reload the registry.

        Returns a :class:`CatalogResult` with the new ``Item``
        and its template id on success.
        """
        base = "New Item"
        existing = self.existing_names()
        name = base
        counter = 2
        while name in existing:
            name = f"{base} {counter}"
            counter += 1

        item = Item(
            name=name,
            offsets=[(0, 0)],
            color=(180, 180, 180),
        )

        tmpl_id = self.resolve_template_id(item)
        try:
            yaml_path = item_yaml_path_for_id(tmpl_id)
            save_item_yaml(item, yaml_path, item_id=tmpl_id)
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to save new item YAML: %s", exc)
            return CatalogResult(ok=False, message=f"Save failed: {exc}")

        self.reload()
        return CatalogResult(
            ok=True,
            message=f"Created & saved: {name}",
            item=item,
            template_id=tmpl_id,
        )

    # -----------------------------------------------------------------
    #  Copy item
    # -----------------------------------------------------------------

    def create_copy(
        self,
        source: Item,
        extra_names: set[str] | None = None,
    ) -> CatalogResult:
        """
        Create a deep copy of *source* with a unique name, save its
        YAML, and reload the registry.

        Parameters
        ----------
        source : Item
            The item to copy.
        extra_names : set[str], optional
            Additional names (e.g. placed items on grid) to avoid
            when generating the unique copy name.

        Returns a :class:`CatalogResult` with the new ``Item``
        and its template id on success.
        """
        existing = self.existing_names()
        if extra_names:
            existing |= extra_names

        name = f"{source.name} (Copy)"
        counter = 2
        while name in existing:
            name = f"{source.name} (Copy {counter})"
            counter += 1

        # Deep-copy components via round-trip serialisation
        comps = [component_from_dict(c.to_dict()) for c in source.components]

        item = Item(
            name=name,
            offsets=list(source._base_offsets),
            color=source.color,
            components=comps,
            tags=set(source.tags),
        )

        tmpl_id = self.resolve_template_id(item)
        try:
            yaml_path = item_yaml_path_for_id(tmpl_id)
            save_item_yaml(item, yaml_path, item_id=tmpl_id)
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to save copied item YAML: %s", exc)
            return CatalogResult(ok=False, message=f"Save failed: {exc}")

        self.reload()
        return CatalogResult(
            ok=True,
            message=f"Copied & saved: {name}",
            item=item,
            template_id=tmpl_id,
        )

    # -----------------------------------------------------------------
    #  Delete item
    # -----------------------------------------------------------------

    def delete(self, tmpl_id: str, *, recycle: bool = True) -> CatalogResult:
        """
        Delete the YAML file for *tmpl_id*.

        When *recycle* is True the file is moved to ``_trash/``.

        Returns a :class:`CatalogResult`.  On success the registry
        is reloaded automatically.
        """
        try:
            removed_path = delete_item_yaml(tmpl_id, recycle=recycle)
            if removed_path:
                self.reload()
                action = "moved to _trash/" if recycle else "deleted"
                return CatalogResult(
                    ok=True,
                    message=f"YAML {action}: {removed_path.name}",
                    template_id=tmpl_id,
                )
            else:
                return CatalogResult(
                    ok=True,
                    message="No YAML file found for this item",
                    template_id=tmpl_id,
                )
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to delete item YAML: %s", exc)
            return CatalogResult(ok=False, message=f"Delete failed: {exc}")

    # -----------------------------------------------------------------
    #  Save (update existing item)
    # -----------------------------------------------------------------

    def save_item(
        self,
        item: Item,
        *,
        original_name: str | None = None,
    ) -> CatalogResult:
        """
        Validate *item* then write it back to its YAML file.

        Parameters
        ----------
        item : Item
            The item with (possibly edited) properties.
        original_name : str, optional
            The name before editing — prevents false-positive
            duplicate-name errors when the name hasn't changed.

        Returns a :class:`CatalogResult`.
        """
        tmpl_id = self.resolve_template_id(item)

        # --- Validate ---
        existing_names = [t.name for t in self._templates.values()]
        result = validate_item(
            item,
            existing_names=existing_names,
            original_name=original_name,
        )
        if not result.ok:
            return CatalogResult(ok=False, message=result.first_message())

        id_result = validate_item_id(tmpl_id)
        if not id_result.ok:
            return CatalogResult(ok=False, message=id_result.first_message())

        # --- Save ---
        try:
            yaml_path = item_yaml_path_for_id(tmpl_id)

            # Preserve description from existing template if available
            description = ""
            tmpl = self._templates.get(tmpl_id)
            if tmpl is not None:
                description = tmpl.description

            saved_path = save_item_yaml(
                item,
                yaml_path,
                item_id=tmpl_id,
                description=description,
            )
            self.reload()
            return CatalogResult(
                ok=True,
                message=f"Saved YAML: {saved_path.name}",
                template_id=tmpl_id,
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to save item YAML: %s", exc)
            return CatalogResult(ok=False, message=f"YAML save failed: {exc}")
