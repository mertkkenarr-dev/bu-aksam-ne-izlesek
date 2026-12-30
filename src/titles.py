"""Film names the way people write them."""

import re


def tidy(title: str) -> str:
    """'Godfather, The (1972)' -> 'The Godfather (1972)'"""
    return re.sub(r"^([^(]*), (The|A|An|La|Le|Les|Il|Das|Der|Die|El)\b(.*)$", r"\2 \1\3", title)


def clean_turkish(name: str | None) -> str | None:
    """'Harakiri (film)' and 'Titanik (1997 filmi)' carry a Wikipedia note that is not part of the name."""
    return re.sub(r"\s*\([^)]*film[^)]*\)$", "", name) if name else None
