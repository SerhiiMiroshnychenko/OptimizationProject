# ШВИДКИЙ СТАРТ

## Установка за 3 кроки

### 1. Встановити Python залежності
```bash
pip install -r requirements.txt
```

### 2. Запустити демо
```bash
python main.py
```

### 3. Переглянути результати
Результати будуть у директорії `results/`:
- `production_plans.csv` - план виробництва
- `procurement_plans.csv` - план закупівель
- `inventory_levels.csv` - рівні запасів
- Графіки у форматі PNG

## Базовий приклад (5 хвилин)

```python
# 1. Імпорт необхідних модулів
from models import *
from optimization.milp_model import ProductionInventoryOptimizer

# 2. Створити продукт
product = Product(
    id="P001",
    name="Мій продукт",
    volume=1.0,           # 1 м³
    holding_cost=10,      # 10 грн/од./період
    stockout_penalty=100  # 100 грн штрафу
)

# 3. Створити компонент
component = Component(
    id="C001",
    name="Компонент 1",
    volume=0.1,
    holding_cost=2,
    procurement_cost=50,
    lead_time=1
)

# 4. Створити лінію
line = ProductionLine(
    id="L1",
    name="Лінія 1",
    capacity_hours=160,
    compatible_products=["P001"],
    production_rates={"P001": 1.5}  # 1.5 год/од
)

# 5. BOM (специфікація)
bom = BillOfMaterials(product_id="P001")
bom.add_component("C001", quantity=5)  # 5 од компонента на продукт

# 6. Прогноз попиту
forecast = DemandForecast(
    product_id="P001",
    period=1,
    expected_demand=50,
    std_deviation=10
)

# 7. Створити оптимізатор
optimizer = ProductionInventoryOptimizer(
    products=[product],
    components=[component],
    production_lines=[line],
    bom={"P001": bom},
    constraints=SystemConstraints(
        total_storage_capacity=100,
        planning_horizon=4
    ),
    solver_config=SolverConfig()
)

# 8. Розв'язати
forecasts = {("P001", i): forecast for i in range(1, 5)}
model = optimizer.build_model(forecasts)
result = optimizer.solve()

# 9. Результат
print(f"Статус: {result.status}")
print(f"Витрати: {result.objective_value:.2f} грн")
```

## Що далі?

1. **Власні дані**: Завантажте свої CSV файли
2. **Налаштування**: Змініть параметри у `config/default_config.yaml`
3. **Прогнозування**: Використайте `forecasting` модуль для своїх даних
4. **Візуалізація**: Експериментуйте з `utils.visualization`

## Типові задачі

### Завантажити дані з CSV
```python
import pandas as pd

# Продукти
products_df = pd.read_csv('my_products.csv')
products = [
    Product(
        id=row['id'],
        name=row['name'],
        volume=row['volume'],
        holding_cost=row['holding_cost'],
        stockout_penalty=row['penalty']
    )
    for _, row in products_df.iterrows()
]
```

### Змінити solver
```python
# Для великих задач використовуйте Gurobi
solver_config = SolverConfig(
    solver_name='GUROBI',
    time_limit=3600,
    mip_gap=0.01
)
```

### Експорт результатів
```python
# У Excel
result_df = pd.DataFrame([
    vars(plan) for plan in result.production_plans
])
result_df.to_excel('plan.xlsx', index=False)
```

## Підтримка

- Документація: `docs/`
- Приклади: `examples/`
- Помилки: перевірте `pytest tests/`

## Ресурси

- [Математична модель](docs/mathematical_model.md)
- [Архітектура](docs/architecture.md)
- [README](README.md)
