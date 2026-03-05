#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Save / Load helpers for the backpack grid editor.

File format
-----------
A ``.json`` file with structure::

    {
        "version": 1,
        "grid": {
            "rows": 8,
            "cols": 8,
            "placed_items": [
                {
                    "item": { "name": "L-Shape", "color": [230,160,50],
                              "base_offsets": [[0,0],[1,0],[2,0],[2,1]],
                              "rotation": 0 },
                    "anchor_row": 0,
                    "anchor_col": 0
                },
                ...
            ]
        }
    }

``version`` is bumped when the schema changes so old files can be
migrated in the future.
"""

from __future__ import annotations

import json
from pathlib import Path

from backpack_editor.grid_model import GridModel

# Current save-file schema version
SAVE_VERSION = 1


def save_grid(grid: GridModel, path: str | Path) -> Path:
    """
    Write the grid's state to a JSON file.

    Parameters
    ----------
    grid : Grid
        The grid to serialise.
    path : str or Path
        Destination file path.  The ``.json`` extension is appended
        automatically if missing.

    Returns
    -------
    Path
        The resolved file path that was written.
    """
    path = Path(path)
    if path.suffix.lower() != ".json":
        path = path.with_suffix(".json")

    payload = {
        "version": SAVE_VERSION,
        "grid": grid.to_dict(),
    }

    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)

    return path


def load_grid(grid: GridModel, path: str | Path) -> None:
    """
    Read a JSON file and restore the grid's state.

    Parameters
    ----------
    grid : Grid
        The grid whose state will be *replaced*.
    path : str or Path
        Source file path.

    Raises
    ------
    FileNotFoundError
        If *path* does not exist.
    ValueError
        If the file version is unsupported or the grid dimensions
        do not match.
    """
    path = Path(path)
    with open(path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)

    version = payload.get("version", 0)
    if version != SAVE_VERSION:
        raise ValueError(
            f"Unsupported save-file version {version} "
            f"(expected {SAVE_VERSION})"
        )

    grid.load_from_dict(payload["grid"])
