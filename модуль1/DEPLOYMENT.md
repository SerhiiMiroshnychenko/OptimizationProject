# 🎯 ІНСТРУКЦІЯ З РОЗГОРТАННЯ ТА ВИКОРИСТАННЯ

## 📦 Що ви отримали

Комплексна система оптимізації виробництва та запасів, яка включає:

### 1. Математичну модель (Theory)
- **Локація**: `docs/mathematical_model.md`
- Повне формулювання задачі MILP
- Всі обмеження та змінні
- Методи розв'язання для різних масштабів

### 2. Програмну реалізацію (Code)
- **Мова**: Python 3.8+
- **Основні модулі**:
  - `models/` - класи даних
  - `optimization/` - MILP алгоритми
  - `forecasting/` - прогнозування попиту
  - `utils/` - візуалізація та аналіз

### 3. Архітектуру системи (Design)
- **Локація**: `docs/architecture.md`
- Модульна структура
- Потоки даних
- Інтеграційні інтерфейси
- Технологічний стек

### 4. Документацію та приклади
- `README.md` - повний опис
- `QUICKSTART.md` - швидкий старт
- `main.py` - робочий приклад
- `examples/` - додаткові кейси

## 🚀 КРОК ЗА КРОКОМ: Початок роботи

### Крок 1: Підготовка середовища (5 хвилин)

```bash
# Перейти в директорію проєкту
cd production_optimization

# Створити віртуальне середовище
python -m venv venv

# Активувати (Linux/Mac)
source venv/bin/activate

# Активувати (Windows)
venv\Scripts\activate

# Встановити залежності
pip install -r requirements.txt
```

### Крок 2: Перевірка установки (2 хвилини)

```bash
# Перевірити PuLP (основний solver)
python -c "import pulp; print('PuLP встановлено:', pulp.__version__)"

# Перевірити всі залежності
python -c "import numpy, pandas, scipy, matplotlib, seaborn; print('Всі бібліотеки OK')"
```

### Крок 3: Запуск демо-системи (10-15 хвилин)

```bash
# Запустити повний приклад
python main.py

# Очікуваний результат:
# - Створення тестових даних (50 продуктів, 100 компонентів, 5 ліній)
# - Прогнозування попиту
# - Побудова MILP моделі (~2000 змінних)
# - Розв'язання задачі (2-10 хвилин залежно від потужності)
# - Генерація звітів та графіків
```

**Результати будуть у** `results/`:
- CSV файли з планами
- PNG графіки візуалізації

### Крок 4: Адаптація під ваші дані (30+ хвилин)

#### 4.1. Підготуйте CSV файли з вашими даними:

**products.csv**:
```csv
id,name,volume,holding_cost,stockout_penalty,initial_inventory
P001,Product 1,1.5,10,100,50
P002,Product 2,2.0,12,120,30
```

**components.csv**:
```csv
id,name,volume,holding_cost,procurement_cost,lead_time,initial_inventory
C001,Component 1,0.1,2,50,1,100
C002,Component 2,0.15,3,75,2,150
```

**production_lines.csv**:
```csv
line_id,name,capacity_hours
L1,Line 1,160
L2,Line 2,160
```

**bom.csv** (Bill of Materials):
```csv
product_id,component_id,quantity
P001,C001,5
P001,C002,3
P002,C001,2
P002,C002,8
```

**sales_history.csv**:
```csv
date,product_id,quantity
2024-01-01,P001,45
2024-01-08,P001,52
```

#### 4.2. Завантажте дані у систему:

```python
import pandas as pd
from models import Product, Component, ProductionLine, BillOfMaterials

# Завантаження продуктів
products_df = pd.read_csv('products.csv')
products = [
    Product(
        id=row['id'],
        name=row['name'],
        volume=row['volume'],
        holding_cost=row['holding_cost'],
        stockout_penalty=row['stockout_penalty'],
        initial_inventory=row.get('initial_inventory', 0)
    )
    for _, row in products_df.iterrows()
]

# Аналогічно для інших даних...
```

### Крок 5: Налаштування параметрів

Створіть `config/my_config.yaml`:

```yaml
system:
  planning_horizon: 8      # Кількість періодів (тижні)
  service_level: 0.95      # 95% рівень сервісу
  storage_capacity: 500    # м³ складу

solver:
  name: CBC               # CBC (безкоштовний) або GUROBI/CPLEX
  time_limit: 600         # 10 хвилин максимум
  mip_gap: 0.05          # 5% gap
  threads: 4

forecasting:
  method: ensemble        # або 'arima', 'exponential_smoothing'
  confidence_level: 0.95
  auto_select: true
```

## 🎓 Рекомендації для різних масштабів

### Мала система (< 10 продуктів, 1-2 лінії)

```python
solver_config = SolverConfig(
    solver_name='CBC',      # Безкоштовний solver
    time_limit=60,          # 1 хвилина
    mip_gap=0.01           # 1% - можна точний розв'язок
)

constraints = SystemConstraints(
    planning_horizon=4      # 4 тижні достатньо
)
```

**Очікуваний час**: 10-60 секунд

### Середня система (10-50 продуктів, 3-5 ліній)

