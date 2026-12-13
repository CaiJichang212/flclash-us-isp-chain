#!/usr/bin/env python3
"""Backward-compatible wrapper for FlClash US ISP override validation & live checks.

Delegates `dry-run` and `verify-live` to `flclash_ctl.cli` while preserving v1.0/v1.1 CLI flags.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flclash_ctl.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
