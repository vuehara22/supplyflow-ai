"""Server-side procurement policy settings."""

import os
from decimal import Decimal, InvalidOperation

DEFAULT_APPROVAL_THRESHOLD = 5000


def approval_threshold() -> float:
    """Return the configured high-value threshold in USD."""
    raw = os.getenv("SUPPLYFLOW_APPROVAL_THRESHOLD", str(DEFAULT_APPROVAL_THRESHOLD))
    message = "SUPPLYFLOW_APPROVAL_THRESHOLD must be a dollar amount between 1 and 10,000,000 with up to two decimal places."
    try:
        value = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(message) from exc
    if not value.is_finite() or not 1 <= value <= 10_000_000 or value != value.quantize(Decimal("0.01")):
        raise ValueError(message)
    return float(value)
