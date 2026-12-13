#!/usr/bin/env python3
"""Entrypoint for flclash_ctl CLI."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flclash_ctl.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
