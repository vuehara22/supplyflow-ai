"""Normalized read-only operational snapshot for the synthetic ERP adapter."""
from sqlalchemy import (
    Boolean,
    Column,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Table,
    func,
    insert,
    select,
)

from .fixtures import make_fixtures
from .store import Base


def identifier(name="id", reference=None, *, primary=False):
    keys = [ForeignKey(reference)] if reference else []
    return Column(name, String(40), *keys, primary_key=primary, nullable=False)


def table(name, *columns):
    return Table(name, Base.metadata, *columns)


facilities = table("facilities", identifier(primary=True), Column("name", String(100)), Column("city", String(80)))
warehouses = table(
    "warehouses", identifier(primary=True), Column("name", String(100)),
    identifier("facility", "facilities.id"),
)
suppliers = table(
    "suppliers", identifier(primary=True), Column("name", String(100)), Column("approved", Boolean),
    Column("payment_terms", Integer),
)
items = table(
    "inventory_items", identifier("sku", primary=True), Column("name", String(100)),
    Column("category", String(40)), identifier("warehouse", "warehouses.id"),
    identifier("facility", "facilities.id"), Column("on_hand", Integer),
    Column("unit_cost", Numeric(12, 2)), Column("annual_usage_units", Integer),
    Column("daily_reference_demand", Integer),
)
supplier_products = table(
    "supplier_products", identifier("supplier_id", "suppliers.id", primary=True),
    identifier("sku", "inventory_items.sku", primary=True), Column("unit_price", Numeric(12, 2)),
    Column("transport_cost", Numeric(12, 2)), Column("lead_time", Integer),
    Column("capacity", Integer), Column("moq", Integer), Column("concentration", Float),
    Column("emergency", Boolean),
)
supplier_performance = table(
    "supplier_performance", identifier("supplier_id", "suppliers.id", primary=True),
    Column("on_time", Float), Column("quality", Float), Column("sample_orders", Integer),
)
demand = table(
    "demand_history", identifier("sku", "inventory_items.sku", primary=True),
    Column("date", String(10), primary_key=True), Column("quantity", Integer),
)
movements = table(
    "inventory_movements", identifier(primary=True), identifier("sku", "inventory_items.sku"),
    identifier("warehouse", "warehouses.id"), Column("date", String(10)),
    Column("quantity", Integer), Column("kind", String(30)),
)
production = table(
    "production_requirements", identifier(primary=True), identifier("facility", "facilities.id"),
    identifier("sku", "inventory_items.sku"), Column("quantity", Integer),
    Column("due_at", String(10)), Column("product", String(40)),
)
materials = table(
    "bill_of_materials", identifier("product", primary=True),
    identifier("sku", "inventory_items.sku", primary=True), Column("quantity_per_assembly", Integer),
)
orders = table(
    "purchase_orders", identifier(primary=True), identifier("supplier_id", "suppliers.id"),
    identifier("warehouse", "warehouses.id"), Column("ordered_at", String(10)),
    Column("expected_at", String(10)), Column("revised_at", String(10)),
    Column("received_at", String(10)), Column("status", String(30)),
    Column("on_time", Boolean), Column("emergency", Boolean),
)
lines = table(
    "purchase_order_items", identifier("id", "purchase_orders.id", primary=True),
    identifier("sku", "inventory_items.sku"), Column("quantity", Integer),
    Column("unit_cost", Numeric(12, 2)),
)
procurement_policies = table(
    "procurement_policies", identifier(primary=True), Column("source", String(80)),
    Column("excerpt", String(1000)),
)
SNAPSHOT = (
    ("facilities", facilities), ("warehouses", warehouses), ("suppliers", suppliers),
    ("inventory", items), ("supplier_products", supplier_products),
    ("supplier_performance", supplier_performance), ("demand_history", demand),
    ("inventory_movements", movements), ("production_requirements", production),
    ("bill_of_materials", materials), ("purchase_orders", orders), ("purchase_orders", lines),
)


def seed_snapshot(connection, policies):
    if connection.scalar(select(func.count()).select_from(facilities)):
        return
    data = make_fixtures()
    for key, entity in SNAPSHOT:
        rows = [{column.name: row.get(column.name) for column in entity.columns} for row in data[key]]
        for index in range(0, len(rows), 1000):
            connection.execute(insert(entity), rows[index:index + 1000])
    connection.execute(insert(procurement_policies), [
        {"id": f"{source.split()[0]}-{index + 1}", "source": source, "excerpt": text}
        for source, excerpts in policies.items()
        for index, text in enumerate(excerpts)
    ])
