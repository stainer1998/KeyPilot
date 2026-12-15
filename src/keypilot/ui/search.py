"""Normalización de texto para búsquedas: sin mayúsculas ni tildes ("calcu" → "Calculadora")."""

from __future__ import annotations

import unicodedata


def fold(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in nfkd if not unicodedata.combining(c))
