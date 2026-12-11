"""Entrada da Vercel: expõe o FastAPI do backend como função Python em /api."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend" / "src"))

from monitor.main import app  # noqa: E402

__all__ = ["app"]
