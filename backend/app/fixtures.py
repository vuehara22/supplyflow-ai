"""Reproducible industrial supply chain fixture, with a fixed analysis date."""

from datetime import date, timedelta
from random import Random

AS_OF = date(2026, 1, 1)
SEED = 731
PRIMARY_SKU = "SF-1047"


def make_fixtures() -> dict:
    rng = Random(SEED)
    names = [
        "Ridgepoint Metals", "Atlas Creek Components", "Clearfork Industrial",
        "Blue Mesa Supply", "Stonegate Precision", "Westline Express",
        "Alder Foundry", "Juniper Machine Works", "Sable Electric",
        "Prairie Forge", "Mariner Automation", "Cedarbrook Polymers",
        "Bristlecone Bearings", "Timber Basin Metals", "Cobalt Ridge Tools",
        "Northmere Circuits", "Blackwater Fittings", "Summit Sintering",
        "Solstice Fabrication", "Osprey Thermals", "Rosewood Ceramics",
        "Kingswell Hydraulics", "Granite Peak Gaskets", "Plainside Controls",
        "Hemlock Process", "Sandbar Fasteners", "Redtail Seals",
        "Kestrel Packaging", "Union Flats Castings", "Flintvale Plastics",
        "Cottonwood Distribution", "Bayshore Components", "Ashford Coatings",
        "Ironside Wire", "Silver Run Drives", "Meadowlark Assembly",
        "Frontier Resonance", "Copper Grove Motion", "Aspenfield Supply",
        "Hearthline Industrial",
    ]
    suppliers = [
        {
            "id": f"SUP-{index:02}", "name": name, "approved": index != 5 and index % 13 != 0,
            "on_time": round(rng.uniform(0.79, 0.99), 3),
            "quality": round(rng.uniform(0.94, 0.999), 3),
            "payment_terms": rng.choice([15, 30, 45, 60]),
        }
        for index, name in enumerate(names, 1)
    ]
    for row, metrics in zip(suppliers, [(0.96, 0.996, 30), (0.985, 0.992, 45), (0.947, 0.988, 30),
                                        (0.61, 0.945, 30), (0.97, 0.993, 45), (0.98, 0.99, 15)]):
        row["on_time"], row["quality"], row["payment_terms"] = metrics

    facilities = [
        {"id": "FAC-01", "name": "Cleveland Assembly", "city": "Cleveland, OH"},
        {"id": "FAC-02", "name": "Tulsa Manufacturing", "city": "Tulsa, OK"},
    ]
    warehouses = [
        {"id": "WH-01", "name": "Cleveland Central", "facility": "FAC-01"},
        {"id": "WH-02", "name": "Tulsa Distribution", "facility": "FAC-02"},
        {"id": "WH-03", "name": "Cleveland Reserve", "facility": "FAC-01"},
    ]
    categories = ["Bearings", "Fasteners", "Electrical", "Hydraulics", "Fabrication", "Seals"]
    inventory = []
    demand = []
    production = []
    bill_of_materials = []
    movements = []
    catalog = []
    for index in range(100):
        sku = f"SF-{1001 + index}"
        name = "Drive-shaft bearing assembly" if sku == PRIMARY_SKU else f"{categories[index % 6]} component {index + 1:03}"
        target = 13 if sku == PRIMARY_SKU else rng.randint(0, 42)
        warehouse = warehouses[index % 3]
        if sku == PRIMARY_SKU:
            warehouse = warehouses[0]
        unit_cost = 19.40 if sku == PRIMARY_SKU else round(rng.uniform(2, 140), 2)
        stock = 106 if sku == PRIMARY_SKU else target * rng.randint(5, 108)
        if index == 0:
            stock = 9000
        if index == 1:
            stock = 4
        inventory.append({
            "sku": sku, "name": name, "category": categories[index % 6], "warehouse": warehouse["id"],
            "facility": warehouse["facility"], "on_hand": stock, "unit_cost": unit_cost,
            "annual_usage_units": 0, "daily_reference_demand": target,
        })
        for day in range(365):
            weekday = (AS_OF - timedelta(days=365 - day)).weekday()
            season = 1.22 if weekday < 5 else 0.53
            trend = 1 + (day - 365) / 1300 if sku == PRIMARY_SKU else 1
            units = max(0, round(rng.gauss(target * season * trend, target / 5)))
            day_date = AS_OF - timedelta(days=365 - day)
            demand.append({"sku": sku, "date": day_date.isoformat(), "quantity": units})
            inventory[-1]["annual_usage_units"] += units
            if day % 30 == 0:
                movements.append({
                    "id": f"MOV-{index:03}-{day:03}", "sku": sku, "warehouse": warehouse["id"],
                    "date": day_date.isoformat(), "quantity": -units, "kind": "production_issue",
                })
                movements.append({
                    "id": f"REC-{index:03}-{day:03}", "sku": sku, "warehouse": warehouse["id"],
                    "date": day_date.isoformat(), "quantity": units * 4, "kind": "receipt",
                })
        product = f"ASM-{301 + index // 2}"
        required = 150 if sku == PRIMARY_SKU else target * rng.randint(2, 14)
        production.append({
            "id": f"WO-{2010 + index}", "facility": warehouse["facility"], "sku": sku,
            "quantity": required, "due_at": (AS_OF + timedelta(days=7 if sku == PRIMARY_SKU else 10)).isoformat(),
            "product": product,
        })
        bill_of_materials.append({"product": product, "sku": sku, "quantity_per_assembly": 2 if sku == PRIMARY_SKU else 1})
        if sku == PRIMARY_SKU:
            offers = [
                (1, 20.75, 0.75, 18, 350, 50, 0.82, False),
                (2, 21.50, 1.50, 4, 210, 40, 0.10, False),
                (3, 19.10, 1.90, 5, 180, 60, 0.05, False),
                (4, 14.25, 2.00, 6, 300, 100, 0.02, False),
                (5, 18.25, 0.75, 3, 180, 50, 0.01, False),
                (6, 22.75, 1.25, 2, 250, 25, 0.00, True),
            ]
        else:
            count = 1 if index % 19 == 0 else 3
            members = rng.sample(range(1, len(names) + 1), count)
            offers = [
                (
                    member, round(unit_cost * rng.uniform(0.9, 1.15), 2), rng.choice([0.45, 1.15, 2.15]),
                    rng.randint(3, 22), rng.randint(100, 800), rng.choice([10, 25, 50, 100]), 1 / count, False,
                )
                for member in members
            ]
        for member, price, shipping, lead, cap, minimum, concentration, emergency in offers:
            catalog.append({
                "supplier_id": f"SUP-{member:02}", "sku": sku, "unit_price": price, "transport_cost": shipping,
                "lead_time": lead, "capacity": cap, "moq": minimum, "concentration": concentration,
                "emergency": emergency,
            })

    orders = []
    for index in range(240):
        item = inventory[rng.randrange(len(inventory))]
        supplier = rng.choice([row for row in catalog if row["sku"] == item["sku"]])
        opened = index >= 208
        ordered = AS_OF - timedelta(days=rng.randint(2, 20) if opened else rng.randint(32, 365))
        expected = AS_OF + timedelta(days=rng.randint(1, 24)) if opened else ordered + timedelta(days=supplier["lead_time"])
        on_time = rng.random() < suppliers[int(supplier["supplier_id"].split("-")[1]) - 1]["on_time"]
        received = None if opened else expected + timedelta(days=rng.randint(1, 8) if not on_time else 0)
        orders.append({
            "id": f"PO-{10001 + index}", "supplier_id": supplier["supplier_id"], "sku": item["sku"],
            "quantity": rng.randint(30, 450), "unit_cost": supplier["unit_price"], "warehouse": item["warehouse"],
            "ordered_at": ordered.isoformat(), "expected_at": expected.isoformat(),
            "received_at": received.isoformat() if received else None, "status": "Open" if opened else "Received",
            "on_time": on_time if received else None, "emergency": index % 13 == 0,
        })
    orders.append({
        "id": "PO-10241", "supplier_id": "SUP-01", "sku": PRIMARY_SKU, "quantity": 250, "unit_cost": 20.75,
        "warehouse": "WH-01", "ordered_at": "2025-12-19", "expected_at": "2026-01-03",
        "revised_at": "2026-01-19", "received_at": None, "status": "Delayed", "on_time": None, "emergency": False,
    })
    performance = [
        {"supplier_id": row["id"], "on_time": row["on_time"], "quality": row["quality"], "sample_orders": 120}
        for row in suppliers
    ]
    return {
        "suppliers": suppliers, "inventory": inventory, "warehouses": warehouses, "facilities": facilities,
        "purchase_orders": orders, "demand_history": demand, "supplier_products": catalog,
        "supplier_performance": performance, "production_requirements": production,
        "inventory_movements": movements, "bill_of_materials": bill_of_materials,
        "policies": {
            "approval_threshold": 5000, "concentration_limit": 0.75, "min_on_time": 0.8,
            "min_quality": 0.96, "carrying_rate": 0.24,
        },
    }
