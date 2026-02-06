#!/usr/bin/env python3
"""
Запуск генератора з YAML конфігурації.

Використання:
    python run_with_config.py basic
    python run_with_config.py realistic
    python run_with_config.py --list
"""

import sys
import argparse
from pathlib import Path
from generate_synthetic_data import SyntheticDataGenerator

# Якщо PyYAML не встановлено, використовуємо fallback
try:
    import yaml
    YAML_AVAILABLE = True
except ImportError:
    YAML_AVAILABLE = False
    print("⚠️  PyYAML не встановлено. Використовується JSON fallback.")
    print("   Встановіть: pip install pyyaml")
    import json


def load_configs(config_file='configs.yaml'):
    """Завантажує конфігурації з YAML або JSON файлу"""
    config_path = Path(config_file)
    
    if not config_path.exists():
        print(f"❌ Файл конфігурації не знайдено: {config_file}")
        sys.exit(1)
    
    if YAML_AVAILABLE and config_file.endswith('.yaml'):
        with open(config_path) as f:
            return yaml.safe_load(f)
    else:
        # Fallback до JSON
        json_file = config_file.replace('.yaml', '.json')
        if Path(json_file).exists():
            with open(json_file) as f:
                return json.load(f)
        else:
            print(f"❌ JSON конфігурація не знайдена: {json_file}")
            sys.exit(1)


def list_configs(configs):
    """Виводить список доступних конфігурацій"""
    print("\n" + "="*70)
    print("ДОСТУПНІ КОНФІГУРАЦІЇ")
    print("="*70 + "\n")
    
    for name, config in configs.items():
        if isinstance(config, dict) and 'description' in config:
            desc = config.get('description', 'Без опису')
            n_prod = config.get('n_products', '?')
            n_comp = config.get('n_components', '?')
            n_lines = config.get('n_lines', '?')
            
            print(f"📋 {name}")
            print(f"   {desc}")
            print(f"   Розміри: {n_prod} prod × {n_comp} comp × {n_lines} lines")
            print()


def run_config(config_name, configs):
    """Запускає генератор з вказаною конфігурацією"""
    if config_name not in configs:
        print(f"❌ Конфігурація '{config_name}' не знайдена")
        print(f"\nДоступні конфігурації:")
        for name in configs.keys():
            if isinstance(configs[name], dict):
                print(f"  • {name}")
        sys.exit(1)
    
    config = configs[config_name]
    
    if not isinstance(config, dict):
        print(f"❌ Невалідна конфігурація: {config_name}")
        sys.exit(1)
    
    # Видаляємо опис перед передачею у генератор
    config_clean = {k: v for k, v in config.items() if k != 'description'}
    
    print("\n" + "="*70)
    print(f"ЗАПУСК КОНФІГУРАЦІЇ: {config_name.upper()}")
    print("="*70)
    
    if 'description' in config:
        print(f"\n📝 {config['description']}\n")
    
    # Конвертуємо списки у кортежі (для параметрів як components_per_product)
    for key, value in config_clean.items():
        if isinstance(value, list) and len(value) == 2:
            config_clean[key] = tuple(value)
    
    try:
        generator = SyntheticDataGenerator(**config_clean)
        data = generator.generate_all()
        
        print("\n✅ УСПІШНО!")
        print(f"📁 Дані збережено у: {config_clean.get('output_dir', './data')}")
        
        return data
    except Exception as e:
        print(f"\n❌ ПОМИЛКА: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


def main():
    """Головна функція"""
    parser = argparse.ArgumentParser(
        description='Запуск генератора синтетичних даних з конфігурації',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Приклади:
  python run_with_config.py basic           # Базова конфігурація
  python run_with_config.py realistic       # Реалістична конфігурація
  python run_with_config.py --list          # Показати всі конфігурації
  python run_with_config.py -c custom.yaml small_test  # Власний файл
        """
    )
    
    parser.add_argument(
        'config_name',
        nargs='?',
        help='Назва конфігурації для запуску'
    )
    
    parser.add_argument(
        '-l', '--list',
        action='store_true',
        help='Показати список доступних конфігурацій'
    )
    
    parser.add_argument(
        '-c', '--config-file',
        default='configs.yaml',
        help='Шлях до файлу конфігурації (за замовчуванням: configs.yaml)'
    )
    
    args = parser.parse_args()
    
    # Завантажуємо конфігурації
    configs = load_configs(args.config_file)
    
    # Список конфігурацій
    if args.list:
        list_configs(configs)
        return
    
    # Якщо не вказано конфігурацію
    if not args.config_name:
        print("❌ Не вказано конфігурацію\n")
        parser.print_help()
        print("\n💡 Використовуйте --list щоб побачити доступні конфігурації")
        sys.exit(1)
    
    # Запуск генератора
    run_config(args.config_name, configs)


if __name__ == "__main__":
    main()
