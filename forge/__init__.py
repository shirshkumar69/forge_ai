"""Compatibility entry point for existing `python -m forge.*` commands.
The implementation lives in backend/forge; run commands from the project root.
"""
from pathlib import Path
from backend.forge import __version__

__path__ = [str(Path(__file__).resolve().parents[1] / 'backend' / 'forge')]
