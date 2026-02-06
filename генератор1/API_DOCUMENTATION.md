# API Documentation - SyntheticDataGenerator

## Огляд

`SyntheticDataGenerator` - клас для генерації синтетичних даних для тестування системи оптимізації виробництва та запасів.

## Клас: SyntheticDataGenerator

### Конструктор

```python
SyntheticDataGenerator(
    n_products: int = 20,
    n_components: int = 40,
    n_lines: int = 3,
    planning_horizon: int = 8,
    history_periods: int = 26,
    components_per_product: Tuple[int, int] = (3, 6),
    products_per_line: Tuple[int, int] = (5, 10),
    random_seed: int = 42,
    output_dir: str = "./data"
)
```

#### Параметри:

**n_products** : `int`, за замовчуванням `20`
- Кількість продуктів для генерації
- Має бути > 0
- Рекомендовано: 5-200

**n_components** : `int`, за замовчуванням `40`
- Кількість компонентів/сировини для генерації
- Має бути > 0
- Рекомендовано: >= n_products

**n_lines** : `int`, за замовчуванням `3`
- Кількість виробничих ліній
- Має бути > 0
- Рекомендовано: 2-20

**planning_horizon** : `int`, за замовчуванням `8`
- Горизонт планування в періодах
- Використовується для узгодження з оптимізатором
- Має бути > 0

**history_periods** : `int`, за замовчуванням `26`
- Кількість періодів історії продажів
- Має бути >= 8 (мінімум для прогнозування)
- Рекомендовано: >= 13

**components_per_product** : `Tuple[int, int]`, за замовчуванням `(3, 6)`
- (мін, макс) кількість компонентів на продукт
- Обидва значення мають бути > 0
- max має бути >= min
- Рекомендовано: (2, 10)

**products_per_line** : `Tuple[int, int]`, за замовчуванням `(5, 10)`
- (мін, макс) кількість продуктів сумісних з лінією
- Обидва значення мають бути > 0
- max має бути >= min
- Рекомендовано: (3, 15)

**random_seed** : `int`, за замовчуванням `42`
- Seed для NumPy random generator
- Забезпечує відтворюваність
- Різні seeds → різні дані

**output_dir** : `str`, за замовчуванням `"./data"`
- Директорія для збереження CSV файлів
- Створюється автоматично якщо не існує
- Може бути відносним або абсолютним шляхом

#### Повертає:
Екземпляр класу `SyntheticDataGenerator`

#### Приклад:
```python
from generate_synthetic_data import SyntheticDataGenerator

generator = SyntheticDataGenerator(
    n_products=50,
    n_components=100,
    random_seed=123
)
```

---

## Методи

### generate_all()

Генерує всі необхідні CSV файли.

```python
def generate_all(self) -> Dict[str, pd.DataFrame]
```

#### Повертає:
`Dict[str, pd.DataFrame]` - Словник з усіма згенерованими DataFrame:
- `'products'`: DataFrame продуктів
- `'components'`: DataFrame компонентів
- `'production_lines'`: DataFrame виробничих ліній
- `'line_products'`: DataFrame сумісностей
- `'bom'`: DataFrame BOM специфікацій
- `'sales_history'`: DataFrame історії продажів

#### Побічні ефекти:
- Створює/перезаписує CSV файли у `output_dir`
- Створює `generation_config.json` з метаданими
- Друкує детальний лог у stdout
- Викидає `ValueError` якщо валідація не пройдена

#### Приклад:
```python
generator = SyntheticDataGenerator()
data = generator.generate_all()

# Доступ до згенерованих даних
products_df = data['products']
print(f"Згенеровано {len(products_df)} продуктів")
```

---

## Атрибути (після generate_all())

### products
`pd.DataFrame` - Таблиця продуктів

**Колонки:**
- `id` (str): унікальний ID
- `name` (str): назва
- `volume` (float): об'єм одиниці
- `holding_cost` (float): вартість утримання
- `stockout_penalty` (float): штраф за дефіцит
- `initial_inventory` (float): початковий запас

### components
`pd.DataFrame` - Таблиця компонентів

