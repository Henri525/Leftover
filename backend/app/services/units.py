"""Unit conversion between g/kg, ml/l and piece (FR-22, FR-45)."""

TO_BASE = {"g": ("g", 1.0), "kg": ("g", 1000.0), "ml": ("ml", 1.0), "l": ("ml", 1000.0)}


def to_base(amount: float, unit: str) -> tuple[float, str]:
    """Convert to g or ml. Piece needs an extra conversion (FR-45, open)."""
    base, factor = TO_BASE[unit]
    return amount * factor, base
