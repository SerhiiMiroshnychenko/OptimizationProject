#!/usr/bin/env python3
"""
Швидкий тест генератора синтетичних даних.

Перевіряє:
1. Чи генератор створює всі файли
2. Чи дані проходять валідацію
3. Чи файли можна прочитати назад
4. Базові статистики
"""

import sys
from pathlib import Path
from generate_synthetic_data import SyntheticDataGenerator
import pandas as pd


def test_basic_generation():
    """Тест 1: Базова генерація"""
    print("\n" + "="*70)
    print("ТЕСТ 1: БАЗОВА ГЕНЕРАЦІЯ")
    print("="*70)
    
    try:
        generator = SyntheticDataGenerator(
            n_products=5,
            n_components=10,
            n_lines=2,
            history_periods=13,
            output_dir="./test_data"
        )
        
        data = generator.generate_all()
        print("✅ Генерація успішна")
        return True
    except Exception as e:
        print(f"❌ Генерація провалена: {e}")
        return False


def test_file_creation():
    """Тест 2: Перевірка створення файлів"""
    print("\n" + "="*70)
    print("ТЕСТ 2: ПЕРЕВІРКА ФАЙЛІВ")
    print("="*70)
    
    expected_files = [
        'products.csv',
        'components.csv',
        'production_lines.csv',
        'line_products.csv',
        'bom.csv',
        'sales_history.csv',
        'generation_config.json'
    ]
    
    data_dir = Path("./test_data")
    all_exist = True
    
    for filename in expected_files:
        filepath = data_dir / filename
        exists = filepath.exists()
        status = "✅" if exists else "❌"
        print(f"{status} {filename}")
        if not exists:
            all_exist = False
    
    if all_exist:
        print("\n✅ Всі файли створено")
    else:
        print("\n❌ Деякі файли відсутні")
    
    return all_exist


def test_file_reading():
    """Тест 3: Перевірка читання файлів"""
    print("\n" + "="*70)
    print("ТЕСТ 3: ЧИТАННЯ ФАЙЛІВ")
    print("="*70)
    
    data_dir = Path("./test_data")
    files_to_read = [
        'products.csv',
        'components.csv',
        'production_lines.csv',
        'line_products.csv',
        'bom.csv',
        'sales_history.csv'
    ]
    
    all_readable = True
    dataframes = {}
    
    for filename in files_to_read:
        try:
            df = pd.read_csv(data_dir / filename)
            dataframes[filename] = df
            print(f"✅ {filename}: {len(df)} рядків")
        except Exception as e:
            print(f"❌ {filename}: Помилка читання - {e}")
            all_readable = False
    
    if all_readable:
        print("\n✅ Всі файли читаються коректно")
    else:
        print("\n❌ Деякі файли не читаються")
    
    return all_readable, dataframes


def test_data_consistency(dataframes):
    """Тест 4: Перевірка узгодженості даних"""
    print("\n" + "="*70)
    print("ТЕСТ 4: УЗГОДЖЕНІСТЬ ДАНИХ")
    print("="*70)
    
    errors = []
    
    # Перевірка 1: ID продуктів
    try:
        products_ids = set(dataframes['products.csv']['id'])
        sales_ids = set(dataframes['sales_history.csv']['product_id'])
        bom_ids = set(dataframes['bom.csv']['product_id'])
        lp_ids = set(dataframes['line_products.csv']['product_id'])
        
        invalid_sales = sales_ids - products_ids
        invalid_bom = bom_ids - products_ids
        invalid_lp = lp_ids - products_ids
        
        if invalid_sales:
            errors.append(f"sales_history має невалідні product_id: {invalid_sales}")
        if invalid_bom:
            errors.append(f"bom має невалідні product_id: {invalid_bom}")
        if invalid_lp:
            errors.append(f"line_products має невалідні product_id: {invalid_lp}")
        
        if not (invalid_sales or invalid_bom or invalid_lp):
            print("✅ Всі product_id валідні")
    except Exception as e:
        errors.append(f"Помилка перевірки product_id: {e}")
    
    # Перевірка 2: ID компонентів
    try:
        components_ids = set(dataframes['components.csv']['id'])
        bom_comp_ids = set(dataframes['bom.csv']['component_id'])
        
        invalid_bom_comp = bom_comp_ids - components_ids
        
        if invalid_bom_comp:
            errors.append(f"bom має невалідні component_id: {invalid_bom_comp}")
        else:
            print("✅ Всі component_id валідні")
    except Exception as e:
        errors.append(f"Помилка перевірки component_id: {e}")
    
    # Перевірка 3: ID ліній
    try:
        lines_ids = set(dataframes['production_lines.csv']['line_id'])
        lp_line_ids = set(dataframes['line_products.csv']['line_id'])
        
        invalid_lp_lines = lp_line_ids - lines_ids
        
        if invalid_lp_lines:
            errors.append(f"line_products має невалідні line_id: {invalid_lp_lines}")
        else:
            print("✅ Всі line_id валідні")
    except Exception as e:
        errors.append(f"Помилка перевірки line_id: {e}")
    
    # Перевірка 4: Позитивні значення
    try:
        checks = [
            (dataframes['products.csv'], 'volume'),
            (dataframes['components.csv'], 'volume'),
            (dataframes['production_lines.csv'], 'capacity_hours'),
            (dataframes['line_products.csv'], 'production_time'),
        ]
        
        for df, col in checks:
            if (df[col] <= 0).any():
                errors.append(f"{col} містить невалідні значення (<= 0)")
        
        if not any(col in str(e) for e in errors for col in ['volume', 'capacity_hours', 'production_time']):
            print("✅ Всі критичні значення позитивні")
    except Exception as e:
        errors.append(f"Помилка перевірки позитивності: {e}")
    
    print("\n" + "="*70)
    if errors:
        print("❌ ЗНАЙДЕНО ПОМИЛКИ:")
        for error in errors:
            print(f"  • {error}")
        return False
    else:
        print("✅ ВСІ ПЕРЕВІРКИ УЗГОДЖЕНОСТІ ПРОЙДЕНО")
        return True


