#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Data validation helpers for item definitions.

Provides pre-save validation so the editor can display actionable
error messages before writing a YAML file.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Sequence

from backpack_editor.item import Item
from backpack_editor.component import component_registry


# =====================================================================
#  Validation result
# =====================================================================

@dataclass
class ValidationError:
    """A single validation failure."""

    field: str
    message: str

    def __str__(self) -> str:
        return f"[{self.field}] {self.message}"


class ValidationResult:
    """
    Collects validation errors for a single item.

    Usage::

        result = validate_item(item)
        if not result.ok:
            for err in result.errors:
                print(err)
    """

    def __init__(self) -> None:
        self.errors: list[ValidationError] = []

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0

    def add(self, field: str, message: str) -> None:
        self.errors.append(ValidationError(field, message))

    def first_message(self) -> str:
        """Return the first error message, or empty string."""
        if self.errors:
            return str(self.errors[0])
        return ""

    def all_messages(self, separator: str = "; ") -> str:
        """Join all error messages into a single string."""
        return separator.join(str(e) for e in self.errors)


# =====================================================================
#  Validators
# =====================================================================

def validate_item(
    item: Item,
    *,
    existing_names: Sequence[str] | None = None,
    original_name: str | None = None,
) -> ValidationResult:
    """
    Validate an Item before saving.

    Parameters
    ----------
    item : Item
        The item to validate.
    existing_names : sequence of str, optional
        Names of all known items (used for duplicate-name check).
        If *None*, the duplicate check is skipped.
    original_name : str, optional
        The item's original name before editing.  If the name hasn't
        changed, it won't be flagged as a duplicate.

    Returns
    -------
    ValidationResult
    """
    result = ValidationResult()

    # --- Name ---
    name = (item.name or "").strip()
    if not name:
        result.add("name", "Name must not be empty")
    elif len(name) < 2:
        result.add("name", "Name must be at least 2 characters")
    elif existing_names is not None:
        lower_names = [n.lower() for n in existing_names]
        if (
            name.lower() in lower_names
            and (original_name is None or name.lower() != original_name.lower())
        ):
            result.add("name", f"Name '{name}' is already in use")

    # --- Shape ---
    offsets = item._base_offsets
    if not offsets:
        result.add("shape", "Shape must have at least one cell")
    elif (0, 0) not in offsets:
        result.add("shape", "Shape must contain the anchor [0, 0]")

    # --- Color ---
    if not (
        isinstance(item.color, (list, tuple))
        and len(item.color) == 3
        and all(isinstance(v, int) and 0 <= v <= 255 for v in item.color)
    ):
        result.add("color", "Color must be [R, G, B] with values 0-255")

    # --- Components ---
    for i, comp in enumerate(item.components):
        if not hasattr(comp, "type_id"):
            result.add("components", f"Component [{i}] has no type_id")

    return result


def validate_item_id(item_id: str) -> ValidationResult:
    """
    Validate an item id string (slug).

    Must be non-empty, lowercase alphanumeric + underscores.
    """
    result = ValidationResult()
    if not item_id:
        result.add("id", "Item id must not be empty")
    elif not re.match(r"^[a-z][a-z0-9_]*$", item_id):
        result.add(
            "id",
            "Item id must start with a letter and contain only "
            "lowercase letters, digits, and underscores",
        )
    return result


def parse_color_string(text: str) -> tuple[int, int, int] | None:
    """
    Parse a color string like "255, 128, 0" or "255 128 0" into
    an (R, G, B) tuple.  Returns *None* on failure.
    """
    text = text.strip().strip("()[]")
    parts = re.split(r"[,\s]+", text)
    if len(parts) != 3:
        return None
    try:
        r, g, b = int(parts[0]), int(parts[1]), int(parts[2])
    except ValueError:
        return None
    if all(0 <= v <= 255 for v in (r, g, b)):
        return (r, g, b)
    return None


def parse_tags_string(text: str) -> set[str]:
    """
    Parse a comma-separated tag string into a set.

    Strips whitespace.  Empty strings are removed.
    """
    raw = [t.strip() for t in text.split(",")]
    return {t for t in raw if t}


def parse_shape_string(text: str) -> list[tuple[int, int]] | None:
    """
    Parse a shape string like "0,0  1,0  2,0  2,1" into a list of
    (row, col) tuples.

    Accepts formats:
    - ``0,0  1,0  2,0``  (space-separated pairs)
    - ``[0,0] [1,0] [2,0]``  (bracket-wrapped pairs)

    Returns *None* on parse failure.
    """
    text = text.strip()
    if not text:
        return None

    # Remove brackets
    text = text.replace("[", "").replace("]", "")

    # Split by two-or-more spaces, or semicolons, to separate pairs
    # But pairs themselves are separated by double-space or semicolons
    # First try: split by  "  " or ";"
    pair_strs = re.split(r"\s{2,}|;", text)
    if len(pair_strs) < 2:
        # Fallback: each pair is "r,c" separated by single space
        pair_strs = text.split()

    offsets: list[tuple[int, int]] = []
    for pair in pair_strs:
        pair = pair.strip()
        if not pair:
            continue
        parts = pair.split(",")
        if len(parts) != 2:
            return None
        try:
            r, c = int(parts[0].strip()), int(parts[1].strip())
        except ValueError:
            return None
        offsets.append((r, c))

    if not offsets:
        return None
    return offsets
