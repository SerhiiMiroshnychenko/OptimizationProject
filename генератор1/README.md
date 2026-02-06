# 📊 Генератор синтетичних даних для модуль_min

## Огляд

Повнофункціональний модуль для генерації синтетичних даних, що відповідають вимогам системи оптимізації виробництва та запасів `модуль_min`. Створює узгоджені CSV файли для тестування без підключення до реальних ERP/SCM систем.

## ✨ Основні можливості

- ✅ **Повна узгодженість даних** - автоматична валідація foreign keys та інваріантів
- ✅ **Відтворюваність** - контроль через random seed
- ✅ **Різні патерни попиту** - звичайний, переривчастий (intermittent), зі сплесками
- ✅ **Гнучкі конфігурації** - від малих тестів до стрес-тестів
- ✅ **Детальна валідація** - перевірка позитивності, унікальності, референційної цілісності
- ✅ **Автоматична статистика** - аналіз згенерованих даних

## 📁 Структура проекту

```
data_generator/
├── generate_synthetic_data.py   # Головний модуль генератора
├── test_generator.py             # Автоматичні тести
├── examples.py                   # 8 прикладів використання
├── run_with_config.py            # Запуск з YAML конфігурації
├── configs.yaml                  # Набір готових конфігурацій
├── requirements.txt              # Залежності
├── README.md                     # Цей файл
├── README_GENERATOR.md           # Детальна документація
├── API_DOCUMENTATION.md          # API референс
├── QUICKSTART.md                 # Швидкий старт
└── data/                         # Згенеровані CSV файли
    ├── products.csv
    ├── components.csv
    ├── production_lines.csv
    ├── line_products.csv
    ├── bom.csv
    ├── sales_history.csv
    └── generation_config.json
```

## 🚀 Швидкий старт

### 1. Встановлення

```bash
pip install -r requirements.txt
```

Мінімально:
```bash
pip install numpy pandas
```

### 2. Базова генерація

```bash
python generate_synthetic_data.py
```

### 3. Перевірка результатів

```bash
python test_generator.py
```

### 4. Інтеграція з модуль_min

```bash
# Генеруємо дані безпосередньо у модуль_min
python -c "
from generate_synthetic_data import SyntheticDataGenerator
gen = SyntheticDataGenerator(output_dir='../модуль_min/data')
gen.generate_all()
"

# Запускаємо оптимізацію
cd ../модуль_min
python main.py
```

## 📊 Згенеровані CSV файли

| Файл | Призначення | Обов'язкові колонки |
|------|-------------|---------------------|
| `products.csv` | Готова продукція | `id`, `name`, `volume`, `holding_cost`, `stockout_penalty` |
| `components.csv` | Сировина/компоненти | `id`, `name`, `volume`, `holding_cost`, `procurement_cost`, `lead_time` |
| `production_lines.csv` | Виробничі лінії | `line_id`, `name`, `capacity_hours` |
| `line_products.csv` | Сумісності | `line_id`, `product_id`, `production_time` |
| `bom.csv` | Специфікації | `product_id`, `component_id`, `quantity` |
| `sales_history.csv` | Історія продажів | `date`, `product_id`, `quantity` |

## 🎯 Приклади використання

### Малий тест (швидко)

```python
from generate_synthetic_data import SyntheticDataGenerator

gen = SyntheticDataGenerator(
    n_products=5,
    n_components=10,
    n_lines=2,
    history_periods=13
)
gen.generate_all()
```

### Реалістичний набір

```python
gen = SyntheticDataGenerator(
    n_products=50,
    n_components=100,
    n_lines=8,
    history_periods=52,
    random_seed=2024
)
gen.generate_all()
```

### Використання конфігурацій

```bash
# Список доступних конфігурацій
python run_with_config.py --list

# Запуск з конфігурацією
python run_with_config.py realistic
```

### Множинні сценарії

```python
scenarios = ['optimistic', 'realistic', 'pessimistic']
for scenario in scenarios:
    gen = SyntheticDataGenerator(
        random_seed={'optimistic': 10, 'realistic': 42, 'pessimistic': 99}[scenario],
        output_dir=f"./data_{scenario}"
    )
    gen.generate_all()
```

## 📈 Типи попиту

Генератор підтримує три типи патернів попиту:

1. **Звичайний стохастичний (60% продуктів)**
   - Базовий рівень + нормальний шум
   - Стабільний, передбачуваний

2. **Переривчастий/Intermittent (30% продуктів)**
   - 40% ймовірність нульового попиту
   - Складний для прогнозування

3. **Зі сплесками (10% продуктів)**
   - 10% ймовірність сплеску (3-5x базового рівня)
   - Імітує промо-акції

## ✅ Валідація

Автоматична перевірка:
- ✅ Узгодженість ID між таблицями
- ✅ Позитивність критичних параметрів
- ✅ Унікальність первинних ключів
- ✅ Референційна цілісність

При помилці валідації генератор викидає `ValueError` з детальним описом проблеми.

## 📖 Документація

