"""
Приклади використання генератора синтетичних даних.

Демонструє різні сценарії та конфігурації.
"""

from generate_synthetic_data import SyntheticDataGenerator
import pandas as pd


def example_1_basic():
    """Приклад 1: Базова генерація з параметрами за замовчуванням"""
    print("\n" + "="*70)
    print("ПРИКЛАД 1: БАЗОВА ГЕНЕРАЦІЯ")
    print("="*70)
    
    generator = SyntheticDataGenerator()
    data = generator.generate_all()
    
    return data


def example_2_small_test():
    """Приклад 2: Малий тестовий набір (швидкий)"""
    print("\n" + "="*70)
    print("ПРИКЛАД 2: МАЛИЙ ТЕСТОВИЙ НАБІР")
    print("="*70)
    
    generator = SyntheticDataGenerator(
        n_products=5,
        n_components=10,
        n_lines=2,
        planning_horizon=4,
        history_periods=13,
        components_per_product=(2, 4),
        products_per_line=(3, 5),
        random_seed=100,
        output_dir="./data_small"
    )
    
    data = generator.generate_all()
    return data


def example_3_large_realistic():
    """Приклад 3: Великий реалістичний набір"""
    print("\n" + "="*70)
    print("ПРИКЛАД 3: ВЕЛИКИЙ РЕАЛІСТИЧНИЙ НАБІР")
    print("="*70)
    
    generator = SyntheticDataGenerator(
        n_products=50,
        n_components=120,
        n_lines=8,
        planning_horizon=12,
        history_periods=52,  # рік тижневих даних
        components_per_product=(3, 8),
        products_per_line=(6, 12),
        random_seed=2024,
        output_dir="./data_large"
    )
    
    data = generator.generate_all()
    return data


def example_4_stress_test():
    """Приклад 4: Стрес-тест (дуже великі розміри)"""
    print("\n" + "="*70)
    print("ПРИКЛАД 4: СТРЕС-ТЕСТ")
    print("="*70)
    
    generator = SyntheticDataGenerator(
        n_products=100,
        n_components=300,
        n_lines=15,
        planning_horizon=16,
        history_periods=104,  # 2 роки тижневих даних
        components_per_product=(2, 10),
        products_per_line=(8, 15),
        random_seed=999,
        output_dir="./data_stress"
    )
    
    data = generator.generate_all()
    return data


def example_5_multiple_scenarios():
    """Приклад 5: Генерація кількох сценаріїв з різними seeds"""
    print("\n" + "="*70)
    print("ПРИКЛАД 5: МНОЖИННІ СЦЕНАРІЇ")
    print("="*70)
    
    scenarios = {
        'optimistic': 10,
        'realistic': 42,
        'pessimistic': 99
    }
    
    results = {}
    
    for scenario_name, seed in scenarios.items():
        print(f"\n--- Сценарій: {scenario_name.upper()} (seed={seed}) ---")
        
        generator = SyntheticDataGenerator(
            n_products=20,
            n_components=40,
            n_lines=3,
            random_seed=seed,
            output_dir=f"./data_{scenario_name}"
        )
        
        results[scenario_name] = generator.generate_all()
    
    return results


def example_6_custom_configuration():
    """Приклад 6: Власна конфігурація з різними характеристиками"""
    print("\n" + "="*70)
    print("ПРИКЛАД 6: ВЛАСНА КОНФІГУРАЦІЯ")
    print("="*70)
    
    # Створюємо генератор з нестандартними налаштуваннями
    generator = SyntheticDataGenerator(
        n_products=30,
        n_components=60,
        n_lines=5,
        planning_horizon=8,
        history_periods=26,
        components_per_product=(4, 7),  # Більше компонентів на продукт
        products_per_line=(4, 8),       # Менша гнучкість ліній
        random_seed=777,
        output_dir="./data_custom"
    )
    
    data = generator.generate_all()
    
    # Додаткова аналітика
    print("\n📊 ДОДАТКОВА АНАЛІТИКА:")
    print(f"Середня складність продукту (компонентів): "
          f"{len(data['bom']) / len(data['products']):.1f}")
    print(f"Завантаженість ліній (продуктів на лінію): "
          f"{len(data['line_products']) / len(data['production_lines']):.1f}")
    
    return data


