#!/usr/bin/env python3
"""Entry point for the Publisher desktop GUI (Module B)."""

from __future__ import annotations

import sys
from pathlib import Path

if not __package__ and not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from publisher.ui.main_window import run_gui

if __name__ == "__main__":
    raise SystemExit(run_gui())
