"""Queue-friendly pytest entry point for v1.4 (inherited v1.3 invariants + v1.4 additions)."""
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent

if __name__ == "__main__":  # required: tests spawn ProcessPoolExecutor workers on Windows
    sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", str(TESTS / "test_v13_invariants.py"), str(TESTS / "test_v14_additions.py")]))
