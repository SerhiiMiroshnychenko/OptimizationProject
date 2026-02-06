# Quick Start Guide - Генератор синтетичних даних

## Швидкий старт (5 хвилин)

### 1. Встановлення залежностей

```bash
pip install -r requirements.txt
```

Мінімально потрібно:
```bash
pip install numpy pandas
```

### 2. Базовий запуск

```bash
python generate_synthetic_data.py
```

Це згенерує файли у `./data/`:
- ✅ products.csv
- ✅ components.csv
- ✅ production_lines.csv
- ✅ line_products.csv
- ✅ bom.csv
- ✅ sales_history.csv
- ✅ generation_config.json

### 3. Тестування

```bash
python test_generator.py
```

Виконає автоматичні тести:
- ✅ Генерація
- ✅ Створення файлів
- ✅ Читання
- ✅ Валідація узгодженості
- ✅ Статистики

### 4. Приклади використання

```bash
python examples.py
```

Покаже меню з 8 різними прикладами.

## Інтеграція з модуль_min

### Варіант 1: Ручна генерація + запуск

```bash
# 1. Генеруємо дані
python generate_synthetic_data.py

# 2. Копіюємо у модуль_min (якщо потрібно)
cp -r ./data/* ../модуль_min/data/

# 3. Запускаємо оптимізацію
cd ../модуль_min
python main.py
```

### Варіант 2: Пряма генерація у модуль_min

```python
from generate_synthetic_data import SyntheticDataGenerator

generator = SyntheticDataGenerator(
    output_dir="../модуль_min/data"
)
generator.generate_all()
```

### Варіант 3: Програмна інтеграція

```python
from generate_synthetic_data import SyntheticDataGenerator
import sys
sys.path.append('../модуль_min')
from main import run_optimization

# Генеруємо
gen = SyntheticDataGenerator(output_dir="../модуль_min/data")
gen.generate_all()

# Оптимізуємо
results = run_optimization()
print("✅ Готово!", results['kpi'])
```

## Налаштування під свої потреби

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

### Реалістичний тест

```python
gen = SyntheticDataGenerator(
    n_products=50,
    n_components=100,
    n_lines=8,
    history_periods=52
)
gen.generate_all()
```

### Стрес-тест

```python
gen = SyntheticDataGenerator(
    n_products=200,
    n_components=500,
    n_lines=20,
    history_periods=104
)
gen.generate_all()
```

## Відтворюваність

Для отримання **ідентичних** даних використовуйте той самий seed:

```python
gen1 = SyntheticDataGenerator(random_seed=42)
gen1.generate_all()

gen2 = SyntheticDataGenerator(random_seed=42)
gen2.generate_all()

# gen1 == gen2 ✅
```

## Множинні сценарії

```python
for scenario in ['optimistic', 'realistic', 'pessimistic']:
    gen = SyntheticDataGenerator(
        random_seed={'optimistic': 10, 'realistic': 42, 'pessimistic': 99}[scenario],
        output_dir=f"./data_{scenario}"
    )
    gen.generate_all()
```

## Troubleshooting

### Проблема: ModuleNotFoundError: No module named 'numpy'

**Рішення:**
```bash
pip install numpy pandas
```

### Проблема: Генератор створює infeasible дані

**Рішення:** Збільшити capacity_hours. Відредагуйте `generate_synthetic_data.py`:

```python
# У методі _generate_production_lines():
'capacity_hours': np.round(np.random.uniform(300, 400), 1)  # Замість 160-200
```

### Проблема: Файли не створюються

**Рішення:** Перевірте права доступу:
```bash
mkdir -p ./data
chmod 755 ./data
python generate_synthetic_data.py
```

### Проблема: "ValueError: Дані не пройшли валідацію"

**Рішення:** Це означає помилку в логіці генератора. Зверніться до детального виводу помилки. Зазвичай це означає баг у коді генератора.

## Перевірка результатів

Після генерації перевірте:

```bash
# 1. Файли існують
ls -lh ./data/

# 2. Файли не порожні
wc -l ./data/*.csv

# 3. Структура коректна
head -n 5 ./data/products.csv
head -n 5 ./data/sales_history.csv

# 4. JSON конфігурація
cat ./data/generation_config.json
```

## Наступні кроки

1. ✅ Згенеруйте дані
2. ✅ Запустіть модуль_min
3. ✅ Перевірте результати в `results/`
4. ✅ Налаштуйте параметри під свої потреби
5. ✅ Створіть кілька сценаріїв для порівняння

## Підтримка

При виникненні проблем:
1. Перевірте requirements.txt
2. Запустіть test_generator.py
3. Перегляньте examples.py
4. Читайте README_GENERATOR.md

---

**Готово!** 🎉

Тепер у вас є повністю автоматизований генератор синтетичних даних для тестування модуль_min.
