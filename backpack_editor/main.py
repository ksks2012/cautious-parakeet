#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Entry point for the backpack grid editor.

Usage:
    python -m backpack_editor.main
    # or, after `pip install .`:
    backpack-editor
"""

from backpack_editor.editor import Editor


def main() -> None:
    editor = Editor()
    editor.run()


if __name__ == "__main__":
    main()
