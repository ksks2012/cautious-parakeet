#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Data-driven item loader.

Reads ``.yaml`` files from a directory and produces *item templates*
that can be instantiated into ``Item`` objects.  This replaces the
hard-coded factory functions and makes the editor fully data-driven.

Usage::

    from backpack_editor.item_loader import load_item_templates, item_registry

    # Load all *.yaml from the default data/items/ directory
    templates = load_item_templates()

    # Create an Item from a template
    sword = item_registry["l_shape"].create()
"""

from __future__ import annotations

import importlib.resources
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import yaml

from backpack_editor.component import (
    Component, component_from_dict, bind_behavior,
)
from backpack_editor.item import Item

logger = logging.getLogger(__name__)


# =====================================================================
#  Item template (read-only blueprint parsed from YAML)
# =====================================================================

@dataclass(frozen=False)
class ItemTemplate:
    """
    A read-only blueprint for creating ``Item`` instances.

    Each template corresponds to one ``.yaml`` definition file.
    """

    id: str
    name: str
    description: str
    shape: list[tuple[int, int]]
    color: tuple[int, int, int]
    tags: list[str] = field(default_factory=list)
    component_defs: list[dict[str, Any]] = field(default_factory=list)

    # Future-reserved
    evolution: dict[str, Any] | None = None

    def create(self) -> Item:
        """Instantiate a fresh ``Item`` from this template."""
        components: list[Component] = []
        for cd in self.component_defs:
            comp = component_from_dict(cd)
            # If the YAML definition includes a "behavior" key, look up
            # and bind the corresponding function from the behavior registry
            behavior_name = cd.get("behavior")
            if behavior_name:
                bind_behavior(comp, behavior_name)
            components.append(comp)
        return Item(
            name=self.name,
            offsets=list(self.shape),
            color=self.color,
            components=components,
            tags=set(self.tags),
        )


# =====================================================================
#  YAML validation helpers
# =====================================================================

class ItemDefinitionError(Exception):
    """Raised when a YAML item file is invalid."""


def _validate_and_parse(data: dict[str, Any], source: str = "<unknown>") -> ItemTemplate:
    """
    Validate a raw YAML dict and return an ``ItemTemplate``.

    Parameters
    ----------
    data : dict
        The parsed YAML content.
    source : str
        File path or identifier (used in error messages only).

    Raises
    ------
    ItemDefinitionError
        If required fields are missing or values are invalid.
    """
    # --- Required fields ---
    if "id" not in data:
        raise ItemDefinitionError(f"{source}: missing required field 'id'")
    item_id = str(data["id"])

    if "shape" not in data:
        raise ItemDefinitionError(f"{source}: missing required field 'shape'")
    raw_shape = data["shape"]
    if not isinstance(raw_shape, list) or len(raw_shape) == 0:
        raise ItemDefinitionError(f"{source}: 'shape' must be a non-empty list")
    shape: list[tuple[int, int]] = []
    for entry in raw_shape:
        if not isinstance(entry, (list, tuple)) or len(entry) != 2:
            raise ItemDefinitionError(
                f"{source}: each shape entry must be [row, col], got {entry!r}"
            )
        shape.append((int(entry[0]), int(entry[1])))
    if (0, 0) not in shape:
        raise ItemDefinitionError(f"{source}: shape must contain the anchor [0, 0]")

    if "color" not in data:
        raise ItemDefinitionError(f"{source}: missing required field 'color'")
    raw_color = data["color"]
    if not isinstance(raw_color, (list, tuple)) or len(raw_color) != 3:
        raise ItemDefinitionError(f"{source}: 'color' must be [R, G, B]")
    color = (int(raw_color[0]), int(raw_color[1]), int(raw_color[2]))

    # --- Optional fields ---
    name = str(data.get("name", item_id))
    description = str(data.get("description", ""))
    tags = [str(t) for t in data.get("tags", [])]

    # Components: each must have a "type" key
    raw_comps = data.get("components", [])
    comp_defs: list[dict[str, Any]] = []
    for i, comp in enumerate(raw_comps):
        if not isinstance(comp, dict):
            raise ItemDefinitionError(
                f"{source}: components[{i}] must be a dict, got {type(comp).__name__}"
            )
        if "type" not in comp:
            raise ItemDefinitionError(
                f"{source}: components[{i}] missing required 'type' key"
            )
        comp_defs.append(dict(comp))

    evolution = data.get("evolution", None)

    return ItemTemplate(
        id=item_id,
        name=name,
        description=description,
        shape=shape,
        color=color,
        tags=tags,
        component_defs=comp_defs,
        evolution=evolution,
    )


# =====================================================================
#  Loading functions
# =====================================================================

def load_item_template(path: str | Path) -> ItemTemplate:
    """
    Load a single item template from a YAML file.

    Raises ``ItemDefinitionError`` on validation failure.
    """
    path = Path(path)
    with open(path, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ItemDefinitionError(f"{path}: YAML root must be a mapping")
    return _validate_and_parse(data, source=str(path))


# =====================================================================
#  Saving functions (write-back to YAML)
# =====================================================================

def save_item_yaml(
    item: Item,
    path: str | Path,
    *,
    item_id: str | None = None,
    description: str = "",
) -> Path:
    """
    Save an ``Item`` to a YAML file using the standard schema.

    Uses an atomic write strategy: data is first written to a
    temporary file in the same directory, then renamed over the
    target path.  This prevents a half-written file if the process
    is interrupted.

    Parameters
    ----------
    item : Item
        The item to serialise.
    path : path-like
        Destination file path (will be created or overwritten).
    item_id : str, optional
        The ``id`` field.  Derived from the item name if not given.
    description : str
        Optional description / flavour text.

    Returns
    -------
    Path
        The absolute path of the written file.
    """
    import os
    import tempfile

    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    data = item.to_yaml_dict(item_id=item_id)
    if description:
        # Insert description right after name
        ordered: dict = {}
        for k, v in data.items():
            ordered[k] = v
            if k == "name":
                ordered["description"] = description
        data = ordered

    yaml_str = yaml.dump(
        data,
        default_flow_style=None,
        sort_keys=False,
        allow_unicode=True,
    )

    # Atomic write: write to temp file in the same directory, then rename
    fd, tmp_path = tempfile.mkstemp(
        dir=str(path.parent),
        prefix=f".{path.stem}_",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(yaml_str)
        os.replace(tmp_path, str(path))
    except BaseException:
        # Clean up the temp file on any failure
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise

    logger.info("Saved item %r to %s", data.get("id", "?"), path)
    return path


def delete_item_yaml(
    item_id: str,
    directory: str | Path | None = None,
    *,
    recycle: bool = True,
) -> Path | None:
    """
    Delete (or recycle) the YAML file for *item_id*.

    Parameters
    ----------
    item_id : str
        The item id whose file should be removed.
    directory : path-like, optional
        Scan this directory.  Defaults to the standard data dir.
    recycle : bool, default True
        When *True*, the file is moved to a ``_trash/`` sub-directory
        instead of being permanently deleted.

    Returns
    -------
    Path or None
        The path that was removed (or moved), or *None* if no file
        was found.
    """
    import shutil

    path = item_yaml_path_for_id(item_id, directory=directory)
    if not path.exists():
        logger.warning("No YAML file found for %r", item_id)
        return None

    if recycle:
        trash_dir = path.parent / "_trash"
        trash_dir.mkdir(exist_ok=True)
        dest = trash_dir / path.name
        # If a file with the same name is already in trash, overwrite it
        if dest.exists():
            dest.unlink()
        shutil.move(str(path), str(dest))
        logger.info("Recycled %s → %s", path.name, dest)
    else:
        path.unlink()
        logger.info("Deleted %s", path)

    return path


def item_yaml_path_for_id(item_id: str, directory: str | Path | None = None) -> Path:
    """
    Return the expected YAML file path for a given item id.

    Looks in the default data directory (or *directory* if given).
    If no existing file is found, returns ``<directory>/<item_id>.yaml``.
    """
    if directory is None:
        directory = _default_data_dir()
    directory = Path(directory)

    # First check if there's an existing file that defines this id
    for p in directory.iterdir():
        if p.suffix.lower() not in (".yaml", ".yml"):
            continue
        if p.name.startswith("_"):
            continue
        try:
            with open(p, "r", encoding="utf-8") as fh:
                data = yaml.safe_load(fh)
            if isinstance(data, dict) and str(data.get("id", "")) == item_id:
                return p
        except Exception:  # noqa: BLE001
            continue

    # No existing file found — return a new path
    return directory / f"{item_id}.yaml"


def load_item_templates(
    directory: str | Path | None = None,
    *,
    strict: bool = True,
) -> dict[str, ItemTemplate]:
    """
    Load all ``.yaml`` / ``.yml`` item definitions from a directory.

    Parameters
    ----------
    directory : path-like, optional
        The folder to scan.  Defaults to ``data/items/`` relative to
        the project root (auto-detected via package resources).
    strict : bool, default True
        When *True*, any validation error raises immediately.
        When *False*, invalid files are logged as warnings and
        skipped — the editor can still start with partial data.

    Returns
    -------
    dict[str, ItemTemplate]
        Mapping from ``item_id`` → template.

    Raises
    ------
    ItemDefinitionError
        If any file fails validation or has a duplicate ``id``
        (only when *strict=True*).
    """
    if directory is None:
        directory = _default_data_dir()

    directory = Path(directory)
    templates: dict[str, ItemTemplate] = {}
    errors: list[str] = []

    yaml_files = sorted(
        p for p in directory.iterdir()
        if p.suffix.lower() in (".yaml", ".yml") and not p.name.startswith("_")
    )

    for path in yaml_files:
        try:
            tmpl = load_item_template(path)
        except (ItemDefinitionError, Exception) as exc:  # noqa: BLE001
            msg = f"Failed to load {path.name}: {exc}"
            if strict:
                raise ItemDefinitionError(msg) from exc
            logger.warning(msg)
            errors.append(msg)
            continue

        if tmpl.id in templates:
            msg = (
                f"Duplicate item id {tmpl.id!r} "
                f"(first in {templates[tmpl.id].name!r}, again in {path.name})"
            )
            if strict:
                raise ItemDefinitionError(msg)
            logger.warning(msg)
            errors.append(msg)
            continue

        templates[tmpl.id] = tmpl

    if errors:
        logger.warning(
            "Loaded %d item(s) with %d error(s) from %s",
            len(templates), len(errors), directory,
        )
    else:
        logger.info("Loaded %d item(s) from %s", len(templates), directory)

    return templates


def _default_data_dir() -> Path:
    """
    Locate the default ``data/items/`` directory.

    Tries:
      1. ``<project_root>/data/items/``  (development layout)
      2. Package resources fallback
    """
    # Walk up from this file to find the project root
    pkg_dir = Path(__file__).resolve().parent          # backpack_editor/
    project_root = pkg_dir.parent                      # backpack/
    candidate = project_root / "data" / "items"
    if candidate.is_dir():
        return candidate
    raise FileNotFoundError(
        f"Cannot find default item data directory. "
        f"Tried: {candidate}"
    )


# =====================================================================
#  Module-level convenience: auto-loaded registry
# =====================================================================

# Lazy singleton — populated on first access
_item_registry: dict[str, ItemTemplate] | None = None


def get_item_registry(*, strict: bool = True) -> dict[str, ItemTemplate]:
    """
    Return the global item template registry.

    On first call, loads all YAML files from the default data
    directory.  Subsequent calls return the cached result.
    """
    global _item_registry
    if _item_registry is None:
        _item_registry = load_item_templates(strict=strict)
    return _item_registry


def reload_item_registry(
    directory: str | Path | None = None,
    *,
    strict: bool = True,
) -> dict[str, ItemTemplate]:
    """Force-reload the item registry (useful after editing YAML)."""
    global _item_registry
    _item_registry = load_item_templates(directory, strict=strict)
    return _item_registry


def create_item(item_id: str) -> Item:
    """
    Create an ``Item`` instance by looking up *item_id* in the
    global template registry.

    Raises ``KeyError`` if the id is not found.
    """
    registry = get_item_registry()
    if item_id not in registry:
        raise KeyError(f"Unknown item id: {item_id!r}")
    return registry[item_id].create()