def test_statistics(dataframes):
    """Тест 5: Базові статистики"""
    print("\n" + "="*70)
    print("ТЕСТ 5: БАЗОВІ СТАТИСТИКИ")
    print("="*70)
    
    try:
        # Кількість записів
        print(f"\n📊 Розміри таблиць:")
        for filename, df in dataframes.items():
            print(f"  • {filename}: {len(df)} рядків")
        
        # Статистики попиту
        sales = dataframes['sales_history.csv']
        print(f"\n📈 Попит:")
        print(f"  • Середній: {sales['quantity'].mean():.2f}")
        print(f"  • Мін: {sales['quantity'].min():.2f}")
        print(f"  • Макс: {sales['quantity'].max():.2f}")
        print(f"  • Частка нулів: {(sales['quantity'] == 0).sum() / len(sales) * 100:.1f}%")
        
        # BOM складність
        bom = dataframes['bom.csv']
        products = dataframes['products.csv']
        avg_components = len(bom) / len(products)
        print(f"\n📦 BOM:")
        print(f"  • Середня кількість компонентів на продукт: {avg_components:.1f}")
        
        # Завантаженість ліній
        lp = dataframes['line_products.csv']
        lines = dataframes['production_lines.csv']
        avg_products_per_line = len(lp) / len(lines)
        print(f"\n🏭 Виробництво:")
        print(f"  • Середня кількість продуктів на лінію: {avg_products_per_line:.1f}")
        print(f"  • Середній час виробництва: {lp['production_time'].mean():.2f} год/од")
        
        print("\n✅ Статистики розраховано")
        return True
    except Exception as e:
        print(f"\n❌ Помилка розрахунку статистик: {e}")
        return False


def run_all_tests():
    """Запуск всіх тестів"""
    print("\n" + "="*70)
    print("ШВИДКЕ ТЕСТУВАННЯ ГЕНЕРАТОРА СИНТЕТИЧНИХ ДАНИХ")
    print("="*70)
    
    results = {}
    
    # Тест 1: Базова генерація
    results['generation'] = test_basic_generation()
    
    if not results['generation']:
        print("\n❌ КРИТИЧНА ПОМИЛКА: Генерація провалена")
        print("Інші тести не можуть бути виконані")
        return False
    
    # Тест 2: Створення файлів
    results['files'] = test_file_creation()
    
    # Тест 3: Читання файлів
    results['reading'], dataframes = test_file_reading()
    
    # Тест 4: Узгодженість
    if results['reading']:
        results['consistency'] = test_data_consistency(dataframes)
    else:
        results['consistency'] = False
    
    # Тест 5: Статистики
    if results['reading']:
        results['statistics'] = test_statistics(dataframes)
    else:
        results['statistics'] = False
    
    # Підсумок
    print("\n" + "="*70)
    print("ПІДСУМОК ТЕСТУВАННЯ")
    print("="*70)
    
    for test_name, result in results.items():
        status = "✅ ПРОЙДЕНО" if result else "❌ ПРОВАЛЕНО"
        print(f"{test_name.upper()}: {status}")
    
    all_passed = all(results.values())
    
    print("\n" + "="*70)
    if all_passed:
        print("✅ ВСІ ТЕСТИ ПРОЙДЕНО УСПІШНО")
        print("Генератор працює коректно!")
    else:
        print("❌ ДЕЯКІ ТЕСТИ ПРОВАЛЕНО")
        print("Перевірте помилки вище")
    print("="*70 + "\n")
    
    return all_passed


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
