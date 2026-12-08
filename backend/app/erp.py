"""Read-only ERP provider contracts for the synthetic demo."""

from collections.abc import Mapping, Sequence
from copy import deepcopy
from typing import Any, Literal, Protocol

Resource = Literal[
    "inventory",
    "demand_history",
    "supplier_products",
    "supplier_performance",
    "purchase_orders",
    "production_requirements",
]


class ERPProvider(Protocol):
    def read(
        self, resource: Resource, filters: Mapping[str, tuple[str, ...]], limit: int
    ) -> Sequence[dict[str, Any]]: ...


class SyntheticERPAdapter:
    """Expose normalized fixture records without writable ERP credentials."""

    def read(
        self, resource: Resource, filters: Mapping[str, tuple[str, ...]], limit: int
    ) -> list[dict[str, Any]]:
        from app.engine import DATA

        rows = [
            row
            for row in DATA[resource]
            if all(
                str(row.get(field, "")).casefold() in values
                for field, values in filters.items()
            )
        ]
        return deepcopy(rows[:limit])
