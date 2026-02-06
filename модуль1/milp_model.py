"""
MILP модель для оптимізації виробництва та запасів
Використовує PuLP для формулювання задачі змішаного цілочисельного програмування
"""
import pulp
import numpy as np
from typing import List, Dict, Tuple
from dataclasses import dataclass
import time
from datetime import datetime

from models import (
    Product, Component, ProductionLine, BillOfMaterials,
    DemandForecast, SystemConstraints, OptimizationResult,
    ProductionPlan, ProcurementPlan, InventoryState, SolverConfig
)


class ProductionInventoryOptimizer:
    """
    Оптимізатор виробництва та запасів
    Розв'язує багаторівневу багатопродуктову задачу MILP
    """
    
    def __init__(self, 
                 products: List[Product],
                 components: List[Component],
                 production_lines: List[ProductionLine],
                 bom: Dict[str, BillOfMaterials],
                 constraints: SystemConstraints,
                 solver_config: SolverConfig):
        """
        Ініціалізація оптимізатора
        
        Args:
            products: список готових продуктів
            components: список компонентів/сировини
            production_lines: список виробничих ліній
            bom: специфікації {product_id: BillOfMaterials}
            constraints: глобальні обмеження системи
            solver_config: конфігурація solver-а
        """
        self.products = {p.id: p for p in products}
        self.components = {c.id: c for c in components}
        self.lines = {l.id: l for l in production_lines}
        self.bom = bom
        self.constraints = constraints
        self.solver_config = solver_config
        
        # Індекси
        self.product_ids = list(self.products.keys())
        self.component_ids = list(self.components.keys())
        self.line_ids = list(self.lines.keys())
        self.periods = list(range(1, constraints.planning_horizon + 1))
        
        # MILP модель
        self.model = None
        
        # Змінні рішення
        self.vars_production = {}  # q_ilt
        self.vars_procurement = {}  # P_jt
        self.vars_inventory_products = {}  # I_it^p
        self.vars_inventory_components = {}  # I_jt^c
        self.vars_backorder = {}  # B_it
        self.vars_setup = {}  # y_ilt (бінарна)
        self.vars_changeover = {}  # z_ilt (бінарна)
        
    def build_model(self, demand_forecasts: Dict[Tuple[str, int], DemandForecast]) -> pulp.LpProblem:
        """
        Побудова MILP моделі
        
        Args:
            demand_forecasts: прогнози попиту {(product_id, period): DemandForecast}
            
        Returns:
            Сформована MILP модель
        """
        print("Побудова MILP моделі...")
        start_time = time.time()
        
        # Створення моделі
        self.model = pulp.LpProblem("Production_Inventory_Optimization", pulp.LpMinimize)
        
        # 1. Створення змінних рішення
        self._create_variables()
        
        # 2. Цільова функція
        self._create_objective_function(demand_forecasts)
        
        # 3. Обмеження
        self._create_product_balance_constraints(demand_forecasts)
        self._create_component_balance_constraints()
        self._create_capacity_constraints()
        self._create_storage_constraints()
        self._create_setup_constraints()
        self._create_safety_stock_constraints(demand_forecasts)
        
        build_time = time.time() - start_time
        print(f"Модель побудована за {build_time:.2f} секунд")
        print(f"Змінних: {self.model.numVariables()}")
        print(f"Обмежень: {self.model.numConstraints()}")
        
        return self.model
    
    def _create_variables(self):
        """Створення змінних рішення"""
        print("  Створення змінних рішення...")
        
        # Виробництво: q_ilt >= 0
        for i in self.product_ids:
            for l in self.line_ids:
                if self.lines[l].can_produce(i):
                    for t in self.periods:
                        var_name = f"q_{i}_{l}_{t}"
                        self.vars_production[(i, l, t)] = pulp.LpVariable(
                            var_name, lowBound=0, cat='Continuous'
                        )
        
        # Закупівля: P_jt >= 0
        for j in self.component_ids:
            for t in self.periods:
                var_name = f"P_{j}_{t}"
                self.vars_procurement[(j, t)] = pulp.LpVariable(
                    var_name, lowBound=0, cat='Continuous'
                )
        
        # Запаси продуктів: I_it^p >= 0
        for i in self.product_ids:
            for t in self.periods:
                var_name = f"I_p_{i}_{t}"
                self.vars_inventory_products[(i, t)] = pulp.LpVariable(
                    var_name, lowBound=0, cat='Continuous'
                )
        
        # Запаси компонентів: I_jt^c >= 0
        for j in self.component_ids:
            for t in self.periods:
                var_name = f"I_c_{j}_{t}"
                self.vars_inventory_components[(j, t)] = pulp.LpVariable(
                    var_name, lowBound=0, cat='Continuous'
                )
        
        # Незадоволений попит: B_it >= 0
        for i in self.product_ids:
            for t in self.periods:
                var_name = f"B_{i}_{t}"
                self.vars_backorder[(i, t)] = pulp.LpVariable(
                    var_name, lowBound=0, cat='Continuous'
                )
        
        # Бінарні змінні для setup: y_ilt ∈ {0,1}
        for i in self.product_ids:
            for l in self.line_ids:
                if self.lines[l].can_produce(i):
                    for t in self.periods:
                        var_name = f"y_{i}_{l}_{t}"
                        self.vars_setup[(i, l, t)] = pulp.LpVariable(
                            var_name, cat='Binary'
                        )
        
        # Бінарні змінні для перемикання: z_ilt ∈ {0,1}
        for i in self.product_ids:
            for l in self.line_ids:
                if self.lines[l].can_produce(i):
                    for t in self.periods[1:]:  # починаючи з періоду 2
                        var_name = f"z_{i}_{l}_{t}"
                        self.vars_changeover[(i, l, t)] = pulp.LpVariable(
                            var_name, cat='Binary'
                        )
    
    def _create_objective_function(self, demand_forecasts: Dict[Tuple[str, int], DemandForecast]):
        """Створення цільової функції - мінімізація сукупних витрат"""
        print("  Створення цільової функції...")
        
        objective = 0
        
        # 1. Витрати на утримання запасів готової продукції
        for i in self.product_ids:
            h_i = self.products[i].holding_cost
            for t in self.periods:
                objective += h_i * self.vars_inventory_products[(i, t)]
        
        # 2. Витрати на утримання запасів компонентів
        for j in self.component_ids:
            h_j = self.components[j].holding_cost
            for t in self.periods:
                objective += h_j * self.vars_inventory_components[(j, t)]
        
        # 3. Витрати на закупівлю компонентів
        for j in self.component_ids:
            c_j = self.components[j].procurement_cost
            for t in self.periods:
                objective += c_j * self.vars_procurement[(j, t)]
        
        # 4. Штрафи за незадоволений попит
        for i in self.product_ids:
            b_i = self.products[i].stockout_penalty
            for t in self.periods:
                objective += b_i * self.vars_backorder[(i, t)]
        
        # 5. Витрати на перемикання виробничих ліній
        for i in self.product_ids:
            for l in self.line_ids:
                if self.lines[l].can_produce(i):
                    setup_cost = self.lines[l].setup_costs.get(i, 0)
                    for t in self.periods[1:]:
                        if (i, l, t) in self.vars_changeover:
                            objective += setup_cost * self.vars_changeover[(i, l, t)]
        
        self.model += objective, "Total_Cost"
    
    def _create_product_balance_constraints(self, demand_forecasts: Dict[Tuple[str, int], DemandForecast]):
        """Обмеження балансу готової продукції"""
        print("  Створення обмежень балансу продуктів...")
        
        for i in self.product_ids:
            for t in self.periods:
                # Отримати попит
                forecast = demand_forecasts.get((i, t))
                demand = forecast.expected_demand if forecast else 0
                
                # Виробництво на всіх лініях
                production = pulp.lpSum([
                    self.vars_production.get((i, l, t), 0)
                    for l in self.line_ids
                    if (i, l, t) in self.vars_production
                ])
                
                # Баланс: I(t) = I(t-1) + Q(t) - D(t) + B(t) - B(t-1)
                if t == 1:
                    # Перший період: використовуємо початковий запас
                    prev_inventory = self.products[i].initial_inventory
                    prev_backorder = 0
                else:
                    prev_inventory = self.vars_inventory_products[(i, t-1)]
                    prev_backorder = self.vars_backorder[(i, t-1)]
                
                self.model += (
                    self.vars_inventory_products[(i, t)] ==
                    prev_inventory + production - demand + 
                    self.vars_backorder[(i, t)] - prev_backorder,
                    f"Product_Balance_{i}_{t}"
                )
    
    def _create_component_balance_constraints(self):
        """Обмеження балансу компонентів (MRP-логіка)"""
        print("  Створення обмежень балансу компонентів...")
        
        for j in self.component_ids:
            for t in self.periods:
                # Споживання компонента всіма продуктами
                consumption = 0
                for i in self.product_ids:
                    if i in self.bom:
                        bom_quantity = self.bom[i].get_component_quantity(j)
                        if bom_quantity > 0:
                            # Сума виробництва продукту i на всіх лініях
                            production = pulp.lpSum([
                                self.vars_production.get((i, l, t), 0)
                                for l in self.line_ids
                                if (i, l, t) in self.vars_production
                            ])
                            consumption += bom_quantity * production
                
                # Баланс: I(t) = I(t-1) + P(t) - Consumption(t)
                if t == 1:
                    prev_inventory = self.components[j].initial_inventory
                else:
                    prev_inventory = self.vars_inventory_components[(j, t-1)]
                
                self.model += (
                    self.vars_inventory_components[(j, t)] ==
                    prev_inventory + self.vars_procurement[(j, t)] - consumption,
                    f"Component_Balance_{j}_{t}"
                )
    
    def _create_capacity_constraints(self):
        """Обмеження виробничих потужностей"""
        print("  Створення обмежень потужностей...")
        
        for l in self.line_ids:
            line = self.lines[l]
            for t in self.periods:
                # Сумарний час виробництва не перевищує доступної потужності
                total_time = pulp.lpSum([
                    line.production_rates[i] * self.vars_production[(i, l, t)]
                    for i in self.product_ids
                    if (i, l, t) in self.vars_production
                ])
                
                self.model += (
                    total_time <= line.capacity_hours,
                    f"Capacity_{l}_{t}"
                )
    
    def _create_storage_constraints(self):
        """Обмеження складської місткості"""
        print("  Створення обмежень складу...")
        
        for t in self.periods:
            # Об'єм продуктів
            volume_products = pulp.lpSum([
                self.products[i].volume * self.vars_inventory_products[(i, t)]
                for i in self.product_ids
            ])
            
            # Об'єм компонентів
            volume_components = pulp.lpSum([
                self.components[j].volume * self.vars_inventory_components[(j, t)]
                for j in self.component_ids
            ])
            
            # Загальний об'єм не перевищує місткості
            self.model += (
                volume_products + volume_components <= self.constraints.total_storage_capacity,
                f"Storage_Capacity_{t}"
            )
    
    def _create_setup_constraints(self):
        """Обмеження на setup та перемикання ліній"""
        print("  Створення обмежень setup...")
        
        M_big = 10000  # велике число для Big-M method
        
        for i in self.product_ids:
            for l in self.line_ids:
                if not self.lines[l].can_produce(i):
                    continue
                
                line = self.lines[l]
                
                for t in self.periods:
                    # Зв'язок виробництва та бінарної змінної setup
                    # q_ilt <= M * y_ilt
                    self.model += (
                        self.vars_production[(i, l, t)] <= M_big * self.vars_setup[(i, l, t)],
                        f"Setup_Upper_{i}_{l}_{t}"
                    )
                    
                    # Мінімальна партія: q_ilt >= min_batch * y_ilt
                    min_batch = line.min_batch_sizes.get(i, 0)
                    if min_batch > 0:
                        self.model += (
                            self.vars_production[(i, l, t)] >= min_batch * self.vars_setup[(i, l, t)],
                            f"Setup_Lower_{i}_{l}_{t}"
                        )
                    
                    # Перемикання: z_ilt >= y_ilt - y_{i,l,t-1}
                    if t > 1 and (i, l, t) in self.vars_changeover:
                        self.model += (
                            self.vars_changeover[(i, l, t)] >= 
                            self.vars_setup[(i, l, t)] - self.vars_setup[(i, l, t-1)],
                            f"Changeover_{i}_{l}_{t}"
                        )
                
                # Одночасно тільки один продукт на лінії
                for t in self.periods:
                    compatible_products = [
                        p for p in self.product_ids 
                        if line.can_produce(p)
                    ]
                    self.model += (
                        pulp.lpSum([
                            self.vars_setup.get((p, l, t), 0)
                            for p in compatible_products
                        ]) <= 1,
                        f"Single_Product_{l}_{t}"
                    )
    
    def _create_safety_stock_constraints(self, demand_forecasts: Dict[Tuple[str, int], DemandForecast]):
        """Обмеження на страхові запаси"""
        print("  Створення обмежень страхових запасів...")
        
        service_level = self.constraints.service_level_target
        
        for i in self.product_ids:
            for t in self.periods:
                forecast = demand_forecasts.get((i, t))
                if forecast:
                    # Розрахунок страхового запасу
                    safety_stock = forecast.get_safety_stock(service_level, lead_time=1)
                    
                    # Запас повинен бути не менше страхового
                    self.model += (
                        self.vars_inventory_products[(i, t)] >= safety_stock,
                        f"Safety_Stock_{i}_{t}"
                    )
    
    def solve(self) -> OptimizationResult:
        """
        Розв'язання оптимізаційної задачі
        
        Returns:
            Результат оптимізації
        """
        if self.model is None:
            raise ValueError("Модель не побудована. Спочатку викличте build_model()")
        
        print("\nРозв'язання задачі оптимізації...")
        start_time = time.time()
        
        # Вибір solver-а
        solver = self._get_solver()
        
        # Розв'язання
        status = self.model.solve(solver)
        solve_time = time.time() - start_time
        
        print(f"Статус: {pulp.LpStatus[status]}")
        print(f"Час розв'язання: {solve_time:.2f} секунд")
        
        if status == pulp.LpStatusOptimal:
            print(f"Оптимальне значення цільової функції: {pulp.value(self.model.objective):.2f}")
        
        # Формування результату
        result = self._extract_solution(status, solve_time)
        
        return result
    
    def _get_solver(self):
        """Отримання solver-а згідно конфігурації"""
        solver_name = self.solver_config.solver_name.upper()
        
        if solver_name == 'GUROBI':
            return pulp.GUROBI(
                timeLimit=self.solver_config.time_limit,
                mip=self.solver_config.mip_gap,
                msg=self.solver_config.log_output
            )
        elif solver_name == 'CPLEX':
            return pulp.CPLEX_CMD(
                timeLimit=self.solver_config.time_limit,
                gapRel=self.solver_config.mip_gap,
                msg=self.solver_config.log_output
            )
        elif solver_name == 'CBC':
            return pulp.PULP_CBC_CMD(
                timeLimit=self.solver_config.time_limit,
                fracGap=self.solver_config.mip_gap,
                msg=self.solver_config.log_output
            )
        elif solver_name == 'GLPK':
            return pulp.GLPK_CMD(msg=self.solver_config.log_output)
        else:
            print(f"Невідомий solver {solver_name}, використовується CBC за замовчуванням")
            return pulp.PULP_CBC_CMD(msg=self.solver_config.log_output)
    
    def _extract_solution(self, status: int, solve_time: float) -> OptimizationResult:
        """Витягування розв'язку з моделі"""
        status_str = pulp.LpStatus[status]
        
        result = OptimizationResult(
            status=status_str.lower(),
            solve_time=solve_time
        )
        
        if status in [pulp.LpStatusOptimal, pulp.LpStatusNotSolved]:
            result.objective_value = pulp.value(self.model.objective)
            
            # Витягування планів виробництва
            for (i, l, t), var in self.vars_production.items():
                quantity = var.varValue
                if quantity and quantity > 0.01:  # ігноруємо дуже малі значення
                    result.production_plans.append(
                        ProductionPlan(
                            product_id=i,
                            line_id=l,
                            period=t,
                            quantity=quantity,
                            setup_required=bool(self.vars_setup[(i, l, t)].varValue > 0.5)
                        )
                    )
            
            # Витягування планів закупівель
            for (j, t), var in self.vars_procurement.items():
                quantity = var.varValue
                if quantity and quantity > 0.01:
                    result.procurement_plans.append(
                        ProcurementPlan(
                            component_id=j,
                            period=t,
                            quantity=quantity
                        )
                    )
            
            # Витягування станів запасів
            for (i, t), var in self.vars_inventory_products.items():
                result.inventory_states.append(
                    InventoryState(
                        item_id=i,
                        item_type='product',
                        period=t,
                        quantity=var.varValue or 0
                    )
                )
            
            for (j, t), var in self.vars_inventory_components.items():
                result.inventory_states.append(
                    InventoryState(
                        item_id=j,
                        item_type='component',
                        period=t,
                        quantity=var.varValue or 0
                    )
                )
        
        return result
