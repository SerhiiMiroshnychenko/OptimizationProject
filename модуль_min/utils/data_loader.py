"""Завантаження даних з CSV для `модуль_min`."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

from models import BillOfMaterials, Component, Product, ProductionLine


@dataclass(frozen=True)
class LoadedData:
    products: List[Product]
    components: List[Component]
    lines: List[ProductionLine]
    bom: Dict[str, BillOfMaterials]
    sales_history: pd.DataFrame


def _require_columns(df: pd.DataFrame, required: List[str], file_name: str) -> None:
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"{file_name}: відсутні колонки: {missing}")


def load_all_from_data_dir(data_dir: str | Path) -> LoadedData:
    data_path = Path(data_dir)

    print(f"[DATA] Завантаження CSV з: {data_path}")

    products_df = pd.read_csv(data_path / "products.csv")
    components_df = pd.read_csv(data_path / "components.csv")
    lines_df = pd.read_csv(data_path / "production_lines.csv")
    line_products_df = pd.read_csv(data_path / "line_products.csv")
    bom_df = pd.read_csv(data_path / "bom.csv")
    sales_df = pd.read_csv(data_path / "sales_history.csv")

    print(
        "[DATA] Розміри таблиць: "
        f"products={len(products_df)}, components={len(components_df)}, lines={len(lines_df)}, "
        f"line_products={len(line_products_df)}, bom={len(bom_df)}, sales_history={len(sales_df)}"
    )

    _require_columns(
        products_df,
        ["id", "name", "volume", "holding_cost", "stockout_penalty"],
        "products.csv",
    )
    _require_columns(
        components_df,
        ["id", "name", "volume", "holding_cost", "procurement_cost", "lead_time"],
        "components.csv",
    )
    _require_columns(lines_df, ["line_id", "name", "capacity_hours"], "production_lines.csv")
    _require_columns(line_products_df, ["line_id", "product_id", "production_time"], "line_products.csv")
    _require_columns(bom_df, ["product_id", "component_id", "quantity"], "bom.csv")
    _require_columns(sales_df, ["date", "product_id", "quantity"], "sales_history.csv")

    products: List[Product] = []
    for row in products_df.to_dict(orient="records"):
        products.append(
            Product(
                id=str(row["id"]),
                name=str(row["name"]),
                volume=float(row["volume"]),
                holding_cost=float(row["holding_cost"]),
                stockout_penalty=float(row["stockout_penalty"]),
                initial_inventory=float(row.get("initial_inventory", 0.0) or 0.0),
            )
        )

    components: List[Component] = []
    for row in components_df.to_dict(orient="records"):
        components.append(
            Component(
                id=str(row["id"]),
                name=str(row["name"]),
                volume=float(row["volume"]),
                holding_cost=float(row["holding_cost"]),
                procurement_cost=float(row["procurement_cost"]),
                lead_time=int(row["lead_time"]),
                initial_inventory=float(row.get("initial_inventory", 0.0) or 0.0),
            )
        )

    lines_by_id: Dict[str, ProductionLine] = {}
    for row in lines_df.to_dict(orient="records"):
        line_id = str(row["line_id"])
        lines_by_id[line_id] = ProductionLine(
            id=line_id,
            name=str(row["name"]),
            capacity_hours=float(row["capacity_hours"]),
        )

    for row in line_products_df.to_dict(orient="records"):
        line_id = str(row["line_id"])
        if line_id not in lines_by_id:
            raise ValueError(f"line_products.csv: невідомий line_id={line_id}")

        product_id = str(row["product_id"])
        prod_time = float(row["production_time"])
        lines_by_id[line_id].production_times_hours_per_unit[product_id] = prod_time

        setup_cost = row.get("setup_cost", None)
        if setup_cost is not None and setup_cost == setup_cost:
            lines_by_id[line_id].setup_costs[product_id] = float(setup_cost)

        min_batch = row.get("min_batch", None)
        if min_batch is not None and min_batch == min_batch:
            lines_by_id[line_id].min_batch_sizes[product_id] = float(min_batch)

    lines = list(lines_by_id.values())

    bom: Dict[str, BillOfMaterials] = {}
    for row in bom_df.to_dict(orient="records"):
        product_id = str(row["product_id"])
        component_id = str(row["component_id"])
        qty = float(row["quantity"])

        if product_id not in bom:
            bom[product_id] = BillOfMaterials(product_id=product_id)

        bom[product_id].add_component(component_id=component_id, quantity=qty)

    loaded = LoadedData(
        products=products,
        components=components,
        lines=lines,
        bom=bom,
        sales_history=sales_df,
    )

    print(
        "[DATA] Завантажено сутності: "
        f"products={len(loaded.products)}, components={len(loaded.components)}, lines={len(loaded.lines)}, "
        f"bom_products={len(loaded.bom)}, sales_rows={len(loaded.sales_history)}"
    )

    return loaded
