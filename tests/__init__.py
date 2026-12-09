"""Meridian application tests: ``python3 -m unittest discover -s tests -t .``

They need no network and no real credentials: providers are simulated by
tests/fakes.py. The package is imported from src/ without installation.
"""

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent.parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
