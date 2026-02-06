"""
Моделі даних для системи оптимізації виробництва та запасів
"""
from dataclasses import dataclass, field
from typing import List, Dict, Optional
import numpy as np
from datetime import datetime


@dataclass
class Product:
    """Модель готового продукту"""
    id: str
    name: str
    volume: float  # об'єм одиниці (м³)
    holding_cost: float  # витрати на утримання за період (грн/од./період)
    stockout_penalty: float  # штраф за незадоволений попит (грн/од.)
    initial_inventory: float = 0.0
    min_inventory: float = 0.0
    max_inventory: Optional[float] = None
    
    def __post_init__(self):
        """Валідація параметрів"""
        if self.volume <= 0:
            raise ValueError(f"Product {self.id}: volume must be positive")
        if self.holding_cost < 0:
            raise ValueError(f"Product {self.id}: holding_cost cannot be negative")
        if self.stockout_penalty < 0:
            raise ValueError(f"Product {self.id}: stockout_penalty cannot be negative")


@dataclass
class Component:
    """Модель компонента/сировини"""
    id: str
    name: str
    volume: float  # об'єм одиниці (м³)
    holding_cost: float  # витрати на утримання за період (грн/од./період)
    procurement_cost: float  # вартість закупівлі (грн/од.)
    lead_time: int  # час постачання (періоди)
    initial_inventory: float = 0.0
    min_order_quantity: float = 0.0
    supplier: Optional[str] = None
    
    def __post_init__(self):
        """Валідація параметрів"""
        if self.volume <= 0:
            raise ValueError(f"Component {self.id}: volume must be positive")
        if self.procurement_cost < 0:
            raise ValueError(f"Component {self.id}: procurement_cost cannot be negative")
        if self.lead_time < 0:
            raise ValueError(f"Component {self.id}: lead_time cannot be negative")


@dataclass
class BOMEntry:
    """Запис у специфікації (Bill of Materials)"""
    component_id: str
    quantity: float  # кількість компонента на одиницю продукту
    
    def __post_init__(self):
        if self.quantity <= 0:
            raise ValueError(f"BOM quantity must be positive, got {self.quantity}")


@dataclass
class BillOfMaterials:
    """Специфікація продукту (Bill of Materials)"""
    product_id: str
    components: List[BOMEntry] = field(default_factory=list)
    
    def add_component(self, component_id: str, quantity: float):
        """Додати компонент до специфікації"""
        self.components.append(BOMEntry(component_id, quantity))
    
    def get_component_quantity(self, component_id: str) -> float:
        """Отримати кількість компонента для продукту"""
        for entry in self.components:
            if entry.component_id == component_id:
                return entry.quantity
        return 0.0
    
    def to_dict(self) -> Dict[str, float]:
        """Конвертувати у словник {component_id: quantity}"""
        return {entry.component_id: entry.quantity for entry in self.components}


@dataclass
class ProductionLine:
    """Модель виробничої лінії"""
    id: str
    name: str
    capacity_hours: float  # доступна потужність (годин за період)
    compatible_products: List[str]  # список продуктів, які можна виробляти
    production_rates: Dict[str, float]  # час виробництва одиниці продукту {product_id: hours/unit}
    setup_costs: Dict[str, float] = field(default_factory=dict)  # витрати на перемикання {product_id: cost}
    min_batch_sizes: Dict[str, float] = field(default_factory=dict)  # мінімальні партії {product_id: quantity}
    
    def __post_init__(self):
        """Валідація параметрів"""
        if self.capacity_hours <= 0:
            raise ValueError(f"Line {self.id}: capacity must be positive")
        
        # Перевірка узгодженості продуктів
        for product_id in self.compatible_products:
            if product_id not in self.production_rates:
                raise ValueError(f"Line {self.id}: no production rate for product {product_id}")
    
    def can_produce(self, product_id: str) -> bool:
        """Чи може лінія виробляти даний продукт"""
        return product_id in self.compatible_products
    
    def get_production_time(self, product_id: str, quantity: float) -> float:
        """Розрахувати час виробництва"""
        if not self.can_produce(product_id):
            raise ValueError(f"Line {self.id} cannot produce product {product_id}")
        return self.production_rates[product_id] * quantity


