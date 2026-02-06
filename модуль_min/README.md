# Робочий мінімальний модуль оптимізації (модуль_min)

Цей модуль є **робочою мінімальною реалізацією** задачі з `Промт1.md`.

- `модуль1/` у цьому варіанті залишається **прототипом**.
- `модуль_min/` — **готовий до запуску**, якщо наявні необхідні CSV файли у директорії `data/`.

## 1. Структура

```
модуль_min/
  main.py
  requirements.txt
  models/
    __init__.py
  forecasting/
    __init__.py
    demand_forecaster.py
  optimization/
    __init__.py
    milp_model.py
  utils/
    __init__.py
    data_loader.py
    kpi_calculator.py
    result_exporter.py
```

## 2. Необхідні CSV файли (директорія `data/`)

### 2.1. `products.csv`

Обов’язкові колонки:
- `id`
- `name`
- `volume`
- `holding_cost`
- `stockout_penalty`

Опційні:
- `initial_inventory`

Приклад:
```csv
id,name,volume,holding_cost,stockout_penalty,initial_inventory
P001,Product 1,1.5,10,100,50
P002,Product 2,2.0,12,120,30
```

### 2.2. `components.csv`

Обов’язкові колонки:
- `id`
- `name`
- `volume`
- `holding_cost`
- `procurement_cost`
- `lead_time`

Опційні:
- `initial_inventory`

Приклад:
```csv
id,name,volume,holding_cost,procurement_cost,lead_time,initial_inventory
C001,Component 1,0.1,2,50,1,100
C002,Component 2,0.15,3,75,2,150
```

### 2.3. `production_lines.csv`

Обов’язкові колонки:
- `line_id`
- `name`
- `capacity_hours`

Приклад:
```csv
line_id,name,capacity_hours
L1,Line 1,160
L2,Line 2,160
```

### 2.4. `line_products.csv` (обов’язковий)

Цей файл задає **сумісність ліній з продуктами** та параметри виробництва.

Обов’язкові колонки:
- `line_id`
- `product_id`
- `production_time` — год/од (час виробництва 1 одиниці)

Опційні:
- `setup_cost` — витрати перемикання
- `min_batch` — мінімальна партія

Приклад:
```csv
line_id,product_id,production_time,setup_cost,min_batch
L1,P001,1.5,200,10
L1,P002,2.0,150,0
L2,P001,1.2,180,5
```

### 2.5. `bom.csv`

Обов’язкові колонки:
- `product_id`
- `component_id`
- `quantity`

Приклад:
```csv
product_id,component_id,quantity
P001,C001,5
P001,C002,3
P002,C001,2
```

### 2.6. `sales_history.csv`

Обов’язкові колонки:
- `date` (ISO, наприклад `2024-01-01`)
- `product_id`
- `quantity`

Приклад:
```csv
date,product_id,quantity
2024-01-01,P001,45
2024-01-08,P001,52
2024-01-01,P002,0
```

## 3. Налаштування параметрів

Основні параметри задаються у `main.py`:
- горизонт планування `planning_horizon`
- сервісний рівень `service_level_target`
- місткість складу `total_storage_capacity`
- конфіг solver-а `SolverConfig`

## 4. Як запускати

1. Створіть папку `data/` поруч із `main.py`.
2. Додайте туди CSV файли з розділу 2.
3. Запустіть `main.py`.

Результати будуть у `results/`:
- `production_plans.csv`
- `procurement_plans.csv`
- `inventory_levels.csv`
- `backorders.csv`
- `kpis.json`