**Колонки:**
- `id` (str): унікальний ID
- `name` (str): назва
- `volume` (float): об'єм одиниці
- `holding_cost` (float): вартість утримання
- `procurement_cost` (float): вартість закупівлі
- `lead_time` (int): час постачання
- `initial_inventory` (float): початковий запас

### production_lines
`pd.DataFrame` - Таблиця виробничих ліній

**Колонки:**
- `line_id` (str): унікальний ID
- `name` (str): назва
- `capacity_hours` (float): доступні години/період

### line_products
`pd.DataFrame` - Таблиця сумісностей ліній і продуктів

**Колонки:**
- `line_id` (str): ID лінії
- `product_id` (str): ID продукту
- `production_time` (float): години на одиницю
- `setup_cost` (float): вартість переналаштування
- `min_batch` (float): мінімальна партія

### bom
`pd.DataFrame` - Таблиця BOM (Bill of Materials)

**Колонки:**
- `product_id` (str): ID продукту
- `component_id` (str): ID компонента
- `quantity` (float): кількість на одиницю продукту

### sales_history
`pd.DataFrame` - Таблиця історії продажів

**Колонки:**
- `date` (str): дата у форматі ISO (YYYY-MM-DD)
- `product_id` (str): ID продукту
- `quantity` (float): обсяг продажів

---

## Приватні методи (внутрішні)

### _generate_products()
Генерує таблицю продуктів

### _generate_components()
Генерує таблицю компонентів

### _generate_production_lines()
Генерує таблицю виробничих ліній

### _generate_line_products()
Генерує таблицю сумісностей

### _generate_bom()
Генерує таблицю BOM

### _generate_sales_history()
Генерує історію продажів з трьома типами патернів попиту:
- 60% продуктів: звичайний стохастичний
- 30% продуктів: переривчастий (intermittent)
- 10% продуктів: зі сплесками

### _validate_consistency()
Валідує узгодженість даних (foreign keys, позитивність, унікальність)

### _save_all()
Зберігає всі DataFrame у CSV + generation_config.json

### _print_summary()
Друкує підсумкову статистику

---

## Розподіли параметрів

### Продукти
- `volume`: Uniform(0.5, 5.0)
- `holding_cost`: Uniform(1.0, 10.0)
- `stockout_penalty`: Uniform(20.0, 100.0)
- `initial_inventory`: Uniform(0, 50)

### Компоненти
- `volume`: Uniform(0.1, 2.0)
- `holding_cost`: Uniform(0.5, 5.0)
- `procurement_cost`: Uniform(5.0, 50.0)
- `lead_time`: Uniform_int(0, 3)
- `initial_inventory`: Uniform(0, 100)

### Лінії
- `capacity_hours`: Uniform(160, 200)

### Сумісності (line_products)
- `production_time`: Uniform(0.5, 3.0)
- `setup_cost`: Uniform(100, 500)
- `min_batch`: Uniform(5, 20)

### BOM
- `quantity`: Uniform(1.0, 5.0)

### Попит (sales_history)
**Звичайний стохастичний (60%):**
- base_demand = Uniform(10, 100)
- demand = base_demand + Normal(0, base_demand * 0.3)

**Переривчастий (30%):**
- 40% ймовірність → demand = 0
- 60% ймовірність → demand = base_demand + Normal(0, base_demand * 0.4)

**Зі сплесками (10%):**
- 10% ймовірність → demand = base_demand * Uniform(3, 5)
- 90% ймовірність → demand = base_demand + Normal(0, base_demand * 0.25)

---

## Винятки

### ValueError
Викидається якщо:
- Дані не пройшли валідацію узгодженості
- Невалідні значення параметрів (хоча конструктор не валідує)

---

## Приклади використання

### Базове використання
```python
from generate_synthetic_data import SyntheticDataGenerator

gen = SyntheticDataGenerator()
data = gen.generate_all()
```

### Малий тест
```python
gen = SyntheticDataGenerator(
    n_products=5,
    n_components=10,
    n_lines=2,
    history_periods=13
)
data = gen.generate_all()
```