```python
solver_config = SolverConfig(
    solver_name='CBC',      # Або SCIP
    time_limit=300,         # 5 хвилин
    mip_gap=0.03           # 3% gap
)

constraints = SystemConstraints(
    planning_horizon=8      # 8 тижнів
)
```

**Очікуваний час**: 2-10 хвилин

### Велика система (50+ продуктів, 5+ ліній) ⭐

```python
# РЕКОМЕНДОВАНО: Gurobi або CPLEX (академічна ліцензія безкоштовна!)
solver_config = SolverConfig(
    solver_name='GUROBI',   
    time_limit=1800,        # 30 хвилин
    mip_gap=0.05,          # 5% gap прийнятний
    threads=8
)

constraints = SystemConstraints(
    planning_horizon=8      # 8 тижнів
)

# Використовуйте Rolling Horizon
from optimization.decomposition import RollingHorizonOptimizer
rh_optimizer = RollingHorizonOptimizer(
    horizon=12,
    execution_window=2
)
```

**Очікуваний час**: 10-30 хвилин

## 🔧 Типові проблеми та рішення

### Проблема 1: "Infeasible solution" (Немає допустимого рішення)

**Причини**:
- Недостатня виробнича потужність
- Недостатній склад
- Надто жорсткі обмеження на страхові запаси

**Рішення**:
```python
# 1. Збільшити потужності
line.capacity_hours = 200  # було 160

# 2. Розширити склад
constraints.total_storage_capacity = 700  # було 500

# 3. Послабити service level
constraints.service_level_target = 0.90  # було 0.95
```

### Проблема 2: Довге розв'язання (> 1 години)

**Рішення**:
```python
# 1. Збільшити gap
solver_config.mip_gap = 0.10  # 10% gap

# 2. Зменшити горизонт
constraints.planning_horizon = 4  # було 8

# 3. Використати Rolling Horizon
# (див. приклад вище)

# 4. Встановити Gurobi/CPLEX
pip install gurobipy
```

### Проблема 3: Погані прогнози

**Рішення**:
```python
# 1. Більше історичних даних (мінімум 13 тижнів)
# 2. Використати ensemble
from forecasting import EnsembleForecaster

forecaster = EnsembleForecaster(
    product_id=product_id,
    methods=['moving_average', 'exponential_smoothing', 'croston']
)

# 3. Для переривчастого попиту використовуйте Croston
from forecasting import CrostonForecaster
```

## 📊 Інтерпретація результатів

### Оптимальний розв'язок (status='optimal')
✅ Знайдено найкраще рішення в межах gap
- Використовуйте результат без змін
- Впроваджуйте плани виробництва та закупівель

### Допустимий розв'язок (status='feasible')
⚠️ Знайдено допустиме, але не гарантовано оптимальне
- Прийнятно для великих систем
- Якщо gap < 10%, можна використовувати
- Можна спробувати збільшити time_limit

### Недопустимий (status='infeasible')
❌ Не існує рішення з поточними обмеженнями
- Див. "Проблема 1" вище
- Перегляньте обмеження
- Можливо, неузгодженість даних

## 🎯 Наступні кроки

### Рівень 1: Базове використання (Перший тиждень)
1. ✅ Запустити main.py
2. ✅ Зрозуміти структуру результатів
3. ✅ Завантажити свої дані
4. ✅ Отримати перший план

### Рівень 2: Налаштування (Перший місяць)
1. Експериментувати з параметрами
2. Порівнювати різні методи прогнозування
3. Аналізувати KPI
4. Налаштувати візуалізації

### Рівень 3: Інтеграція (2-3 місяці)
1. Інтеграція з ERP/MES
2. Автоматизація завантаження даних
3. Щотижневе автоматичне планування
4. Dashboard для моніторингу

### Рівень 4: Розширення (6+ місяців)
1. Додати нові обмеження (якість, енергія, CO₂)
2. Multi-objective optimization
3. Scenario analysis
4. Real-time replanning

## 📚 Додаткові ресурси

### Документація
- `docs/mathematical_model.md` - Математика
- `docs/architecture.md` - Архітектура
- `README.md` - Детальний опис
- `QUICKSTART.md` - Швидкий старт

### Навчальні матеріали
- Книга: Silver, E.A. "Inventory Management"
- Курс: "Operations Research" (Coursera)
- Solver docs: https://www.gurobi.com/documentation/

### Спільнота
- PuLP documentation: https://coin-or.github.io/pulp/
- OR-Tools: https://developers.google.com/optimization
- StackOverflow: тег [mixed-integer-programming]

## 🆘 Підтримка

**Email**: [ваш email для підтримки]  
**Issues**: [GitHub Issues якщо є]  
**Wiki**: [посилання на Wiki якщо є]

## 🎉 Успіхів!

Ви маєте повнофункціональну систему оптимізації. Починайте з малого, експериментуйте, та поступово адаптуйте під свої потреби!

**Пам'ятайте**: 
- Почніть з простого прикладу
- Перевіряйте результати на малих даних
- Поступово збільшуйте складність
- Документуйте свої налаштування

---

**Версія документа**: 1.0  
**Дата**: Лютий 2026  
**Статус**: Production Ready ✅
