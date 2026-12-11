#!/usr/bin/env python3
"""
Render cross-model evaluation matrix from eval results.

Wrapper that delegates to the package implementation in src/torvalds_skill/report/cross_main.
"""

import sys
from pathlib import Path

# Add src to path for package imports
_SRC = Path(__file__).resolve().parent.parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from torvalds_skill.report.cross_main import main  # noqa: E402

if __name__ == "__main__":
    main()
