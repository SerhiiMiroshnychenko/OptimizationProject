"""Експорт результатів оптимізації у CSV/JSON."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

import pandas as pd

from models import OptimizationResult


def export_results(result: OptimizationResult, output_dir: str | Path) -> None:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    if result.production_plans:
        pd.DataFrame([
            {
                "product_id": p.product_id,
                "line_id": p.line_id,
                "period": p.period,
                "quantity": p.quantity,
                "setup_required": p.setup_required,
            }
            for p in result.production_plans
        ]).to_csv(out / "production_plans.csv", index=False)

    if result.procurement_plans:
        pd.DataFrame([
            {
                "component_id": p.component_id,
                "period": p.period,
                "quantity": p.quantity,
            }
            for p in result.procurement_plans
        ]).to_csv(out / "procurement_plans.csv", index=False)

    if result.inventory_states:
        pd.DataFrame([
            {
                "item_id": i.item_id,
                "item_type": i.item_type,
                "period": i.period,
                "quantity": i.quantity,
            }
            for i in result.inventory_states
        ]).to_csv(out / "inventory_levels.csv", index=False)

    if result.backorders:
        pd.DataFrame([
            {
                "product_id": b.product_id,
                "period": b.period,
                "quantity": b.quantity,
            }
            for b in result.backorders
        ]).to_csv(out / "backorders.csv", index=False)

    (out / "kpis.json").write_text(json.dumps(result.kpis, ensure_ascii=False, indent=2), encoding="utf-8")
