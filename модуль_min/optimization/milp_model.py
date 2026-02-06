"""MILP модель для оптимізації виробництва та запасів (PuLP).

Модель враховує:
- баланс готової продукції з backorder
- BOM/MRP баланс компонентів
- обмеження потужностей ліній
- обмеження місткості складу
- setup/changeover витрати
- мінімальні партії
- мінімальні запаси готової продукції через safety stock
"""

from __future__ import annotations

import time
from typing import Dict, List, Tuple

import pulp

from models import (
    BillOfMaterials,
    Component,
    DemandForecast,
    ForecastDict,
    OptimizationResult,
    ProcurementPlan,
    ProductionLine,
    ProductionPlan,
    Product,
    SolverConfig,
    SystemConstraints,
    BackorderState,
    InventoryState,
)


class ProductionInventoryOptimizer:
    def __init__(
        self,
        products: List[Product],
        components: List[Component],
        production_lines: List[ProductionLine],
        bom: Dict[str, BillOfMaterials],
        constraints: SystemConstraints,
        solver_config: SolverConfig,
    ) -> None:
        self.products = {p.id: p for p in products}
        self.components = {c.id: c for c in components}
        self.lines = {l.id: l for l in production_lines}
        self.bom = bom
        self.constraints = constraints
        self.solver_config = solver_config

        self.product_ids = list(self.products.keys())
        self.component_ids = list(self.components.keys())
        self.line_ids = list(self.lines.keys())
        self.periods = list(range(1, constraints.planning_horizon + 1))

        self.model: pulp.LpProblem | None = None

        self.vars_production: Dict[Tuple[str, str, int], pulp.LpVariable] = {}
        self.vars_procurement: Dict[Tuple[str, int], pulp.LpVariable] = {}
        self.vars_inventory_products: Dict[Tuple[str, int], pulp.LpVariable] = {}
        self.vars_inventory_components: Dict[Tuple[str, int], pulp.LpVariable] = {}
        self.vars_backorder: Dict[Tuple[str, int], pulp.LpVariable] = {}
        self.vars_setup: Dict[Tuple[str, str, int], pulp.LpVariable] = {}
        self.vars_changeover: Dict[Tuple[str, str, int], pulp.LpVariable] = {}

        self._last_demand_forecasts: ForecastDict | None = None

    def build_model(self, demand_forecasts: ForecastDict) -> pulp.LpProblem:
        self._last_demand_forecasts = demand_forecasts
        print(
            "[MILP] build_model: старт "
            f"products={len(self.product_ids)}, components={len(self.component_ids)}, lines={len(self.line_ids)}, "
            f"periods={len(self.periods)}"
        )
        self.model = pulp.LpProblem("Production_Inventory_Optimization", pulp.LpMinimize)

        self._create_variables()
        print(
            "[MILP] Після створення змінних (внутрішні словники): "
            f"production={len(self.vars_production)}, procurement={len(self.vars_procurement)}, "
            f"inv_products={len(self.vars_inventory_products)}, inv_components={len(self.vars_inventory_components)}, "
            f"backorder={len(self.vars_backorder)}, setup={len(self.vars_setup)}, changeover={len(self.vars_changeover)}"
        )
        self._create_objective_function(demand_forecasts)

        self._create_product_balance_constraints(demand_forecasts)
        self._create_component_balance_constraints()
        self._create_capacity_constraints()
        self._create_storage_constraints()
        self._create_setup_constraints()
        self._create_safety_stock_constraints(demand_forecasts)

        if self.model is not None:
            print(
                "[MILP] build_model: готово "
                f"vars={len(self.model.variables())}, constraints={len(self.model.constraints)}"
            )

        self._print_pre_solve_diagnostics(demand_forecasts)

        return self.model

    def _print_pre_solve_diagnostics(self, demand_forecasts: ForecastDict) -> None:
        """Діагностика, яка не потребує розв'язку solver (корисна при infeasible)."""

        try:
            # ---------- параметри моделі (пояснювальна статистика) ----------
            # Цей блок показує, які числові коефіцієнти/параметри підставляються в модель,
            # щоб було видно, що саме може домінувати (штрафи, закупівля, утримання, SS тощо).
            prod_penalties = [float(self.products[pid].stockout_penalty) for pid in self.product_ids]
            prod_holding = [float(self.products[pid].holding_cost) for pid in self.product_ids]
            prod_initial = [float(self.products[pid].initial_inventory) for pid in self.product_ids]
            prod_volumes = [float(self.products[pid].volume) for pid in self.product_ids]

            comp_proc_costs = [float(self.components[cid].procurement_cost) for cid in self.component_ids]
            comp_holding = [float(self.components[cid].holding_cost) for cid in self.component_ids]
            comp_initial = [float(self.components[cid].initial_inventory) for cid in self.component_ids]
            comp_volumes = [float(self.components[cid].volume) for cid in self.component_ids]

            total_init_prod_vol = float(
                sum(float(self.products[pid].initial_inventory) * float(self.products[pid].volume) for pid in self.product_ids)
            )
            total_init_comp_vol = float(
                sum(float(self.components[cid].initial_inventory) * float(self.components[cid].volume) for cid in self.component_ids)
            )

            print(
                "[MILP][DIAG][PRE] Параметри: "
                f"service_level_target={float(self.constraints.service_level_target):.4f}, "
                f"planning_horizon={int(self.constraints.planning_horizon)}, "
                f"storage_capacity={float(self.constraints.total_storage_capacity):,.2f}"
            )
            if prod_penalties:
                print(
                    "[MILP][DIAG][PRE] Продукти: "
                    f"count={len(self.product_ids)}, "
                    f"stockout_penalty[min/avg/max]=({min(prod_penalties):.2f}/{(sum(prod_penalties)/len(prod_penalties)):.2f}/{max(prod_penalties):.2f}), "
                    f"holding_cost[min/avg/max]=({min(prod_holding):.2f}/{(sum(prod_holding)/len(prod_holding)):.2f}/{max(prod_holding):.2f}), "
                    f"initial_inventory[min/avg/max]=({min(prod_initial):.2f}/{(sum(prod_initial)/len(prod_initial)):.2f}/{max(prod_initial):.2f}), "
                    f"volume[min/avg/max]=({min(prod_volumes):.2f}/{(sum(prod_volumes)/len(prod_volumes)):.2f}/{max(prod_volumes):.2f}), "
                    f"initial_volume_total={total_init_prod_vol:,.2f}"
                )
            if comp_proc_costs:
                print(
                    "[MILP][DIAG][PRE] Компоненти: "
                    f"count={len(self.component_ids)}, "
                    f"procurement_cost[min/avg/max]=({min(comp_proc_costs):.2f}/{(sum(comp_proc_costs)/len(comp_proc_costs)):.2f}/{max(comp_proc_costs):.2f}), "
                    f"holding_cost[min/avg/max]=({min(comp_holding):.2f}/{(sum(comp_holding)/len(comp_holding)):.2f}/{max(comp_holding):.2f}), "
                    f"initial_inventory[min/avg/max]=({min(comp_initial):.2f}/{(sum(comp_initial)/len(comp_initial)):.2f}/{max(comp_initial):.2f}), "
                    f"volume[min/avg/max]=({min(comp_volumes):.2f}/{(sum(comp_volumes)/len(comp_volumes)):.2f}/{max(comp_volumes):.2f}), "
                    f"initial_volume_total={total_init_comp_vol:,.2f}"
                )

            total_line_capacity_per_period = float(sum(float(self.lines[lid].capacity_hours) for lid in self.line_ids))
            print(
                "[MILP][DIAG][PRE] Лінії: "
                f"count={len(self.line_ids)}, capacity_per_period_total={total_line_capacity_per_period:,.2f}, "
                f"max_setups_per_horizon={len(self.line_ids) * len(self.periods)} (<= 1 продукт/лінія/період)"
            )

            # Сумісності: скільки ліній може виробляти кожен продукт (щоб бачити вузькі продукти).
            compat_counts: List[int] = []
            compat_examples: List[str] = []
            for pid in self.product_ids:
                c = int(sum(1 for lid in self.line_ids if self.lines[lid].can_produce(pid)))
                compat_counts.append(c)
                if len(compat_examples) < 10:
                    compat_examples.append(f"{pid}:{c}")
            if compat_counts:
                print(
                    "[MILP][DIAG][PRE] Сумісності line_products: "
                    f"lines_per_product[min/avg/max]=({min(compat_counts)}/{(sum(compat_counts)/len(compat_counts)):.2f}/{max(compat_counts)}), "
                    f"examples=[{', '.join(compat_examples)}]"
                )

            # ---------- not_producible ----------
            not_producible: List[str] = []
            for product_id in self.product_ids:
                if not any(self.lines[line_id].can_produce(product_id) for line_id in self.line_ids):
                    not_producible.append(product_id)

            if not_producible:
                sample = ", ".join(not_producible[:10])
                print(
                    "[MILP][DIAG][PRE] not_producible: "
                    f"count={len(not_producible)}, sample=[{sample}]"
                )
            else:
                print("[MILP][DIAG][PRE] not_producible: count=0")

            # ---------- safety stock vs initial (критичний випадок infeasible) ----------
            service_level = float(self.constraints.service_level_target)
            infeasible_by_ss = 0
            infeasible_examples: List[str] = []

            for product_id in not_producible:
                initial_inv = float(self.products[product_id].initial_inventory)
                max_ss = 0.0
                for t in self.periods:
                    fc = demand_forecasts.get((product_id, t))
                    if not fc:
                        continue
                    ss = float(fc.get_safety_stock(service_level=service_level, lead_time=1))
                    if ss > max_ss:
                        max_ss = ss

                # Якщо продукт не виробляється жодною лінією і при цьому потрібен SS > initial,
                # то модель стає infeasible незалежно від місткості складу.
                if max_ss > initial_inv + 1e-9:
                    infeasible_by_ss += 1
                    if len(infeasible_examples) < 10:
                        infeasible_examples.append(
                            f"{product_id}(initial={initial_inv:.2f}, max_ss={max_ss:.2f})"
                        )

            if infeasible_by_ss > 0:
                print(
                    "[MILP][DIAG][PRE] Критично: знайдено not_producible продукти з вимогою safety_stock > initial_inventory. "
                    f"count={infeasible_by_ss}, examples=[{', '.join(infeasible_examples)}]"
                )
            else:
                print(
                    "[MILP][DIAG][PRE] Перевірка SS для not_producible: ок (немає випадків safety_stock > initial_inventory)"
                )

            # ---------- safety stock: нижні межі для складу/виробництва ----------
            total_ss_units = 0.0
            total_ss_volume = 0.0
            ss_examples: List[str] = []

            total_required_prod_units_lb = 0.0
            total_required_prod_hours_lb = 0.0
            prod_lb_examples: List[str] = []

            for product_id in self.product_ids:
                initial_inv = float(self.products[product_id].initial_inventory)
                volume = float(self.products[product_id].volume)

                max_ss = 0.0
                for t in self.periods:
                    fc = demand_forecasts.get((product_id, t))
                    if not fc:
                        continue
                    ss = float(fc.get_safety_stock(service_level=service_level, lead_time=1))
                    if ss > max_ss:
                        max_ss = ss

                total_ss_units += max_ss
                total_ss_volume += max_ss * volume

                if max_ss > 0 and len(ss_examples) < 10:
                    ss_examples.append(f"{product_id}(max_ss={max_ss:.2f}, vol={volume:.2f})")

                required_prod_units = max(0.0, max_ss - initial_inv)
                if required_prod_units <= 0:
                    continue

                min_time = None
                for line_id in self.line_ids:
                    if not self.lines[line_id].can_produce(product_id):
                        continue
                    pt = float(self.lines[line_id].production_time(product_id))
                    if min_time is None or pt < min_time:
                        min_time = pt

                if min_time is None:
                    continue

                total_required_prod_units_lb += required_prod_units
                total_required_prod_hours_lb += required_prod_units * min_time
                if len(prod_lb_examples) < 10:
                    prod_lb_examples.append(
                        f"{product_id}(need={required_prod_units:.2f}, min_pt={min_time:.2f}h/u)"
                    )

            storage_capacity = float(self.constraints.total_storage_capacity)
            if storage_capacity > 0:
                print(
                    "[MILP][DIAG][PRE] Safety stock (LB): "
                    f"total_max_ss_units={total_ss_units:.2f}, total_max_ss_volume={total_ss_volume:.2f}, "
                    f"storage_capacity={storage_capacity:.2f}, ratio={total_ss_volume/storage_capacity:.4f}, "
                    f"examples=[{', '.join(ss_examples)}]"
                )
            else:
                print(
                    "[MILP][DIAG][PRE] Safety stock (LB): "
                    f"total_max_ss_units={total_ss_units:.2f}, total_max_ss_volume={total_ss_volume:.2f}, "
                    f"storage_capacity={storage_capacity:.2f}, examples=[{', '.join(ss_examples)}]"
                )

            total_capacity_per_period = sum(float(self.lines[lid].capacity_hours) for lid in self.line_ids)
            total_capacity_horizon = total_capacity_per_period * float(len(self.periods))
            if total_capacity_horizon > 0:
                print(
                    "[MILP][DIAG][PRE] Safety stock -> production (LB): "
                    f"required_units_lb={total_required_prod_units_lb:.2f}, required_hours_lb={total_required_prod_hours_lb:.2f}, "
                    f"capacity_horizon={total_capacity_horizon:.2f}, ratio={total_required_prod_hours_lb/total_capacity_horizon:.4f}, "
                    f"examples=[{', '.join(prod_lb_examples)}]"
                )
            else:
                print(
                    "[MILP][DIAG][PRE] Safety stock -> production (LB): "
                    f"required_units_lb={total_required_prod_units_lb:.2f}, required_hours_lb={total_required_prod_hours_lb:.2f}, "
                    f"capacity_horizon={total_capacity_horizon:.2f}, examples=[{', '.join(prod_lb_examples)}]"
                )

            # ---------- груба оцінка потужностей (нижня межа) ----------
            total_capacity_per_period = sum(float(self.lines[lid].capacity_hours) for lid in self.line_ids)
            worst_ratio = 0.0
            worst_t = None

            for t in self.periods:
                required_hours_lb = 0.0
                for product_id in self.product_ids:
                    fc = demand_forecasts.get((product_id, t))
                    demand = float(fc.expected_demand) if fc else 0.0
                    if demand <= 0:
                        continue

                    min_time = None
                    for line_id in self.line_ids:
                        if not self.lines[line_id].can_produce(product_id):
                            continue
                        pt = float(self.lines[line_id].production_time(product_id))
                        if min_time is None or pt < min_time:
                            min_time = pt

                    if min_time is None:
                        continue

                    required_hours_lb += demand * min_time

                ratio = required_hours_lb / total_capacity_per_period if total_capacity_per_period > 0 else float("inf")
                if ratio > worst_ratio:
                    worst_ratio = ratio
                    worst_t = t

            if worst_t is not None:
                print(
                    "[MILP][DIAG][PRE] Потужності (LB): "
                    f"worst_period=t{worst_t}, required_hours_lb/capacity={worst_ratio:.4f}, "
                    f"capacity_per_period={total_capacity_per_period:.2f}"
                )
            else:
                print("[MILP][DIAG][PRE] Потужності (LB): недостатньо даних для оцінки")

            # ---------- BOM: покриття компонентів ----------
            # Показує, чи є компоненти, які масово використовуються (і потенційно стають вузьким місцем).
            comp_used_by: Dict[str, int] = {cid: 0 for cid in self.component_ids}
            for product_id in self.product_ids:
                b = self.bom.get(product_id)
                if not b:
                    continue
                for comp_id in self.component_ids:
                    try:
                        q = float(b.get_component_quantity(comp_id))
                    except Exception:
                        q = 0.0
                    if q > 0:
                        comp_used_by[comp_id] = int(comp_used_by.get(comp_id, 0) + 1)

            top_used = sorted(((cnt, cid) for cid, cnt in comp_used_by.items() if cnt > 0), reverse=True)
            if top_used:
                examples = ", ".join([f"{cid}:{cnt}" for cnt, cid in top_used[:10]])
                print(
                    "[MILP][DIAG][PRE] BOM: покриття компонентів (скільки продуктів споживає компонент): "
                    f"nonzero_components={len(top_used)}, top10=[{examples}]"
                )
        except Exception as e:
            print(f"[MILP][DIAG][PRE] Помилка діагностики: {e}")

    def _create_variables(self) -> None:
        if self.model is None:
            raise ValueError("Модель не ініціалізована")

        # Виробництво
        for product_id in self.product_ids:
            for line_id in self.line_ids:
                if not self.lines[line_id].can_produce(product_id):
                    continue
                for t in self.periods:
                    self.vars_production[(product_id, line_id, t)] = pulp.LpVariable(
                        f"q_{product_id}_{line_id}_{t}", lowBound=0, cat="Continuous"
                    )

        # Закупівля
        for comp_id in self.component_ids:
            for t in self.periods:
                self.vars_procurement[(comp_id, t)] = pulp.LpVariable(
                    f"P_{comp_id}_{t}", lowBound=0, cat="Continuous"
                )

        # Запаси продуктів
        for product_id in self.product_ids:
            for t in self.periods:
                self.vars_inventory_products[(product_id, t)] = pulp.LpVariable(
                    f"I_p_{product_id}_{t}", lowBound=0, cat="Continuous"
                )

        # Запаси компонентів
        for comp_id in self.component_ids:
            for t in self.periods:
                self.vars_inventory_components[(comp_id, t)] = pulp.LpVariable(
                    f"I_c_{comp_id}_{t}", lowBound=0, cat="Continuous"
                )

        # Backorder
        for product_id in self.product_ids:
            for t in self.periods:
                self.vars_backorder[(product_id, t)] = pulp.LpVariable(
                    f"B_{product_id}_{t}", lowBound=0, cat="Continuous"
                )

        # Setup (бінарна)
        for product_id in self.product_ids:
            for line_id in self.line_ids:
                if not self.lines[line_id].can_produce(product_id):
                    continue
                for t in self.periods:
                    self.vars_setup[(product_id, line_id, t)] = pulp.LpVariable(
                        f"y_{product_id}_{line_id}_{t}", cat="Binary"
                    )

        # Changeover (бінарна), починаючи з другого періоду
        for product_id in self.product_ids:
            for line_id in self.line_ids:
                if not self.lines[line_id].can_produce(product_id):
                    continue
                for t in self.periods[1:]:
                    self.vars_changeover[(product_id, line_id, t)] = pulp.LpVariable(
                        f"z_{product_id}_{line_id}_{t}", cat="Binary"
                    )

    def _create_objective_function(self, demand_forecasts: ForecastDict) -> None:
        if self.model is None:
            raise ValueError("Модель не ініціалізована")

        objective = 0

        # Утримання запасів продуктів
        for product_id in self.product_ids:
            h_i = self.products[product_id].holding_cost
            for t in self.periods:
                objective += h_i * self.vars_inventory_products[(product_id, t)]

        # Утримання запасів компонентів
        for comp_id in self.component_ids:
            h_j = self.components[comp_id].holding_cost
            for t in self.periods:
                objective += h_j * self.vars_inventory_components[(comp_id, t)]

        # Закупівля
        for comp_id in self.component_ids:
            c_j = self.components[comp_id].procurement_cost
            for t in self.periods:
                objective += c_j * self.vars_procurement[(comp_id, t)]

        # Штрафи за backorder
        for product_id in self.product_ids:
            b_i = self.products[product_id].stockout_penalty
            for t in self.periods:
                objective += b_i * self.vars_backorder[(product_id, t)]

        # Changeover
        for product_id in self.product_ids:
            for line_id in self.line_ids:
                if not self.lines[line_id].can_produce(product_id):
                    continue
                setup_cost = float(self.lines[line_id].setup_costs.get(product_id, 0.0))
                for t in self.periods[1:]:
                    objective += setup_cost * self.vars_changeover[(product_id, line_id, t)]

        self.model += objective

    def _create_product_balance_constraints(self, demand_forecasts: ForecastDict) -> None:
        if self.model is None:
            raise ValueError("Модель не ініціалізована")

        for product_id in self.product_ids:
            for t in self.periods:
                forecast = demand_forecasts.get((product_id, t))
                demand = float(forecast.expected_demand) if forecast else 0.0

                production_sum = pulp.lpSum(
                    [
                        self.vars_production.get((product_id, line_id, t), 0)
                        for line_id in self.line_ids
                    ]
                )

                if t == 1:
                    prev_inventory = float(self.products[product_id].initial_inventory)
                    prev_backorder = 0.0
                else:
                    prev_inventory = self.vars_inventory_products[(product_id, t - 1)]
                    prev_backorder = self.vars_backorder[(product_id, t - 1)]

                self.model += (
                    self.vars_inventory_products[(product_id, t)]
                    == prev_inventory
                    + production_sum
                    - demand
                    + self.vars_backorder[(product_id, t)]
                    - prev_backorder
                )

                # Дефініційні обмеження для backorder (без введення змінної shipments):
                # backorder не може зростати швидше, ніж накопичується незадоволений попит.
                # BO_1 <= demand_1
                # BO_t <= BO_{t-1} + demand_t
                if t == 1:
                    self.model += self.vars_backorder[(product_id, t)] <= demand
                else:
                    self.model += (
                        self.vars_backorder[(product_id, t)]
                        <= self.vars_backorder[(product_id, t - 1)] + demand
                    )

    def _create_component_balance_constraints(self) -> None:
        if self.model is None:
            raise ValueError("Модель не ініціалізована")

        for comp_id in self.component_ids:
            for t in self.periods:
                consumption = 0
                for product_id in self.product_ids:
                    bom = self.bom.get(product_id)
                    if not bom:
                        continue

                    bom_qty = float(bom.get_component_quantity(comp_id))
                    if bom_qty <= 0:
                        continue

                    production_sum = pulp.lpSum(
                        [
                            self.vars_production.get((product_id, line_id, t), 0)
                            for line_id in self.line_ids
                        ]
                    )
                    consumption += bom_qty * production_sum

                if t == 1:
                    prev_inventory = float(self.components[comp_id].initial_inventory)
                else:
                    prev_inventory = self.vars_inventory_components[(comp_id, t - 1)]

                self.model += (
                    self.vars_inventory_components[(comp_id, t)]
                    == prev_inventory + self.vars_procurement[(comp_id, t)] - consumption
                )

    def _create_capacity_constraints(self) -> None:
        if self.model is None:
            raise ValueError("Модель не ініціалізована")

        for line_id in self.line_ids:
            line = self.lines[line_id]
            for t in self.periods:
                total_time = pulp.lpSum(
                    [
                        float(line.production_time(product_id))
                        * self.vars_production[(product_id, line_id, t)]
                        for product_id in self.product_ids
                        if (product_id, line_id, t) in self.vars_production
                    ]
                )
                self.model += total_time <= float(line.capacity_hours)

    def _create_storage_constraints(self) -> None:
        if self.model is None:
            raise ValueError("Модель не ініціалізована")

        for t in self.periods:
            volume_products = pulp.lpSum(
                [
                    float(self.products[product_id].volume)
                    * self.vars_inventory_products[(product_id, t)]
                    for product_id in self.product_ids
                ]
            )
            volume_components = pulp.lpSum(
                [
                    float(self.components[comp_id].volume)
                    * self.vars_inventory_components[(comp_id, t)]
                    for comp_id in self.component_ids
                ]
            )

            self.model += (
                volume_products + volume_components <= float(self.constraints.total_storage_capacity)
            )

    def _create_setup_constraints(self) -> None:
        if self.model is None:
            raise ValueError("Модель не ініціалізована")

        M_big = 1e6

        for line_id in self.line_ids:
            line = self.lines[line_id]

            for t in self.periods:
                compatible_products = [
                    product_id
                    for product_id in self.product_ids
                    if line.can_produce(product_id)
                ]

                # Одночасно максимум один продукт на лінії
                self.model += (
                    pulp.lpSum(
                        [
                            self.vars_setup.get((product_id, line_id, t), 0)
                            for product_id in compatible_products
                        ]
                    )
                    <= 1
                )

            for product_id in self.product_ids:
                if not line.can_produce(product_id):
                    continue

                min_batch = float(line.min_batch_sizes.get(product_id, 0.0))

                for t in self.periods:
                    # q <= M*y
                    self.model += (
                        self.vars_production[(product_id, line_id, t)]
                        <= M_big * self.vars_setup[(product_id, line_id, t)]
                    )

                    # q >= min_batch*y
                    if min_batch > 0:
                        self.model += (
                            self.vars_production[(product_id, line_id, t)]
                            >= min_batch * self.vars_setup[(product_id, line_id, t)]
                        )

                    # z >= y(t) - y(t-1)
                    if t > 1:
                        self.model += (
                            self.vars_changeover[(product_id, line_id, t)]
                            >= self.vars_setup[(product_id, line_id, t)]
                            - self.vars_setup[(product_id, line_id, t - 1)]
                        )

    def _create_safety_stock_constraints(self, demand_forecasts: ForecastDict) -> None:
        if self.model is None:
            raise ValueError("Модель не ініціалізована")

        service_level = float(self.constraints.service_level_target)

        for product_id in self.product_ids:
            for t in self.periods:
                forecast = demand_forecasts.get((product_id, t))
                if not forecast:
                    continue

                # Мінімальна реалізація: lead_time=1 (для готової продукції)
                safety_stock = float(forecast.get_safety_stock(service_level=service_level, lead_time=1))
                self.model += self.vars_inventory_products[(product_id, t)] >= safety_stock

    def solve(self) -> OptimizationResult:
        if self.model is None:
            raise ValueError("Модель не побудована. Спочатку викличте build_model().")

        print(
            "[MILP] solve: старт "
            f"solver={self.solver_config.solver_name}, time_limit={self.solver_config.time_limit}, "
            f"mip_gap={self.solver_config.mip_gap}"
        )
        print(f"[MILP] solve: vars={len(self.model.variables())}, constraints={len(self.model.constraints)}")

        start_time = time.time()
        solver = self._get_solver()
        status = self.model.solve(solver)
        solve_time = float(time.time() - start_time)

        status_str = str(pulp.LpStatus.get(status, "Unknown"))
        result_status = status_str.lower()

        result = OptimizationResult(status=result_status, solve_time=solve_time)

        print(f"[MILP] solve: статус={result.status}, solve_time={result.solve_time:.2f}s")

        if status == pulp.LpStatusOptimal:
            try:
                result.objective_value = float(pulp.value(self.model.objective))
            except Exception:
                result.objective_value = None

            self._extract_solution_into(result)

            print(
                "[MILP] solve: витягнуто рішення "
                f"production_plans={len(result.production_plans)}, procurement_plans={len(result.procurement_plans)}, "
                f"inventory_states={len(result.inventory_states)}, backorders={len(result.backorders)}"
            )

            total_backorder_qty = float(
                sum(float(self.vars_backorder[(product_id, t)].varValue or 0.0) for product_id in self.product_ids for t in self.periods)
            )
            total_backorder_penalty = float(
                sum(
                    float(self.products[product_id].stockout_penalty)
                    * float(self.vars_backorder[(product_id, t)].varValue or 0.0)
                    for product_id in self.product_ids
                    for t in self.periods
                )
            )
            print(
                "[MILP][DIAG] Backorder: "
                f"total_qty={total_backorder_qty:,.2f}, penalty_cost≈{total_backorder_penalty:,.2f}"
            )

            # Додаткові метрики BO:
            # - total_new_backorder: сума приростів BO по періодах max(BO_t-BO_{t-1},0)
            # - end_backorder: сумарний BO на останній період (BO_T)
            try:
                bo_by_pid_t: Dict[Tuple[str, int], float] = {}
                for pid in self.product_ids:
                    for t in self.periods:
                        bo_by_pid_t[(pid, t)] = float(self.vars_backorder[(pid, t)].varValue or 0.0)

                total_new_bo = 0.0
                end_bo = 0.0
                for pid in self.product_ids:
                    prev = 0.0
                    for t in self.periods:
                        cur = float(bo_by_pid_t.get((pid, t), 0.0))
                        if cur > prev:
                            total_new_bo += cur - prev
                        prev = cur
                    end_bo += prev

                total_demand = 0.0
                if self._last_demand_forecasts is not None:
                    for pid in self.product_ids:
                        for t in self.periods:
                            f = self._last_demand_forecasts.get((pid, t))
                            if f is not None:
                                total_demand += float(f.expected_demand)

                fill_rate = (max(0.0, 1.0 - (total_new_bo / total_demand))) if total_demand > 0 else 1.0
                print(
                    "[MILP][DIAG] Backorder (alt): "
                    f"total_new_backorder={total_new_bo:,.2f}, end_backorder={end_bo:,.2f}, fill_rate≈{fill_rate:.4f}"
                )
            except Exception as e:
                print(f"[MILP][DIAG] Backorder (alt): помилка розрахунку: {e}")

            # ---------- декомпозиція цільової функції (post-solve) ----------
            try:
                holding_products_cost = float(
                    sum(
                        float(self.products[pid].holding_cost)
                        * float(self.vars_inventory_products[(pid, t)].varValue or 0.0)
                        for pid in self.product_ids
                        for t in self.periods
                    )
                )
                holding_components_cost = float(
                    sum(
                        float(self.components[cid].holding_cost)
                        * float(self.vars_inventory_components[(cid, t)].varValue or 0.0)
                        for cid in self.component_ids
                        for t in self.periods
                    )
                )
                procurement_cost = float(
                    sum(
                        float(self.components[cid].procurement_cost)
                        * float(self.vars_procurement[(cid, t)].varValue or 0.0)
                        for cid in self.component_ids
                        for t in self.periods
                    )
                )
                backorder_cost = float(
                    sum(
                        float(self.products[pid].stockout_penalty)
                        * float(self.vars_backorder[(pid, t)].varValue or 0.0)
                        for pid in self.product_ids
                        for t in self.periods
                    )
                )
                changeover_cost = 0.0
                for pid in self.product_ids:
                    for lid in self.line_ids:
                        if not self.lines[lid].can_produce(pid):
                            continue
                        setup_cost = float(self.lines[lid].setup_costs.get(pid, 0.0))
                        for t in self.periods[1:]:
                            changeover_cost += setup_cost * float(
                                self.vars_changeover.get((pid, lid, t), 0).varValue or 0.0
                            )
                total_obj = float(pulp.value(self.model.objective))
                print(
                    "[MILP][DIAG] Objective breakdown: "
                    f"total≈{total_obj:,.2f}, "
                    f"backorder≈{backorder_cost:,.2f}, procurement≈{procurement_cost:,.2f}, "
                    f"hold_products≈{holding_products_cost:,.2f}, hold_components≈{holding_components_cost:,.2f}, "
                    f"changeover≈{changeover_cost:,.2f}"
                )
            except Exception as e:
                print(f"[MILP][DIAG] Objective breakdown: помилка розрахунку: {e}")

            not_producible = [
                product_id
                for product_id in self.product_ids
                if not any(self.lines[line_id].can_produce(product_id) for line_id in self.line_ids)
            ]
            if not_producible:
                print(
                    "[MILP][DIAG] Виробництво: знайдено товари, які НЕ може виробляти жодна лінія. "
                    f"count={len(not_producible)}"
                )
                for pid in not_producible[:10]:
                    print(f"[MILP][DIAG] - not_producible: {pid}")
            else:
                print("[MILP][DIAG] Виробництво: всі товари можуть вироблятись хоча б однією лінією")

            line_util = []
            for line_id in self.line_ids:
                line = self.lines[line_id]
                cap = float(line.capacity_hours)
                if cap <= 0:
                    continue
                for t in self.periods:
                    used = float(
                        sum(
                            float(line.production_time(product_id))
                            * float(self.vars_production[(product_id, line_id, t)].varValue or 0.0)
                            for product_id in self.product_ids
                            if (product_id, line_id, t) in self.vars_production
                        )
                    )
                    util = used / cap
                    line_util.append((util, line_id, t, used, cap))

            if line_util:
                line_util.sort(reverse=True)
                max_util, max_line, max_t, max_used, max_cap = line_util[0]
                print(
                    "[MILP][DIAG] Потужності: максимальне завантаження лінії "
                    f"util={max_util:.4f} (line={max_line}, period={max_t}, used={max_used:,.2f}, cap={max_cap:,.2f})"
                )
                print("[MILP][DIAG] Потужності: топ-5 найзавантаженіших (util, line, period, used, cap):")
                for util, line_id, t, used, cap in line_util[:5]:
                    print(f"[MILP][DIAG] - {util:.4f}\t{line_id}\t{t}\tused={used:,.2f}\tcap={cap:,.2f}")

            max_storage_used = 0.0
            for t in self.periods:
                vol_products = float(
                    sum(
                        float(self.products[product_id].volume)
                        * float(self.vars_inventory_products[(product_id, t)].varValue or 0.0)
                        for product_id in self.product_ids
                    )
                )
                vol_components = float(
                    sum(
                        float(self.components[comp_id].volume)
                        * float(self.vars_inventory_components[(comp_id, t)].varValue or 0.0)
                        for comp_id in self.component_ids
                    )
                )
                max_storage_used = max(max_storage_used, vol_products + vol_components)

            storage_capacity = float(self.constraints.total_storage_capacity)
            if storage_capacity > 0:
                storage_util = max_storage_used / storage_capacity
            else:
                storage_util = 0.0
            print(
                "[MILP][DIAG] Склад: "
                f"max_used={max_storage_used:,.2f}, capacity={storage_capacity:,.2f}, utilization={storage_util:.4f}"
            )

            # ---------- компоненти/закупівлі (post-solve) ----------
            try:
                # Топ компонентів за сумарною закупівлею (qty та вартість)
                top_proc = []
                for comp_id in self.component_ids:
                    qty = float(sum(float(self.vars_procurement[(comp_id, t)].varValue or 0.0) for t in self.periods))
                    if qty <= 1e-6:
                        continue
                    cost = qty * float(self.components[comp_id].procurement_cost)
                    top_proc.append((cost, qty, comp_id))
                top_proc.sort(reverse=True)
                if top_proc:
                    print("[MILP][DIAG] Закупівлі: топ-10 компонентів (cost, qty, comp_id, unit_cost):")
                    for cost, qty, comp_id in top_proc[:10]:
                        print(
                            f"[MILP][DIAG] - {cost:,.2f}\tqty={qty:,.2f}\t{comp_id}\tunit_cost={float(self.components[comp_id].procurement_cost):,.2f}"
                        )
                else:
                    print("[MILP][DIAG] Закупівлі: всі qty=0 (можлива причина великого backorder)")

                # Компоненти з мінімальними запасами (найчастіше = 0) та великим споживанням в рішенні
                # Це допомагає побачити, чи впирається виробництво в компоненти.
                comp_consumption = []
                for comp_id in self.component_ids:
                    total_cons = 0.0
                    for product_id in self.product_ids:
                        b = self.bom.get(product_id)
                        if not b:
                            continue
                        bom_qty = float(b.get_component_quantity(comp_id))
                        if bom_qty <= 0:
                            continue
                        for t in self.periods:
                            produced_t = float(
                                sum(
                                    float(self.vars_production[(product_id, lid, t)].varValue or 0.0)
                                    for lid in self.line_ids
                                    if (product_id, lid, t) in self.vars_production
                                )
                            )
                            if produced_t <= 0:
                                continue
                            total_cons += bom_qty * produced_t

                    min_inv = float(min(float(self.vars_inventory_components[(comp_id, t)].varValue or 0.0) for t in self.periods))
                    if total_cons > 1e-6:
                        comp_consumption.append((min_inv, total_cons, comp_id))

                comp_consumption.sort(key=lambda x: (x[0], -x[1]))
                if comp_consumption:
                    print("[MILP][DIAG] Компоненти: top-10 потенційно вузьких (min_inv, total_consumption, comp_id):")
                    for min_inv, total_cons, comp_id in comp_consumption[:10]:
                        print(f"[MILP][DIAG] - min_inv={min_inv:,.2f}\tcons={total_cons:,.2f}\t{comp_id}")
            except Exception as e:
                print(f"[MILP][DIAG] Компоненти/закупівлі: помилка діагностики: {e}")

            top_items = []
            for product_id in self.product_ids:
                bo = float(sum(float(self.vars_backorder[(product_id, t)].varValue or 0.0) for t in self.periods))
                if bo <= 1e-6:
                    continue
                penalty = float(self.products[product_id].stockout_penalty)
                total_demand = 0.0
                if self._last_demand_forecasts is not None:
                    for t in self.periods:
                        f = self._last_demand_forecasts.get((product_id, t))
                        if f is not None:
                            total_demand += float(f.expected_demand)
                ratio = (bo / total_demand) if total_demand > 0 else float("inf")
                top_items.append((bo, ratio, total_demand, product_id, penalty, bo * penalty))

            top_items.sort(reverse=True)
            if top_items:
                print("[MILP][DIAG] Топ-10 товарів за backorder (qty, product_id, penalty, penalty_cost):")
                for bo, ratio, total_demand, product_id, penalty, cost in top_items[:10]:
                    print(
                        f"[MILP][DIAG] - {bo:,.2f}\t{product_id}\t"
                        f"demand={total_demand:,.2f}\tbo/demand={ratio:.4f}\t"
                        f"penalty={penalty:,.2f}\tcost≈{cost:,.2f}"
                    )

                # Для топ-backorder покажемо, чи було виробництво, і які компоненти з BOM потрібні.
                # Це дозволяє перевірити гіпотезу: backorder спричинено дефіцитом компонентів/закупівель.
                try:
                    print("[MILP][DIAG] Top-backorder: виробництво/сумісності/ключові компоненти BOM:")
                    for bo, ratio, total_demand, product_id, penalty, cost in top_items[:10]:
                        produced_total = float(
                            sum(
                                float(self.vars_production[(product_id, lid, t)].varValue or 0.0)
                                for lid in self.line_ids
                                for t in self.periods
                                if (product_id, lid, t) in self.vars_production
                            )
                        )
                        compat_lines = [lid for lid in self.line_ids if self.lines[lid].can_produce(product_id)]
                        min_pt = None
                        min_batch = None
                        for lid in compat_lines:
                            pt = float(self.lines[lid].production_time(product_id))
                            mb = float(self.lines[lid].min_batch_sizes.get(product_id, 0.0))
                            if min_pt is None or pt < min_pt:
                                min_pt = pt
                            if min_batch is None or (mb > 0 and mb < min_batch):
                                min_batch = mb

                        print(
                            "[MILP][DIAG] - "
                            f"{product_id}: bo={bo:,.2f}, demand={total_demand:,.2f}, produced={produced_total:,.2f}, "
                            f"compat_lines={len(compat_lines)}, min_pt={min_pt}, min_batch={min_batch}"
                        )

                        b = self.bom.get(product_id)
                        if not b:
                            print(f"[MILP][DIAG]   BOM: відсутній")
                            continue

                        # Оцінка собівартості 1 од продукту за BOM (тільки procurement_cost компонентів)
                        try:
                            bom_unit_cost = 0.0
                            for entry in b.components:
                                unit_cost = float(self.components.get(entry.component_id).procurement_cost) if entry.component_id in self.components else 0.0
                                bom_unit_cost += float(entry.quantity) * unit_cost

                            ratio_pen_cost = (float(penalty) / float(bom_unit_cost)) if bom_unit_cost > 0 else float("inf")
                            print(
                                f"[MILP][DIAG]   BOM-unit-cost: bom_unit_cost={bom_unit_cost:,.2f}, "
                                f"penalty={float(penalty):,.2f}, penalty/bom_unit_cost={ratio_pen_cost:.4f}"
                            )
                        except Exception as e:
                            print(f"[MILP][DIAG]   BOM-unit-cost: помилка розрахунку: {e}")

                        # Візьмемо топ-5 компонентів за нормою BOM (qty на одиницю продукту)
                        bom_items = []
                        for comp_id in self.component_ids:
                            q = float(b.get_component_quantity(comp_id))
                            if q > 0:
                                bom_items.append((q, comp_id))
                        bom_items.sort(reverse=True)
                        for q, comp_id in bom_items[:5]:
                            proc_qty = float(sum(float(self.vars_procurement[(comp_id, t)].varValue or 0.0) for t in self.periods))
                            min_inv = float(min(float(self.vars_inventory_components[(comp_id, t)].varValue or 0.0) for t in self.periods))
                            print(
                                f"[MILP][DIAG]   BOM-comp: {comp_id} qty_per_unit={q:.4f}, "
                                f"proc_total={proc_qty:,.2f}, min_inv={min_inv:,.2f}, unit_cost={float(self.components[comp_id].procurement_cost):,.2f}"
                            )
                except Exception as e:
                    print(f"[MILP][DIAG] Top-backorder BOM diagnostics: помилка: {e}")

        return result

    def _get_solver(self):
        solver_name = str(self.solver_config.solver_name).upper()

        if solver_name == "GUROBI":
            return pulp.GUROBI(
                timeLimit=self.solver_config.time_limit,
                mip=self.solver_config.mip_gap,
                msg=self.solver_config.log_output,
            )
        if solver_name == "CPLEX":
            return pulp.CPLEX_CMD(
                timeLimit=self.solver_config.time_limit,
                gapRel=self.solver_config.mip_gap,
                msg=self.solver_config.log_output,
            )
        if solver_name == "GLPK":
            return pulp.GLPK_CMD(msg=self.solver_config.log_output)

        # За замовчуванням CBC
        return pulp.PULP_CBC_CMD(
            timeLimit=self.solver_config.time_limit,
            gapRel=self.solver_config.mip_gap,
            msg=self.solver_config.log_output,
        )

    def _extract_solution_into(self, result: OptimizationResult) -> None:
        if self.model is None:
            raise ValueError("Модель не побудована")

        # Виробництво
        for (product_id, line_id, t), var in self.vars_production.items():
            qty = float(var.varValue or 0.0)
            if qty > 1e-6:
                setup_required = bool((self.vars_setup[(product_id, line_id, t)].varValue or 0.0) >= 0.5)
                result.production_plans.append(
                    ProductionPlan(
                        product_id=product_id,
                        line_id=line_id,
                        period=t,
                        quantity=qty,
                        setup_required=setup_required,
                    )
                )

        # Закупівлі
        for (comp_id, t), var in self.vars_procurement.items():
            qty = float(var.varValue or 0.0)
            if qty > 1e-6:
                result.procurement_plans.append(
                    ProcurementPlan(component_id=comp_id, period=t, quantity=qty)
                )

        # Запаси
        for (product_id, t), var in self.vars_inventory_products.items():
            result.inventory_states.append(
                InventoryState(item_id=product_id, item_type="product", period=t, quantity=float(var.varValue or 0.0))
            )

        for (comp_id, t), var in self.vars_inventory_components.items():
            result.inventory_states.append(
                InventoryState(item_id=comp_id, item_type="component", period=t, quantity=float(var.varValue or 0.0))
            )

        # Backorder
        for (product_id, t), var in self.vars_backorder.items():
            qty = float(var.varValue or 0.0)
            if qty > 1e-6:
                result.backorders.append(BackorderState(product_id=product_id, period=t, quantity=qty))