@dataclass
class DemandForecast:
    """Прогноз попиту"""
    product_id: str
    period: int
    expected_demand: float  # очікуваний попит E[D]
    std_deviation: float  # стандартне відхилення σ
    lower_bound: Optional[float] = None  # нижня межа довірчого інтервалу
    upper_bound: Optional[float] = None  # верхня межа довірчого інтервалу
    confidence_level: float = 0.95
    forecast_method: Optional[str] = None
    forecast_date: Optional[datetime] = None
    
    def __post_init__(self):
        """Валідація та розрахунок меж"""
        if self.expected_demand < 0:
            raise ValueError("Expected demand cannot be negative")
        if self.std_deviation < 0:
            raise ValueError("Standard deviation cannot be negative")
        
        # Розрахунок довірчих інтервалів якщо не задані
        if self.lower_bound is None or self.upper_bound is None:
            from scipy.stats import norm
            z_score = norm.ppf((1 + self.confidence_level) / 2)
            self.lower_bound = max(0, self.expected_demand - z_score * self.std_deviation)
            self.upper_bound = self.expected_demand + z_score * self.std_deviation
    
    def get_safety_stock(self, service_level: float = 0.95, lead_time: int = 1) -> float:
        """Розрахунок страхового запасу"""
        from scipy.stats import norm
        z_score = norm.ppf(service_level)
        return z_score * self.std_deviation * np.sqrt(lead_time)


@dataclass
class ProductionPlan:
    """План виробництва (результат оптимізації)"""
    product_id: str
    line_id: str
    period: int
    quantity: float
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    setup_required: bool = False
    
    def __post_init__(self):
        if self.quantity < 0:
            raise ValueError("Production quantity cannot be negative")


@dataclass
class ProcurementPlan:
    """План закупівель компонентів"""
    component_id: str
    period: int
    quantity: float
    order_date: Optional[datetime] = None
    expected_delivery: Optional[datetime] = None
    supplier: Optional[str] = None
    
    def __post_init__(self):
        if self.quantity < 0:
            raise ValueError("Procurement quantity cannot be negative")


@dataclass
class InventoryState:
    """Стан запасів"""
    item_id: str  # product_id або component_id
    item_type: str  # 'product' або 'component'
    period: int
    quantity: float
    safety_stock: float = 0.0
    
    def __post_init__(self):
        if self.item_type not in ['product', 'component']:
            raise ValueError("item_type must be 'product' or 'component'")
        if self.quantity < 0:
            raise ValueError("Inventory quantity cannot be negative")
    
    def is_below_safety_stock(self) -> bool:
        """Чи нижче рівень безпечного запасу"""
        return self.quantity < self.safety_stock


@dataclass
class SystemConstraints:
    """Глобальні обмеження системи"""
    total_storage_capacity: float  # загальна місткість складу (м³)
    planning_horizon: int  # горизонт планування (кількість періодів)
    service_level_target: float = 0.95  # цільовий рівень обслуговування
    max_backorder_periods: int = 2  # максимальна кількість періодів незадоволеного попиту
    
    def __post_init__(self):
        if self.total_storage_capacity <= 0:
            raise ValueError("Storage capacity must be positive")
        if self.planning_horizon <= 0:
            raise ValueError("Planning horizon must be positive")
        if not 0 <= self.service_level_target <= 1:
            raise ValueError("Service level must be between 0 and 1")


@dataclass
class OptimizationResult:
    """Результат оптимізації"""
    status: str  # 'optimal', 'feasible', 'infeasible', 'unbounded', 'error'
    objective_value: Optional[float] = None
    production_plans: List[ProductionPlan] = field(default_factory=list)
    procurement_plans: List[ProcurementPlan] = field(default_factory=list)
    inventory_states: List[InventoryState] = field(default_factory=list)
    kpis: Dict[str, float] = field(default_factory=dict)
    solve_time: Optional[float] = None
    solver_output: Optional[str] = None
    
    def is_optimal(self) -> bool:
        """Чи оптимальне рішення"""
        return self.status == 'optimal'
    
    def is_feasible(self) -> bool:
        """Чи допустиме рішення"""
        return self.status in ['optimal', 'feasible']
    
    def get_kpi(self, kpi_name: str) -> Optional[float]:
        """Отримати значення KPI"""
        return self.kpis.get(kpi_name)
    
    def add_kpi(self, kpi_name: str, value: float):
        """Додати KPI"""
        self.kpis[kpi_name] = value


# Допоміжні класи для конфігурації

@dataclass
class SolverConfig:
    """Конфігурація solver-а"""
    solver_name: str = 'CBC'  # 'CBC', 'GLPK', 'GUROBI', 'CPLEX'
    time_limit: int = 3600  # секунди
    mip_gap: float = 0.01  # 1% gap
    threads: int = 4
    log_output: bool = True
    warm_start: bool = False


@dataclass
class ForecastConfig:
    """Конфігурація прогнозування"""
    method: str = 'ensemble'  # 'arima', 'prophet', 'ml', 'ensemble'
    confidence_level: float = 0.95
    seasonal_periods: Optional[int] = None
    use_external_regressors: bool = False
    forecast_horizon: int = 12
