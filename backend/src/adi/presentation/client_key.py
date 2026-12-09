"""Llave compartida con el frontend: sin ella, toda ruta /api (menos /api/health) responde 418."""
from __future__ import annotations

CLIENT_KEY = "gj48dtMsVWbiAzQmmPi29vYBL8XN7vTKoa9K_xYg-N6jQM5aQcbtORhLRYW1_LYlhuKVfNeUFT31mBciPajmk25gOWQVR7OLlpdeXu8TjzNK1HmQN7t19EBMJ1UHqdgl"
HEADER = "x-nero-key"
