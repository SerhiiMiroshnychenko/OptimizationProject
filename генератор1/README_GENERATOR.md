# Генератор синтетичних даних для модуль_min

## Опис

Модуль для генерації синтетичних даних, що відповідають вимогам оптимізаційної моделі `модуль_min`. Створює узгоджені CSV файли для тестування системи без підключення до реальних ERP/SCM даних.

## Структура згенерованих файлів

Генератор створює наступні CSV файли у директорії `./data/`:

1. **products.csv** - готова продукція
2. **components.csv** - виробничі компоненти/сировина
3. **production_lines.csv** - виробничі лінії
4. **line_products.csv** - сумісності ліній і продуктів
5. **bom.csv** - специфікації (Bill of Materials)
6. **sales_history.csv** - історія продажів
7. **generation_config.json** - конфігурація генерації (метадані)

## Швидкий старт

### Базове використання

```python
from generate_synthetic_data import SyntheticDataGenerator

# Створити генератор з параметрами за замовчуванням
generator = SyntheticDataGenerator()

# Згенерувати всі файли
data = generator.generate_all()
```

### Запуск як скрипт

```bash
python generate_synthetic_data.py
```

## Параметри генерації

### Основні параметри

| Параметр | Опис | За замовчуванням |
|----------|------|------------------|
| `n_products` | Кількість продуктів | 20 |
| `n_components` | Кількість компонентів | 40 |
| `n_lines` | Кількість виробничих ліній | 3 |
| `planning_horizon` | Горизонт планування (періодів) | 8 |
| `history_periods` | Кількість періодів історії | 26 |
| `components_per_product` | (мін, макс) компонентів на продукт | (3, 6) |
| `products_per_line` | (мін, макс) продуктів на лінію | (5, 10) |
| `random_seed` | Seed для відтворюваності | 42 |
| `output_dir` | Директорія для збереження | "./data" |

### Приклад налаштованої генерації

```python
generator = SyntheticDataGenerator(
    n_products=50,           # Більше продуктів
    n_components=100,        # Більше компонентів
    n_lines=5,              # Більше ліній
    history_periods=52,     # Рік тижневих даних
    components_per_product=(2, 8),  # Ширший діапазон
    random_seed=123,        # Інший seed = інші дані
    output_dir="../модуль_min/data"  # Безпосередньо у модуль_min
)

data = generator.generate_all()
```

## Типи попиту

Генератор створює три типи патернів попиту:

1. **Звичайний стохастичний (60% продуктів)**
   - Базовий рівень + нормальний шум
   - Стабільний, передбачуваний попит

2. **Переривчастий (30% продуктів)**
   - 40% ймовірність нульового попиту
   - Імітує intermittent demand
   - Складніший для прогнозування

3. **Зі сплесками (10% продуктів)**
   - 10% ймовірність сплеску (3-5x базового рівня)
   - Імітує промо-акції або сезонні піки

## Валідація даних

Генератор автоматично валідує:

✅ Узгодженість ID між таблицями
✅ Позитивність критичних параметрів (volume, capacity, production_time)
✅ Унікальність первинних ключів
✅ Референційну цілісність (foreign keys)

Якщо валідація не проходить - генератор викине `ValueError` з детальним описом проблем.

## Структура даних

### products.csv
```csv
id,name,volume,holding_cost,stockout_penalty,initial_inventory
P001,Product_P001,2.45,5.30,67.80,23.4
P002,Product_P002,1.89,3.20,45.20,15.7
```

### components.csv
```csv
id,name,volume,holding_cost,procurement_cost,lead_time,initial_inventory
C001,Component_C001,0.85,2.10,25.50,1,45.3
C002,Component_C002,1.20,3.40,18.90,2,67.8
```

### production_lines.csv
```csv
line_id,name,capacity_hours
L01,Line_L01,180.5
L02,Line_L02,175.3
```

### line_products.csv
```csv
line_id,product_id,production_time,setup_cost,min_batch
L01,P001,1.25,250.00,10.0
L01,P005,0.85,180.50,8.0
```

### bom.csv
```csv
product_id,component_id,quantity
P001,C003,2.50
P001,C012,1.80
P001,C025,3.20
```

### sales_history.csv
```csv
date,product_id,quantity
2024-01-01,P001,45.3
2024-01-01,P002,0.0
2024-01-08,P001,52.7
```

## Інтеграція з модуль_min

### Стандартний workflow

1. **Генерація даних:**
```bash
python generate_synthetic_data.py
```

2. **Запуск оптимізації:**
```bash
cd ../модуль_min
python main.py
```

3. **Перегляд результатів:**
```bash
ls results/
# production_plan.csv
# inventory_levels.csv
# kpi_metrics.json
# ...
```

### Програмна інтеграція

```python
from generate_synthetic_data import SyntheticDataGenerator
import sys
sys.path.append('../модуль_min')
from main import run_optimization

# Генеруємо дані
generator = SyntheticDataGenerator(output_dir="../модуль_min/data")
generator.generate_all()

# Запускаємо оптимізацію
results = run_optimization()

print("KPI:", results['kpi'])
```

## Відтворюваність

Всі генерації з однаковим `random_seed` дадуть **ідентичні** результати:

```python
# Генерація 1
gen1 = SyntheticDataGenerator(random_seed=42)
data1 = gen1.generate_all()

# Генерація 2 (з тим самим seed)
gen2 = SyntheticDataGenerator(random_seed=42)
data2 = gen2.generate_all()

# data1 == data2 ✅
```

Конфігурація зберігається у `generation_config.json` для документування.

## Розширення генератора

### Додавання нових типів попиту

```python
class CustomDataGenerator(SyntheticDataGenerator):
    def _generate_sales_history(self):
        # Перевизначити метод
        # Додати новий патерн попиту
        ...
```

### Налаштування розподілів параметрів

Відредагуйте методи `_generate_*()` для зміни розподілів:

```python
# У _generate_products():
'volume': np.round(np.random.lognormal(0, 0.5), 2),  # Логнормальний
'holding_cost': np.round(np.random.gamma(2, 2), 2),  # Гамма
```

## Поради щодо використання

### Для малих тестів (швидкі)
```python
generator = SyntheticDataGenerator(
    n_products=5,
    n_components=10,
    n_lines=2,
    history_periods=13
)
```

### Для реалістичних тестів
```python
generator = SyntheticDataGenerator(
    n_products=50,
    n_components=100,
    n_lines=8,
    history_periods=52
)
```

### Для стрес-тестів
```python
generator = SyntheticDataGenerator(
    n_products=200,
    n_components=500,
    n_lines=20,
    history_periods=104
)
```

## Troubleshooting

### Проблема: Infeasible розв'язки в MILP

**Рішення:** Збільшити `capacity_hours` або зменшити попит:

```python
# У _generate_production_lines():
'capacity_hours': np.round(np.random.uniform(300, 400), 1)  # Більше
```

### Проблема: Складська місткість не активна

**Рішення:** Генератор не контролює `warehouse_capacity` (це параметр модуль_min). Зменшити у конфігурації оптимізатора.

### Проблема: Занадто багато backorder

**Рішення:** Зменшити попит або збільшити `stockout_penalty`:

```python
# У _generate_products():
'stockout_penalty': np.round(np.random.uniform(50.0, 200.0), 2)  # Вище штраф
```

## Ліцензія

Частина проекту `модуль_min`. Використовуйте згідно з ліцензією проекту.

## Автор

Згенеровано для тестування оптимізаційної системи управління виробництвом та запасами.
