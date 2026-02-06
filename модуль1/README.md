# Система Оптимізації Виробництва та Запасів

Комплексна система для оптимізації багаторівневої виробничо-складської системи з обмеженими ресурсами. Підтримує великомасштабні системи (50+ продуктів, 100+ компонентів, 5+ виробничих ліній).

## 📋 Зміст

- [Огляд](#огляд)
- [Можливості](#можливості)
- [Встановлення](#встановлення)
- [Швидкий старт](#швидкий-старт)
- [Детальна документація](#детальна-документація)
- [Приклади використання](#приклади-використання)
- [Архітектура](#архітектура)
- [API Reference](#api-reference)
- [FAQ](#faq)

## 🎯 Огляд

Система розв'язує складну задачу змішаного цілочисельного програмування (MILP) для:
- Планування виробництва на декількох лініях
- Управління запасами готової продукції та компонентів
- Оптимізації закупівель з урахуванням lead time
- Мінімізації сукупних витрат при дотриманні рівня сервісу

### Ключові характеристики:
- **Масштабованість**: підтримка 50+ продуктів, 100+ компонентів, 5+ ліній
- **Стохастичний попит**: робота з нестаціонарним та переривчастим попитом
- **Flexible manufacturing**: можливість виробництва різних продуктів на одній лінії
- **BOM підтримка**: багаторівнева структура компонентів
- **Обмеження ресурсів**: врахування складської місткості та виробничих потужностей

## ✨ Можливості

### Прогнозування попиту
- Множинні методи: Moving Average, Exponential Smoothing, Croston
- Автоматичний вибір найкращого методу на основі валідації
- Спеціалізована обробка переривчастого попиту
- Ансамблеві прогнози для підвищення точності
- Квантифікація невизначеності (довірчі інтервали)

### Оптимізація
- MILP формулювання з підтримкою різних solver-ів
- Декомпозиційні методи для великих систем
- Rolling horizon approach
- Страхові запаси з гарантіями сервісного рівня
- Оптимізація setup/changeover витрат

### Візуалізація та аналіз
- Календарні плани виробництва
- Динаміка запасів
- Heatmap використання потужностей
- Порівняння попиту та виробництва
- Декомпозиція витрат
- Діаграми Ганта

## 🚀 Встановлення

### Базова установка

```bash
# Клонування репозиторію
git clone <repository-url>
cd production_optimization

# Створення віртуального середовища
python -m venv venv
source venv/bin/activate  # для Windows: venv\Scripts\activate

# Встановлення залежностей
pip install -r requirements.txt
```

### Встановлення з комерційними solver-ами

Для кращої продуктивності на великих системах:

```bash
# Gurobi (потребує ліцензії)
pip install gurobipy

# CPLEX (потребує ліцензії)
pip install cplex
```

Академічні ліцензії доступні безкоштовно:
- Gurobi: https://www.gurobi.com/academia/
- CPLEX: https://www.ibm.com/academic/

### Перевірка установки

```bash
python -c "import pulp; print(pulp.pulpTestAll())"
```

## 🎬 Швидкий старт

### Базовий приклад

```python
from models import Product, Component, ProductionLine, BillOfMaterials
from models import SystemConstraints, SolverConfig
from optimization.milp_model import ProductionInventoryOptimizer

# 1. Визначення продуктів
products = [
    Product(id="P001", name="Product 1", volume=1.0, 
            holding_cost=10, stockout_penalty=100)
]

# 2. Визначення компонентів
components = [
    Component(id="C001", name="Component 1", volume=0.1,
              holding_cost=2, procurement_cost=50, lead_time=1)
]

# 3. Визначення виробничих ліній
lines = [
    ProductionLine(id="L1", name="Line 1", capacity_hours=160,
                   compatible_products=["P001"],
                   production_rates={"P001": 1.5})
]

# 4. BOM
bom = {
    "P001": BillOfMaterials(product_id="P001", 
                           components=[("C001", 5)])
}

# 5. Обмеження системи
constraints = SystemConstraints(
    total_storage_capacity=100,
    planning_horizon=4,
    service_level_target=0.95
)

# 6. Конфігурація solver-а
solver_config = SolverConfig(solver_name='CBC', time_limit=300)

# 7. Створення оптимізатора
optimizer = ProductionInventoryOptimizer(
    products=products,
    components=components,
    production_lines=lines,
    bom=bom,
    constraints=constraints,
    solver_config=solver_config
)

# 8. Прогнози (спрощений приклад)
from models import DemandForecast
forecasts = {
    ("P001", 1): DemandForecast("P001", 1, expected_demand=50, std_deviation=10),
    ("P001", 2): DemandForecast("P001", 2, expected_demand=60, std_deviation=12),
    # ... інші періоди
}

# 9. Побудова та розв'язання моделі
model = optimizer.build_model(forecasts)
result = optimizer.solve()

# 10. Аналіз результатів
if result.is_optimal():
    print(f"Оптимальні витрати: {result.objective_value:.2f}")
    print(f"Виробничих планів: {len(result.production_plans)}")
```

### Запуск повного прикладу

```bash
python main.py
```

Це запустить повний цикл оптимізації для великої системи (50 продуктів, 100 компонентів, 5 ліній).

## 📚 Детальна документація

### Математична модель

Детальне формулювання задачі знаходиться у `docs/mathematical_model.md`:
- Множини та індекси
- Параметри системи
- Змінні рішення
- Цільова функція
- Система обмежень
- Модифікації для стохастичного випадку

### Архітектура системи

Опис компонентів та структури у `docs/architecture.md`:
- Модульна структура
- Потік даних
- Інтеграційні інтерфейси
- Технологічний стек

## 💡 Приклади використання

### 1. Прогнозування попиту

```python
from forecasting.demand_forecaster import generate_forecasts_for_products
import pandas as pd

# Завантаження історичних даних
sales_df = pd.read_csv('sales_history.csv')

# Автоматична генерація прогнозів
forecasts = generate_forecasts_for_products(
    historical_sales=sales_df,
    horizon=8,
    auto_select=True
)
```

### 2. Налаштування solver-а

```python
# Використання Gurobi
solver_config = SolverConfig(
    solver_name='GUROBI',
    time_limit=3600,
    mip_gap=0.01,
    threads=8
)

# Використання CBC (відкритий)
solver_config = SolverConfig(
    solver_name='CBC',
    time_limit=600,
    mip_gap=0.05
)
```

### 3. Rolling Horizon

```python
from optimization.decomposition import RollingHorizonOptimizer

rh_optimizer = RollingHorizonOptimizer(
    horizon=12,
    execution_window=2
)

result = rh_optimizer.optimize_iteratively(data)
```

### 4. Експорт результатів

```python
# Експорт у CSV
result.production_plans_to_csv('production_plan.csv')
result.procurement_plans_to_csv('procurement_plan.csv')

# Експорт у Excel
result.to_excel('optimization_results.xlsx')
```

### 5. Візуалізація

```python
from utils.visualization import plot_results

plot_results(result, forecasts, save_path='./results')
```

## 🏗️ Архітектура

```
production_optimization/
│
├── models/              # Моделі даних
│   └── __init__.py      # Product, Component, ProductionLine, etc.
│
├── optimization/        # Оптимізаційні алгоритми
│   ├── milp_model.py   # MILP формулювання
│   ├── solver.py       # Solver інтерфейси
│   └── decomposition.py
│
├── forecasting/         # Прогнозування
│   ├── demand_forecaster.py
│   └── ensemble_forecaster.py
│
├── utils/               # Допоміжні функції
│   ├── visualization.py
│   ├── kpi_calculator.py
│   └── data_loader.py
│
├── docs/                # Документація
│   ├── mathematical_model.md
│   └── architecture.md
│
└── main.py             # Головний файл
```

## 📊 KPI та метрики

Система автоматично розраховує:

- **Service Level**: % задоволеного попиту
- **Capacity Utilization**: використання виробничих потужностей
- **Inventory Turnover**: оборотність запасів
- **Stockout Rate**: частота дефіциту
- **Total Cost**: сукупні витрати з декомпозицією

## ⚙️ Конфігурація

### Файл конфігурації (YAML)

```yaml
# config/default_config.yaml

system:
  planning_horizon: 8
  service_level: 0.95
  storage_capacity: 500

solver:
  name: CBC
  time_limit: 300
  mip_gap: 0.05
  threads: 4

forecasting:
  method: ensemble
  confidence_level: 0.95
  auto_select: true
```

### Завантаження конфігурації

```python
import yaml

with open('config/default_config.yaml') as f:
    config = yaml.safe_load(f)
```

## 🔧 Налаштування для різних сценаріїв

### Малі системи (< 10 продуктів)
- Solver: CBC або GLPK
- Точне розв'язання без декомпозиції
- Time limit: 60-300 секунд

### Середні системи (10-50 продуктів)
- Solver: CBC, SCIP або комерційні
- Можлива часова декомпозиція
- Time limit: 300-1800 секунд

### Великі системи (50+ продуктів)
- Solver: Gurobi або CPLEX (рекомендовано)
- Rolling horizon обов'язковий
- Продуктова декомпозиція
- Time limit: 1800-3600 секунд

## 🐛 Відлагодження

### Увімкнення детальних логів

```python
import logging

logging.basicConfig(level=logging.DEBUG)
```

### Діагностика проблем

```python
# Перевірка допустимості даних
from utils.validators import validate_system_data

issues = validate_system_data(products, components, lines, bom)
if issues:
    for issue in issues:
        print(f"⚠️ {issue}")
```

## 📈 Оптимізація продуктивності

### Зменшення розмірності задачі
1. Фіксація рішень для ближніх періодів
2. Агрегація продуктів зі схожими характеристиками
3. Видалення неактивних продуктів/компонентів

### Warm start
```python
solver_config = SolverConfig(
    solver_name='GUROBI',
    warm_start=True
)

# Використання попереднього розв'язку
optimizer.set_initial_solution(previous_result)
```

## 🤝 Внесок та розвиток

Ця система є базовою реалізацією. Можливі напрямки розвитку:

1. **Інтеграція з ERP**: REST API для інтеграції
2. **Реальний час**: онлайн моніторинг виконання
3. **Machine Learning**: прогнозування на основі deep learning
4. **Розподілені обчислення**: паралелізація для дуже великих систем
5. **Веб-інтерфейс**: Streamlit або Dash dashboard

## 📞 Підтримка

При виникненні проблем:
1. Перевірте документацію у `docs/`
2. Запустіть тести: `pytest tests/`
3. Перегляньте приклади у `examples/`

## 📝 Ліцензія

MIT License - вільне використання для комерційних та наукових цілей.

## 🎓 Цитування

Якщо використовуєте цю систему в наукових дослідженнях, посилайтесь на:
- Базову теорію: Silver, E. A., et al. "Inventory management and production planning and scheduling"
- MILP підхід: Pochet, Y., & Wolsey, L. A. "Production planning by mixed integer programming"

## 🔮 Roadmap

- [ ] Підтримка багатоетапних BOM
- [ ] Інтеграція з IoT сенсорами
- [ ] Predictive maintenance
- [ ] Cloud deployment (AWS/Azure/GCP)
- [ ] GraphQL API
- [ ] Real-time dashboard

---

**Версія**: 1.0.0  
**Останнє оновлення**: Лютий 2026  
**Автори**: [Ваше ім'я]  
**Контакт**: [email]
