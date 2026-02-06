# Опис задачі оптимізації

## Мета
Задача полягає у побудові плану виробництва та закупівель у дискретному плановому горизонті з урахуванням обмежень потужностей і місткості складу, а також із забезпеченням заданого рівня сервісу через мінімальні запаси (safety stock).

Система оптимізує одночасно:
- обсяги виробництва готової продукції по лініях і періодах;
- обсяги закупівель компонентів по періодах;
- траєкторії запасів готової продукції та компонентів;
- рівні backorder (незадоволеного попиту), які допускаються, але штрафуються.

## Індекси та множини
- Періоди: `t = 1..T`, де `T = planning_horizon`.
- Продукти: `i ∈ I`.
- Компоненти: `j ∈ J`.
- Виробничі лінії: `l ∈ L`.

Сумісність (можливість виробництва продукту на лінії) задається таблицею `line_products.csv`.

## Вхідні дані
Вхідні дані надходять з CSV у каталозі `модуль_min/data`.

### Дані продуктів (`products.csv`)
Для кожного продукту `i`:
- `volume_i` — питомий обсяг на складі.
- `holding_cost_i` — витрати утримання запасу в період.
- `stockout_penalty_i` — штраф за backorder (за одиницю стану backorder на кінець періоду).
- `initial_inventory_i` — початковий запас.

### Дані компонентів (`components.csv`)
Для кожного компонента `j`:
- `volume_j` — питомий обсяг на складі.
- `holding_cost_j` — витрати утримання.
- `procurement_cost_j` — закупівельна вартість.
- `lead_time_j` — час постачання (у поточній MILP-постановці не використовується як обмеження).
- `initial_inventory_j` — початковий запас.

### Дані ліній (`production_lines.csv`)
Для кожної лінії `l`:
- `capacity_hours_l` — доступна потужність (годин) на період.

### Сумісності та норми часу (`line_products.csv`)
Для сумісних пар `(i, l)`:
- `production_time_{i,l}` — час виробництва 1 одиниці продукту `i` на лінії `l` (год/од).
- опційно:
  - `setup_cost_{i,l}` — витрати переналагодження;
  - `min_batch_{i,l}` — мінімальна партія.

### BOM (`bom.csv`)
Для кожного продукту `i` і компонента `j`:
- `bom_qty_{i,j}` — норма витрати компонента `j` на одиницю продукту `i`.

### Історія продажів (`sales_history.csv`)
Використовується для прогнозування попиту:
- `date`, `product_id`, `quantity`.

### Системні параметри
Параметри задаються в `main.py`:
- `planning_horizon` — довжина горизонту `T`.
- `service_level_target` — таргет рівня сервісу, використовується для safety stock.
- `total_storage_capacity` — загальна місткість складу (в одиницях обсягу).

## Прогноз попиту
Для кожного продукту `i` та періоду `t` формується прогноз `d_{i,t}` (expected_demand) і оцінка стандартного відхилення `σ_{i,t}`.

Підтримуються методи:
- moving average;
- exponential smoothing;
- Croston (для переривчастого попиту);
- naive;
- ensemble (усереднення кількох методів).

## Змінні рішення (MILP)
Поточна модель (`optimization/milp_model.py`) використовує неперервні змінні та частково бінарні.

- `q_{i,l,t} ≥ 0` — виробництво продукту `i` на лінії `l` в період `t`.
- `P_{j,t} ≥ 0` — закупівля компонента `j` в період `t`.
- `I^p_{i,t} ≥ 0` — запас продукту `i` на кінець періоду `t`.
- `I^c_{j,t} ≥ 0` — запас компонента `j` на кінець періоду `t`.
- `B_{i,t} ≥ 0` — стан backorder продукту `i` на кінець періоду `t`.

Додаткові бінарні:
- `y_{i,l,t} ∈ {0,1}` — чи “вибрано” продукт `i` на лінії `l` у період `t` (setup-логіка).
- `z_{i,l,t} ∈ {0,1}` — changeover для продукту `i` на лінії `l` у період `t` (використовується з другого періоду).

## Цільова функція
Мінімізуються сумарні витрати за горизонт:

- утримання запасів продуктів:
  - `Σ_{i,t} holding_cost_i · I^p_{i,t}`
- утримання запасів компонентів:
  - `Σ_{j,t} holding_cost_j · I^c_{j,t}`
- закупівлі:
  - `Σ_{j,t} procurement_cost_j · P_{j,t}`
- backorder:
  - `Σ_{i,t} stockout_penalty_i · B_{i,t}`
- changeover (setup_cost з `line_products.csv`):
  - `Σ_{i,l,t≥2} setup_cost_{i,l} · z_{i,l,t}`

## Основні обмеження

### 1) Баланс готової продукції з backorder
Для кожного продукту `i` і періоду `t` виконується баланс запасу:

