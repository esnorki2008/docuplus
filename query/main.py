"""Shim de arranque: `uvicorn main:app`."""

import asyncio
import logging
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

# psycopg async no funciona con el ProactorEventLoop de Windows (solo desarrollo local).
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper())

from query_mcp.presentation.app import create_app  # noqa: E402

app = create_app()
