"""Punto de entrada: `uvicorn main:app --port 8000` desde /backend.

La aplicación real vive en src/adi (clean architecture); este shim solo
ajusta el PYTHONPATH y expone la app creada por presentation.app.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from adi.presentation.app import create_app  # noqa: E402

app = create_app()