def example_7_export_analysis():
    """Приклад 7: Генерація + експорт аналітики"""
    print("\n" + "="*70)
    print("ПРИКЛАД 7: ГЕНЕРАЦІЯ З АНАЛІТИКОЮ")
    print("="*70)
    
    generator = SyntheticDataGenerator(
        n_products=25,
        n_components=50,
        n_lines=4,
        output_dir="./data_analysis"
    )
    
    data = generator.generate_all()
    
    # Створюємо додаткові аналітичні файли
    
    # 1. Аналіз попиту по продуктах
    demand_analysis = data['sales_history'].groupby('product_id').agg({
        'quantity': ['mean', 'std', 'min', 'max', 'sum']
    }).round(2)
    demand_analysis.columns = ['avg_demand', 'std_demand', 'min_demand', 
                                'max_demand', 'total_demand']
    demand_analysis.to_csv('./data_analysis/demand_analysis.csv')
    print("\n✓ Експортовано: demand_analysis.csv")
    
    # 2. Аналіз складності продуктів
    bom_complexity = data['bom'].groupby('product_id').agg({
        'component_id': 'count',
        'quantity': 'sum'
    }).round(2)
    bom_complexity.columns = ['num_components', 'total_component_qty']
    bom_complexity.to_csv('./data_analysis/bom_complexity.csv')
    print("✓ Експортовано: bom_complexity.csv")
    
    # 3. Аналіз завантаженості ліній
    line_load = data['line_products'].groupby('line_id').agg({
        'product_id': 'count',
        'production_time': 'mean',
        'setup_cost': 'mean',
        'min_batch': 'mean'
    }).round(2)
    line_load.columns = ['num_products', 'avg_prod_time', 
                          'avg_setup_cost', 'avg_min_batch']
    line_load.to_csv('./data_analysis/line_load.csv')
    print("✓ Експортовано: line_load.csv")
    
    # 4. Зведена статистика
    summary = {
        'total_products': len(data['products']),
        'total_components': len(data['components']),
        'total_lines': len(data['production_lines']),
        'total_bom_entries': len(data['bom']),
        'total_sales_records': len(data['sales_history']),
        'avg_demand': float(data['sales_history']['quantity'].mean()),
        'total_demand': float(data['sales_history']['quantity'].sum()),
        'zero_sales_pct': float((data['sales_history']['quantity'] == 0).sum() 
                                / len(data['sales_history']) * 100),
        'avg_components_per_product': len(data['bom']) / len(data['products']),
        'avg_products_per_line': len(data['line_products']) / len(data['production_lines'])
    }
    
    import json
    with open('./data_analysis/summary_stats.json', 'w') as f:
        json.dump(summary, f, indent=2)
    print("✓ Експортовано: summary_stats.json")
    
    print(f"\n📁 Всі файли аналітики збережено у: ./data_analysis/")
    
    return data


def example_8_reproducibility_test():
    """Приклад 8: Тест відтворюваності"""
    print("\n" + "="*70)
    print("ПРИКЛАД 8: ТЕСТ ВІДТВОРЮВАНОСТІ")
    print("="*70)
    
    seed = 12345
    
    # Генерація 1
    print("\n[1/2] Перша генерація...")
    gen1 = SyntheticDataGenerator(
        n_products=10,
        n_components=20,
        random_seed=seed,
        output_dir="./data_repro_1"
    )
    data1 = gen1.generate_all()
    
    # Генерація 2 (з тим самим seed)
    print("\n[2/2] Друга генерація (той самий seed)...")
    gen2 = SyntheticDataGenerator(
        n_products=10,
        n_components=20,
        random_seed=seed,
        output_dir="./data_repro_2"
    )
    data2 = gen2.generate_all()
    
    # Перевірка ідентичності
    print("\n" + "="*70)
    print("ПЕРЕВІРКА ІДЕНТИЧНОСТІ")
    print("="*70)
    
    checks = [
        ('products', ['id', 'volume', 'holding_cost']),
        ('components', ['id', 'procurement_cost']),
        ('sales_history', ['date', 'product_id', 'quantity'])
    ]
    
    all_identical = True
    for table, cols in checks:
        df1 = data1[table][cols].sort_values(by=cols[0]).reset_index(drop=True)
        df2 = data2[table][cols].sort_values(by=cols[0]).reset_index(drop=True)
        
        identical = df1.equals(df2)
        status = "✅ ІДЕНТИЧНО" if identical else "❌ РІЗНИЦЯ"
        print(f"{table}: {status}")
        
        if not identical:
            all_identical = False
            print(f"  Перші відмінності:")
            diff = df1.compare(df2)
            print(diff.head())
    
    print("\n" + "="*70)
    if all_identical:
        print("✅ ТЕСТ ПРОЙДЕНО: Всі дані ідентичні")
    else:
        print("❌ ТЕСТ ПРОВАЛЕНО: Знайдено відмінності")
    print("="*70)
    
    return all_identical


def main():
    """Головна функція - меню прикладів"""
    print("\n" + "="*70)
    print("ПРИКЛАДИ ВИКОРИСТАННЯ ГЕНЕРАТОРА СИНТЕТИЧНИХ ДАНИХ")
    print("="*70)
    
    examples = {
        '1': ('Базова генерація', example_1_basic),
        '2': ('Малий тестовий набір', example_2_small_test),
        '3': ('Великий реалістичний набір', example_3_large_realistic),
        '4': ('Стрес-тест', example_4_stress_test),
        '5': ('Множинні сценарії', example_5_multiple_scenarios),
        '6': ('Власна конфігурація', example_6_custom_configuration),
        '7': ('Генерація з аналітикою', example_7_export_analysis),
        '8': ('Тест відтворюваності', example_8_reproducibility_test),
        '0': ('Запустити всі приклади', None)
    }
    
    print("\nДоступні приклади:")
    for key, (desc, _) in examples.items():
        print(f"  [{key}] {desc}")
    
    choice = input("\nОберіть приклад (1-8) або 0 для всіх, Enter для базового: ").strip()
    
    if not choice:
        choice = '1'
    
    if choice == '0':
        # Запустити всі приклади (крім 0)
        for key in sorted(examples.keys()):
            if key != '0':
                _, func = examples[key]
                if func:
                    try:
                        func()
                    except Exception as e:
                        print(f"\n❌ Помилка в прикладі {key}: {e}")
    elif choice in examples and examples[choice][1]:
        # Запустити вибраний приклад
        _, func = examples[choice]
        func()
    else:
        print(f"\n❌ Невідомий вибір: {choice}")
        print("Запускаємо базовий приклад...")
        example_1_basic()


if __name__ == "__main__":
    main()
