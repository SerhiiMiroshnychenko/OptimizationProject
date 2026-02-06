"""Моделі даних для робочого мінімального модуля оптимізації."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import numpy as np


@dataclass
class Product:
    """Готова продукція."""

    id: str
    name: str
    volume: float
    holding_cost: float
    stockout_penalty: float
    initial_inventory: float = 0.0

    def __post_init__(self) -> None:
        if self.volume <= 0:
            raise ValueError(f"Product {self.id}: volume must be positive")
        if self.holding_cost < 0:
            raise ValueError(f"Product {self.id}: holding_cost cannot be negative")
        if self.stockout_penalty < 0:
            raise ValueError(f"Product {self.id}: stockout_penalty cannot be negative")
        if self.initial_inventory < 0:
            raise ValueError(f"Product {self.id}: initial_inventory cannot be negative")


@dataclass
class Component:
    """Компонент/сировина."""

    id: str
    name: str
    volume: float
    holding_cost: float
    procurement_cost: float
    lead_time: int
    initial_inventory: float = 0.0

    def __post_init__(self) -> None:
        if self.volume <= 0:
            raise ValueError(f"Component {self.id}: volume must be positive")
        if self.holding_cost < 0:
            raise ValueError(f"Component {self.id}: holding_cost cannot be negative")
        if self.procurement_cost < 0:
            raise ValueError(f"Component {self.id}: procurement_cost cannot be negative")
        if self.lead_time < 0:
            raise ValueError(f"Component {self.id}: lead_time cannot be negative")
        if self.initial_inventory < 0:
            raise ValueError(f"Component {self.id}: initial_inventory cannot be negative")


@dataclass
class BOMEntry:
    component_id: str
    quantity: float

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise ValueError("BOM quantity must be positive")


@dataclass
class BillOfMaterials:
    product_id: str
    components: List[BOMEntry] = field(default_factory=list)

    def add_component(self, component_id: str, quantity: float) -> None:
        self.components.append(BOMEntry(component_id=component_id, quantity=quantity))

    def get_component_quantity(self, component_id: str) -> float:
        for entry in self.components:
            if entry.component_id == component_id:
                return entry.quantity
        return 0.0


@dataclass
class ProductionLine:
    """Виробнича лінія.

    `production_times_hours_per_unit` задається через `line_products.csv`.
    """

    id: str
    name: str
    capacity_hours: float
    production_times_hours_per_unit: Dict[str, float] = field(default_factory=dict)
    setup_costs: Dict[str, float] = field(default_factory=dict)
    min_batch_sizes: Dict[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.capacity_hours <= 0:
            raise ValueError(f"Line {self.id}: capacity_hours must be positive")

    def can_produce(self, product_id: str) -> bool:
        return product_id in self.production_times_hours_per_unit

    def production_time(self, product_id: str) -> float:
        if product_id not in self.production_times_hours_per_unit:
            raise ValueError(f"Line {self.id} cannot produce product {product_id}")
        return self.production_times_hours_per_unit[product_id]


@dataclass
class DemandForecast:
    product_id: str
    period: int
    expected_demand: float
    std_deviation: float
    forecast_method: str
    confidence_level: float = 0.95
    forecast_date: Optional[datetime] = None

    def __post_init__(self) -> None:
        if self.expected_demand < 0:
            raise ValueError("Expected demand cannot be negative")
        if self.std_deviation < 0:
            raise ValueError("Standard deviation cannot be negative")

    def get_safety_stock(self, service_level: float, lead_time: int = 1) -> float:
        from scipy.stats import norm

        if not 0 <= service_level <= 1:
            raise ValueError("service_level must be between 0 and 1")
        if lead_time < 0:
            raise ValueError("lead_time cannot be negative")

        z_score = float(norm.ppf(service_level))
        return z_score * float(self.std_deviation) * float(np.sqrt(lead_time))


@dataclass
class ProductionPlan:
    product_id: str
    line_id: str
    period: int
    quantity: float
    setup_required: bool = False


@dataclass
class ProcurementPlan:
    component_id: str
    period: int
    quantity: float


@dataclass
class InventoryState:
    item_id: str
    item_type: str  # 'product' | 'component'
    period: int
    quantity: float


@dataclass
class BackorderState:
    product_id: str
    period: int
    quantity: float


@dataclass
class SystemConstraints:
    total_storage_capacity: float
    planning_horizon: int
    service_level_target: float = 0.95

    def __post_init__(self) -> None:
        if self.total_storage_capacity <= 0:
            raise ValueError("Storage capacity must be positive")
        if self.planning_horizon <= 0:
            raise ValueError("Planning horizon must be positive")
        if not 0 <= self.service_level_target <= 1:
            raise ValueError("Service level must be between 0 and 1")


@dataclass
class SolverConfig:
    solver_name: str = "CBC"  # CBC | GLPK | GUROBI | CPLEX
    time_limit: int = 600
    mip_gap: float = 0.05
    threads: int = 4
    log_output: bool = False


@dataclass
class OptimizationResult:
    status: str
    solve_time: float
    objective_value: Optional[float] = None
    production_plans: List[ProductionPlan] = field(default_factory=list)
    procurement_plans: List[ProcurementPlan] = field(default_factory=list)
    inventory_states: List[InventoryState] = field(default_factory=list)
    backorders: List[BackorderState] = field(default_factory=list)
    kpis: Dict[str, float] = field(default_factory=dict)

    def is_optimal(self) -> bool:
        return self.status == "optimal"

    def is_feasible(self) -> bool:
        return self.status in {"optimal", "feasible"}


ForecastKey = Tuple[str, int]
ForecastDict = Dict[ForecastKey, DemandForecast]