- **[QUICKSTART.md](QUICKSTART.md)** - швидкий старт за 5 хвилин
- **[README_GENERATOR.md](README_GENERATOR.md)** - детальна документація
- **[API_DOCUMENTATION.md](API_DOCUMENTATION.md)** - API референс
- **[examples.py](examples.py)** - 8 прикладів використання
- **[configs.yaml](configs.yaml)** - готові конфігурації

## 🔧 Параметри генерації

### Основні

| Параметр | За замовчуванням | Опис |
|----------|------------------|------|
| `n_products` | 20 | Кількість продуктів |
| `n_components` | 40 | Кількість компонентів |
| `n_lines` | 3 | Кількість виробничих ліній |
| `planning_horizon` | 8 | Горизонт планування |
| `history_periods` | 26 | Періодів історії |
| `random_seed` | 42 | Seed для відтворюваності |

### Діапазони

| Параметр | За замовчуванням | Опис |
|----------|------------------|------|
| `components_per_product` | (3, 6) | Мін-макс компонентів на продукт |
| `products_per_line` | (5, 10) | Мін-макс продуктів на лінію |

## 🧪 Тестування

```bash
# Швидкий тест
python test_generator.py

# Приклади
python examples.py

# Конкретний приклад
python examples.py
# Оберіть: 1 (базовий), 2 (малий), 3 (великий), і т.д.
```

## 🎓 Випадки використання

### 1. Розробка

```python
# Малий тест для швидкої ітерації
gen = SyntheticDataGenerator(n_products=5, n_components=10)
gen.generate_all()
```

### 2. Тестування

```python
# Реалістичний набір для функціонального тестування
gen = SyntheticDataGenerator(n_products=50, history_periods=52)
gen.generate_all()
```

### 3. Стрес-тест

```python
# Великий набір для перевірки продуктивності
gen = SyntheticDataGenerator(n_products=200, n_components=500)
gen.generate_all()
```

### 4. CI/CD

```python
# Фіксований seed для reproducible tests
gen = SyntheticDataGenerator(random_seed=12345, output_dir="./ci_data")
gen.generate_all()
```

## 🔄 Відтворюваність

Використовуйте той самий `random_seed` для отримання ідентичних даних:

```python
# Генерація 1
gen1 = SyntheticDataGenerator(random_seed=42)
data1 = gen1.generate_all()

# Генерація 2 (ідентична)
gen2 = SyntheticDataGenerator(random_seed=42)
data2 = gen2.generate_all()

# data1 == data2 ✅
```

## 📊 Статистика

Після генерації виводиться детальна статистика:
- Розміри даних
- Характеристики попиту
- Параметри виробництва
- BOM складність
- Економічні параметри

## ⚡ Продуктивність

| Розмір | n_products | Час генерації |
|--------|-----------|---------------|
| Малий | 5 | < 1 сек |
| Базовий | 20 | ~1 сек |
| Реалістичний | 50 | ~2-3 сек |
| Великий | 100 | ~5-10 сек |
| Стрес | 200+ | ~20+ сек |

## 🛠️ Troubleshooting

**Q: Infeasible розв'язки в оптимізаторі**  
A: Збільшити `capacity_hours` у методі `_generate_production_lines()`

**Q: Занадто багато backorder**  
A: Збільшити `stockout_penalty` у методі `_generate_products()`

**Q: Різні результати з одним seed**  
A: Перевірте версію NumPy та Python

## 🤝 Інтеграція з модуль_min

### Ручна

```bash
python generate_synthetic_data.py
cp -r ./data/* ../модуль_min/data/
cd ../модуль_min && python main.py
```

### Програмна

```python
from generate_synthetic_data import SyntheticDataGenerator
import sys
sys.path.append('../модуль_min')
from main import run_optimization

gen = SyntheticDataGenerator(output_dir="../модуль_min/data")
gen.generate_all()

results = run_optimization()
print("✅ Оптимізація завершена!", results['kpi'])
```

## 📦 Залежності

- `numpy >= 1.24.0`
- `pandas >= 2.0.0`
- `python-dateutil >= 2.8.0` (опційно)
- `pyyaml` (опційно, для run_with_config.py)

## 📝 Критерії приймання ТЗ

✅ **Генератор створює всі CSV у потрібному форматі**  
✅ **`модуль_min/main.py` може бути запущений на цих CSV**  
✅ **Дані узгоджені (немає посилань на неіснуючі ID)**  
✅ **Відтворюваність через random_seed**  
✅ **Різні патерни попиту (звичайний, intermittent, спайки)**  
✅ **Автоматична валідація**  
✅ **Детальна статистика**  

## 🎉 Готово!

Тепер у вас є повністю автоматизований, протестований генератор синтетичних даних для модуль_min!

**Наступні кроки:**
1. Запустіть `python generate_synthetic_data.py`
2. Перевірте результати у `./data/`
3. Інтегруйте з модуль_min
4. Експериментуйте з різними конфігураціями

---

**Підтримка:** При виникненні проблем читайте документацію або запускайте `python test_generator.py` для діагностики.