- для `t = 1`:
  - `I^p_{i,1} = initial_inventory_i + Σ_l q_{i,l,1} - d_{i,1} + B_{i,1}`
- для `t > 1`:
  - `I^p_{i,t} = I^p_{i,t-1} + Σ_l q_{i,l,t} - d_{i,t} + B_{i,t} - B_{i,t-1}`

Додатково введено дефініційні обмеження, які не дозволяють backorder “вирости з повітря”:
- `B_{i,1} ≤ d_{i,1}`
- `B_{i,t} ≤ B_{i,t-1} + d_{i,t}`

### 2) Баланс компонентів (BOM/MRP)
Для кожного компонента `j` і періоду `t`:

- споживання компонента задається як
  - `cons_{j,t} = Σ_i bom_qty_{i,j} · Σ_l q_{i,l,t}`

- баланс запасу компонента:
  - для `t = 1`:
    - `I^c_{j,1} = initial_inventory_j + P_{j,1} - cons_{j,1}`
  - для `t > 1`:
    - `I^c_{j,t} = I^c_{j,t-1} + P_{j,t} - cons_{j,t}`

### 3) Обмеження потужностей ліній
Для кожної лінії `l` і періоду `t`:

- `Σ_i production_time_{i,l} · q_{i,l,t} ≤ capacity_hours_l`

### 4) Обмеження місткості складу
Для кожного періоду `t`:

- `Σ_i volume_i · I^p_{i,t} + Σ_j volume_j · I^c_{j,t} ≤ total_storage_capacity`

### 5) Setup / 1 продукт на лінію за період + мінімальні партії
Для кожної лінії `l` і періоду `t`:

- максимум один активний продукт:
  - `Σ_{i сумісні з l} y_{i,l,t} ≤ 1`

Зв’язок між `q` і `y`:
- `q_{i,l,t} ≤ M · y_{i,l,t}`
- якщо `min_batch_{i,l} > 0`:
  - `q_{i,l,t} ≥ min_batch_{i,l} · y_{i,l,t}`

Changeover:
- для `t > 1`:
  - `z_{i,l,t} ≥ y_{i,l,t} - y_{i,l,t-1}`

### 6) Safety stock для готової продукції
Для кожного продукту `i` і періоду `t`:

- `I^p_{i,t} ≥ SS_{i,t}`

де `SS_{i,t}` обчислюється з прогнозу (для готової продукції використовується `lead_time = 1`):
- `SS_{i,t} = z(service_level_target) · σ_{i,t} · sqrt(lead_time)`

## KPI
KPI обчислюються в `utils/kpi_calculator.py`.

Важливі визначення:
- `result.backorders` інтерпретується як **стан backorder на кінець періоду**.
- для метрик сервісу використовується **"новий backorder"** (сума приростів), а не сума станів по періодах.

Поточні KPI:
- `total_cost` — значення цільової функції.
- `total_expected_demand` — сумарний прогнозований попит за горизонт.
- `total_backorder` — сума станів `B_{i,t}` (інформативно як “накопичений стан”, але не як незадоволений попит).
- `total_new_backorder` — `Σ_i Σ_t max(B_{i,t} - B_{i,t-1}, 0)`.
- `end_backorder` — `Σ_i B_{i,T}`.
- `fill_rate` та `service_level` — `1 - total_new_backorder / total_expected_demand` (обмежено знизу 0).
- `capacity_utilization` — відношення сумарних використаних годин до сумарної доступної потужності (по всіх лініях і періодах).
- `max_line_utilization` — максимальне завантаження серед пар (лінія, період).
- `avg_utilization_used_lines` — середнє utilization по використаних лініях/періодах.
- `max_storage_used`, `storage_utilization` — максимум використаного обсягу складу та його відношення до місткості.


# Поточна реалізація

## Загальна структура модуля
Модуль `модуль_min` організований за етапами конвеєра:

- `main.py` — точка входу, що виконує повний цикл: завантаження даних → прогнозування → MILP → KPI → експорт.
- `utils/data_loader.py` — читання CSV та формування об’єктів моделей.
- `forecasting/demand_forecaster.py` — методи прогнозування попиту та автоматичний вибір.
- `optimization/milp_model.py` — MILP модель на PuLP.
- `utils/kpi_calculator.py` — розрахунок KPI.
- `utils/result_exporter.py` — експорт результатів у `results/*`.
- `visualize_results.py` — генерація HTML-звіту з візуалізаціями на Plotly.

## Точка входу (`main.py`)
`main.py`:
1) Визначає `data_dir` та `results_dir` як підкаталоги відносно директорії файлу.
2) Завантажує дані через `load_all_from_data_dir(data_dir)`.
3) Встановлює параметри:
   - `planning_horizon = 8`
   - `service_level_target = 0.95`
   - `total_storage_capacity = 60000.0`