### Реалістичний набір
```python
gen = SyntheticDataGenerator(
    n_products=50,
    n_components=120,
    n_lines=8,
    history_periods=52,
    random_seed=2024
)
data = gen.generate_all()
```

### Генерація у конкретну директорію
```python
gen = SyntheticDataGenerator(
    output_dir="../модуль_min/data"
)
data = gen.generate_all()
```

### Множинні сценарії
```python
scenarios = {
    'optimistic': 10,
    'realistic': 42,
    'pessimistic': 99
}

results = {}
for name, seed in scenarios.items():
    gen = SyntheticDataGenerator(
        random_seed=seed,
        output_dir=f"./data_{name}"
    )
    results[name] = gen.generate_all()
```

### Програмна інтеграція
```python
from generate_synthetic_data import SyntheticDataGenerator
import sys
sys.path.append('../модуль_min')
from main import run_optimization

# Генеруємо дані
gen = SyntheticDataGenerator(output_dir="../модуль_min/data")
gen.generate_all()

# Запускаємо оптимізацію
results = run_optimization()
```

### Аналіз згенерованих даних
```python
gen = SyntheticDataGenerator()
data = gen.generate_all()

# Статистики попиту
demand_stats = data['sales_history'].groupby('product_id')['quantity'].agg([
    'mean', 'std', 'min', 'max'
])
print(demand_stats)

# Складність BOM
bom_complexity = data['bom'].groupby('product_id').size()
print(f"Середня кількість компонентів: {bom_complexity.mean():.1f}")

# Завантаженість ліній
line_utilization = data['line_products'].groupby('line_id').size()
print(f"Середня кількість продуктів на лінію: {line_utilization.mean():.1f}")
```

---

## Файли що створюються

### CSV файли
- `products.csv`
- `components.csv`
- `production_lines.csv`
- `line_products.csv`
- `bom.csv`
- `sales_history.csv`

### Метадані
- `generation_config.json` - містить:
  - всі параметри генерації
  - timestamp створення
  - можна використати для відтворення

---

## Обмеження та рекомендації

### Обмеження
- Всі ID - строкові (не int)
- Дати у форматі ISO (YYYY-MM-DD)
- Генерує тижневі періоди історії
- Фіксовані розподіли параметрів

### Рекомендації
- `history_periods >= 13` для якісного прогнозування
- `n_components >= n_products` для реалістичності
- `random_seed` використовувати для відтворюваності
- Малі тести (n_products < 10) для швидкої розробки
- Великі тести (n_products > 100) для стрес-тестів

### Продуктивність
- Малий (5 prod): < 1 сек
- Базовий (20 prod): ~1 сек
- Реалістичний (50 prod): ~2-3 сек
- Великий (100 prod): ~5-10 сек
- Стрес (200+ prod): ~20+ сек

---

## Розширення

### Власні розподіли
```python
from generate_synthetic_data import SyntheticDataGenerator

class CustomGenerator(SyntheticDataGenerator):
    def _generate_products(self):
        # Перевизначити метод
        # Використати інші розподіли
        products = []
        for i in range(1, self.n_products + 1):
            products.append({
                'id': f"P{i:03d}",
                'name': f'CustomProduct_{i}',
                'volume': np.random.lognormal(0, 0.5),  # Логнормальний
                # ... інші параметри
            })
        return pd.DataFrame(products)
```

### Власні патерни попиту
```python
class CustomDemandGenerator(SyntheticDataGenerator):
    def _generate_sales_history(self):
        # Додати сезонність, тренди, і т.д.
        # ...
        pass
```

---

## Troubleshooting

**Q: Infeasible розв'язки в оптимізаторі**
A: Збільшити `capacity_hours` у `_generate_production_lines()`

**Q: Занадто багато backorder**
A: Збільшити `stockout_penalty` у `_generate_products()`

**Q: Складська місткість не активна**
A: Це параметр оптимізатора, не генератора

**Q: Різні результати з одним seed**
A: Перевірте версію NumPy та Python

---

## Залежності

- `numpy >= 1.24.0`
- `pandas >= 2.0.0`
- `python-dateutil >= 2.8.0` (опційно)

---

## Ліцензія

Частина проекту `модуль_min`.
