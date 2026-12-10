"""Small, reusable validation helpers used by the domain classes."""

from __future__ import annotations

from enum import Enum
from typing import TypeVar

from foodbridge.domain.exceptions import ValidationError

E = TypeVar("E", bound=Enum)


def clean_text(
    value: object,
    *,
    field: str,
    label: str,
    max_length: int,
    min_length: int = 0,
) -> str:
    """Collapse whitespace and enforce length limits.

    ``min_length=0`` means the text is optional (an empty string is accepted).
    """
    text = " ".join(str(value if value is not None else "").split())
    if min_length and len(text) < min_length:
        if not text:
            raise ValidationError(f"{label} is required.", field=field)
        raise ValidationError(
            f"{label} must be at least {min_length} characters long.", field=field
        )
    if len(text) > max_length:
        raise ValidationError(f"{label} must be at most {max_length} characters long.", field=field)
    return text


def clean_multiline(value: object, *, field: str, label: str, max_length: int) -> str:
    """Like :func:`clean_text` but keeps line breaks (for descriptions and notes)."""
    lines = [
        " ".join(line.split()) for line in str(value if value is not None else "").splitlines()
    ]
    text = "\n".join(lines).strip()
    if len(text) > max_length:
        raise ValidationError(f"{label} must be at most {max_length} characters long.", field=field)
    return text


def coerce_enum(enum_cls: type[E], value: object, *, field: str, label: str) -> E:
    """Convert ``value`` (a member or its string value) into a member of ``enum_cls``."""
    if isinstance(value, enum_cls):
        return value
    try:
        return enum_cls(value)
    except ValueError:
        allowed = ", ".join(str(member.value) for member in enum_cls)
        raise ValidationError(f"Choose a valid {label} ({allowed}).", field=field) from None