4) Генерує прогнози попиту: `generate_forecasts_for_products(...)`.
5) Будує модель `ProductionInventoryOptimizer(...).build_model(demand_forecasts=forecasts)`.
6) Розв’язує MILP: `optimizer.solve()`.
7) Рахує KPI: `calculate_kpis(...)`.
8) Експортує результат: `export_results(...)`.

Додатково реалізовано механізм підбору місткості складу:
- функція `recommend_storage_capacity(...)` робить експоненційний пошук верхньої межі та бінарний пошук мінімальної місткості, що дає `optimal`.

## Завантаження даних (`utils/data_loader.py`)
`load_all_from_data_dir(data_dir)`:
- читає CSV: `products.csv`, `components.csv`, `production_lines.csv`, `line_products.csv`, `bom.csv`, `sales_history.csv`.
- перевіряє наявність потрібних колонок.
- перетворює рядки у `Product`, `Component`, `ProductionLine`.
- наповнює:
  - `ProductionLine.production_times_hours_per_unit` з `line_products.csv`;
  - `ProductionLine.setup_costs` і `ProductionLine.min_batch_sizes` (якщо колонки існують).
- формує BOM як `Dict[str, BillOfMaterials]`.

## Прогнозування (`forecasting/demand_forecaster.py`)
Побудовано інтерфейс `BaseForecaster` з методами `fit()` та `predict()`.

Реалізовані прогнозувачі:
- `MovingAverageForecaster`
- `ExponentialSmoothingForecaster`
- `CrostonForecaster`
- `NaiveForecaster`
- `EnsembleForecaster` (усереднення кількох прогнозів)

Прогноз повертається як словник `ForecastDict` з ключем `(product_id, period)`.

## MILP модель (`optimization/milp_model.py`)
Основний клас: `ProductionInventoryOptimizer`.

### Побудова моделі
`build_model(demand_forecasts)`:
- ініціалізує PuLP задачу мінімізації;
- створює змінні (production/procurement/inventory/backorder/setup/changeover);
- додає цільову функцію;
- додає обмеження:
  - баланс продуктів з backorder;
  - BOM баланс компонентів;
  - потужності;
  - місткість складу;
  - setup/мін-партії/changeover;
  - safety stock.

### Розв’язання
`solve()`:
- запускає solver (CBC за замовчуванням через `SolverConfig`).
- при `optimal` витягує рішення у структуру `OptimizationResult`.
- друкує діагностику (pre-solve та post-solve), включно з декомпозицією цільової функції та діагностикою backorder.

## KPI (`utils/kpi_calculator.py`)
Функція `calculate_kpis(...)`:
- обчислює `total_expected_demand` як суму `expected_demand` по всіх прогнозах.
- обчислює `total_new_backorder` як суму приростів стану backorder.
- обчислює `service_level`/`fill_rate` на основі `total_new_backorder`.
- обчислює utilization метрики та використання складу на основі `result.production_plans` і `result.inventory_states`.

## Експорт (`utils/result_exporter.py`)
`export_results(result, output_dir)` створює:
- `production_plans.csv`
- `procurement_plans.csv`
- `inventory_levels.csv`
- `backorders.csv`
- `kpis.json`

Вихідні файли зберігаються в:
- `results/current_capacity/` — для поточної місткості.
- `results/recommended_capacity/` — для сценарію рекомендованої місткості (якщо виконується).

## Візуалізація (`visualize_results.py`)
Скрипт `visualize_results.py` генерує HTML-звіт у `results/current_capacity/plots/visual_report.html`.

Звіт містить вкладки (Plotly):
- `KPI` — таблиця KPI.
- `Backorders` — backorder по періодах (stacked).
- `Inventory` — динаміка запасів топ-N продуктів.
- `Capacity heatmap` — heatmap utilization (top ліній за max util).
- `Procurement` — закупівлі топ-N компонентів за вартістю.
- `Storage start/end` — treemap обсягу складу на початок і кінець горизонту.
- `Storage over time` — динаміка загального обсягу (products/components/total) + розподіл top-N по періодах.
- `Storage by step` — анімована treemap зі слайдером по періодах, яка показує:
  - "Початок" періоду `t` (стан на кінець `t-1`, а для `t=1` — initial_inventory);
  - "Кінець" періоду `t` (стан з `inventory_levels.csv` для `t`).


## Вхідні/вихідні артефакти (коротко)
- Вхід:
  - `data/products.csv`
  - `data/components.csv`
  - `data/production_lines.csv`
  - `data/line_products.csv`
  - `data/bom.csv`
  - `data/sales_history.csv`
- Вихід:
  - `results/*/production_plans.csv`
  - `results/*/procurement_plans.csv`
  - `results/*/inventory_levels.csv`
  - `results/*/backorders.csv`
  - `results/*/kpis.json`
  - `results/*/plots/visual_report.html`
