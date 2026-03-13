#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from setuptools import setup  # pylint: disable=import-error
from setuptools import find_packages

setup(name="backpack-editor",
		version="0.1.0",
		description="Backpack Battles style grid editor",
		packages=find_packages(exclude=["cmd", "cmd.*", "build", "build.*", "test", "test.*"]),
		install_requires=[
			"pygame>=2.5",
			"pygame_gui>=0.6",
			"pyyaml>=6.0",
		],
		entry_points={
			"console_scripts": [
				"backpack-editor=backpack_editor.main:main",
			],
		},
		classifiers=[
				"Development Status :: 3 - Alpha",
				"Intended Audience :: Developers",
				"Operating System :: POSIX",
				"Programming Language :: Python :: 3.12.3",
		],
		)

# vim: tabstop=4 shiftwidth=4
