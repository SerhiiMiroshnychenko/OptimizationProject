"""Розрахунок KPI без заглушок для `модуль_min`."""

from __future__ import annotations

import math
from typing import Dict, List

from models import (
    ForecastDict,
    OptimizationResult,
    ProductionLine,
    Product,
    Component,
)


def calculate_kpis(
    result: OptimizationResult,
    forecasts: ForecastDict,
    products: List[Product],
    components: List[Component],
    lines: List[ProductionLine],
    total_storage_capacity: float,
) -> Dict[str, float]:
    product_by_id = {p.id: p for p in products}
    component_by_id = {c.id: c for c in components}
    line_by_id = {l.id: l for l in lines}

    total_expected_demand = float(sum(f.expected_demand for f in forecasts.values()))
    # Важливо: result.backorders — це СТАН backorder на кінець періоду.
    # Сума станів по періодах не дорівнює «незадоволеному попиту», бо одна й та сама черга
    # буде рахуватись багато разів.
    total_backorder_state_sum = float(sum(b.quantity for b in result.backorders))

    backorder_by_product_period: Dict[tuple[str, int], float] = {}
    for b in result.backorders:
        backorder_by_product_period[(str(b.product_id), int(b.period))] = float(b.quantity)

    planning_horizon = 0
    if forecasts:
        planning_horizon = int(max(int(p) for (_pid, p) in forecasts.keys()))
    if planning_horizon <= 0:
        planning_horizon = int(max([0] + [int(b.period) for b in result.backorders] + [int(p.period) for p in result.production_plans]))
    if planning_horizon <= 0:
        planning_horizon = 1

    # «Новий backorder» як сума приростів BO: max(BO_t - BO_{t-1}, 0)
    total_new_backorder = 0.0
    end_backorder_total = 0.0
    for p in products:
        pid = str(p.id)
        bo_prev = 0.0
        for t in range(1, planning_horizon + 1):
            bo_t = float(backorder_by_product_period.get((pid, t), 0.0))
            if bo_t > bo_prev:
                total_new_backorder += bo_t - bo_prev
            bo_prev = bo_t
        end_backorder_total += bo_prev

    if str(result.status).lower() != "optimal":
        kpis: Dict[str, float] = {}
        kpis["total_expected_demand"] = total_expected_demand
        kpis["total_backorder"] = total_backorder_state_sum
        kpis["total_new_backorder"] = math.nan
        kpis["end_backorder"] = math.nan
        kpis["service_level"] = math.nan
        kpis["fill_rate"] = math.nan
        kpis["capacity_utilization"] = math.nan
        kpis["max_line_utilization"] = math.nan
        kpis["avg_utilization_used_lines"] = math.nan
        kpis["max_storage_used"] = math.nan
        kpis["storage_utilization"] = math.nan
        return kpis

    if total_expected_demand > 0:
        # Пояснення:
        # - service_level/fill_rate логічно рахувати від «нового» дефіциту (скільки попиту не було покрито),
        #   а не від суми станів backlog по періодах.
        fill_rate = max(0.0, 1.0 - (float(total_new_backorder) / float(total_expected_demand)))
        service_level = fill_rate
    else:
        fill_rate = 1.0
        service_level = 1.0

    # Використання потужностей
    capacity_used_by_line_period: Dict[tuple[str, int], float] = {}
    capacity_available_by_line_period: Dict[tuple[str, int], float] = {}

    for line in lines:
        for plan_horizon_period in range(1, 1 + planning_horizon):
            capacity_available_by_line_period[(line.id, plan_horizon_period)] = float(line.capacity_hours)
            capacity_used_by_line_period[(line.id, plan_horizon_period)] = 0.0

    for plan in result.production_plans:
        line = line_by_id.get(plan.line_id)
        if line is None:
            continue
        if plan.product_id not in line.production_times_hours_per_unit:
            continue

        used = float(line.production_times_hours_per_unit[plan.product_id]) * float(plan.quantity)
        key = (plan.line_id, plan.period)
        capacity_used_by_line_period[key] = float(capacity_used_by_line_period.get(key, 0.0)) + used
        capacity_available_by_line_period.setdefault(key, float(line.capacity_hours))

    used_total = float(sum(capacity_used_by_line_period.values()))
    available_total = float(sum(capacity_available_by_line_period.values()))
    capacity_utilization = (used_total / available_total) if available_total > 0 else 0.0

    # Додаткові метрики utilization
    max_line_utilization = 0.0
    used_lines = set([p.line_id for p in result.production_plans])
    used_line_period_pairs = [
        (lid, t)
        for (lid, t), used in capacity_used_by_line_period.items()
        if lid in used_lines and float(capacity_available_by_line_period.get((lid, t), 0.0)) > 0
    ]
    avg_utilization_used_lines = 0.0
    if used_line_period_pairs:
        ratios = []
        for (lid, t) in used_line_period_pairs:
            avail = float(capacity_available_by_line_period.get((lid, t), 0.0))
            used = float(capacity_used_by_line_period.get((lid, t), 0.0))
            r = (used / avail) if avail > 0 else 0.0
            ratios.append(r)
            if r > max_line_utilization:
                max_line_utilization = r
        avg_utilization_used_lines = float(sum(ratios) / len(ratios))

    # Максимальне використання складу (за inventory_states)
    storage_used_by_period: Dict[int, float] = {}
    for inv in result.inventory_states:
        if inv.item_type == "product":
            vol = float(product_by_id[inv.item_id].volume) if inv.item_id in product_by_id else 0.0
        else:
            vol = float(component_by_id[inv.item_id].volume) if inv.item_id in component_by_id else 0.0

        storage_used_by_period[inv.period] = float(storage_used_by_period.get(inv.period, 0.0)) + vol * float(inv.quantity)

    max_storage_used = float(max(storage_used_by_period.values())) if storage_used_by_period else 0.0
    storage_utilization = (max_storage_used / float(total_storage_capacity)) if total_storage_capacity > 0 else 0.0

    kpis: Dict[str, float] = {}

    if result.objective_value is not None:
        kpis["total_cost"] = float(result.objective_value)

    kpis["total_expected_demand"] = total_expected_demand
    kpis["total_backorder"] = total_backorder_state_sum
    kpis["total_new_backorder"] = float(total_new_backorder)
    kpis["end_backorder"] = float(end_backorder_total)
    kpis["service_level"] = float(service_level)
    kpis["fill_rate"] = float(fill_rate)
    kpis["capacity_utilization"] = float(capacity_utilization)
    kpis["max_line_utilization"] = float(max_line_utilization)
    kpis["avg_utilization_used_lines"] = float(avg_utilization_used_lines)
    kpis["max_storage_used"] = float(max_storage_used)
    kpis["storage_utilization"] = float(storage_utilization)

    return kpis
