"""
Модуль генерації синтетичних даних для тестування модуль_min.

Створює узгоджені CSV файли:
- products.csv
- components.csv
- production_lines.csv
- line_products.csv
- bom.csv
- sales_history.csv
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import json


class SyntheticDataGenerator:
    """Генератор синтетичних даних для оптимізаційної моделі."""
    
    def __init__(
        self,
        n_products: int = 100,
        n_components: int = 300,
        n_lines: int = 15,
        planning_horizon: int = 8,
        history_periods: int = 104,
        components_per_product: Tuple[int, int] = (3, 6),
        products_per_line: Tuple[int, int] = (5, 10),
        dedicated_product_share: float = 0.50,
        dedicated_lines_per_product: int = 2,
        shared_min_lines_per_product: Tuple[int, int] = (2, 3),
        random_seed: int = 42,
        output_dir: Optional[str] = None
    ):
        """
        Ініціалізація генератора.
        
        Args:
            n_products: кількість продуктів
            n_components: кількість компонентів
            n_lines: кількість виробничих ліній
            planning_horizon: горизонт планування (періодів)
            history_periods: кількість періодів історії продажів
            components_per_product: (мін, макс) компонентів на продукт
            products_per_line: (мін, макс) продуктів на лінію
            random_seed: seed для відтворюваності
            output_dir: директорія для збереження CSV
        """
        self.n_products = n_products
        self.n_components = n_components
        self.n_lines = n_lines
        self.planning_horizon = planning_horizon
        self.history_periods = history_periods
        self.components_per_product = components_per_product
        self.products_per_line = products_per_line
        self.dedicated_product_share = float(dedicated_product_share)
        self.dedicated_lines_per_product = int(dedicated_lines_per_product)
        self.shared_min_lines_per_product = (
            int(shared_min_lines_per_product[0]),
            int(shared_min_lines_per_product[1]),
        )
        self.random_seed = random_seed

        if output_dir is None:
            base_dir = Path(__file__).resolve().parents[1]
            self.output_dir = (base_dir / "синтетичні дані" / "data1").resolve()
        else:
            self.output_dir = Path(output_dir)
        
        # Встановлюємо seed
        np.random.seed(random_seed)
        
        # Створюємо директорію якщо не існує
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Зберігаємо згенеровані дані
        self.products = None
        self.components = None
        self.production_lines = None
        self.line_products = None
        self.bom = None
        self.sales_history = None

        self._dedicated_products = None
        self._shared_products = None
        self._shared_line_ids = None
        self._dedicated_line_ids = None
        
    def generate_all(self) -> Dict[str, pd.DataFrame]:
        """
        Генерує всі необхідні CSV файли.
        
        Returns:
            Dict з усіма згенерованими DataFrame
        """
        print("=" * 60)
        print("ГЕНЕРАЦІЯ СИНТЕТИЧНИХ ДАНИХ")
        print("=" * 60)
        
        # Генеруємо дані в правильному порядку (щоб зберегти зв'язки)
        self.products = self._generate_products()
        self.components = self._generate_components()
        self.production_lines = self._generate_production_lines()
        self.line_products = self._generate_line_products()
        self.bom = self._generate_bom()
        self._adjust_stockout_penalties_by_bom_cost()
        self.sales_history = self._generate_sales_history()
        
        # Валідуємо узгодженість
        self._validate_consistency()
        
        # Зберігаємо у CSV
        self._save_all()
        
        # Друкуємо статистику
        self._print_summary()
        
        return {
            'products': self.products,
            'components': self.components,
            'production_lines': self.production_lines,
            'line_products': self.line_products,
            'bom': self.bom,
            'sales_history': self.sales_history
        }
    
    def _generate_products(self) -> pd.DataFrame:
        """Генерує products.csv"""
        print("\n[1/6] Генерація продуктів...")
        
        products = []
        for i in range(1, self.n_products + 1):
            product_id = f"P{i:03d}"
            products.append({
                'id': product_id,
                'name': f'Product_{product_id}',
                'volume': np.round(np.random.uniform(0.5, 5.0), 2),
                'holding_cost': np.round(np.random.uniform(1.0, 10.0), 2),
                'stockout_penalty': np.round(np.random.uniform(50.0, 250.0), 2),
                'initial_inventory': np.round(np.random.uniform(200, 450), 1)
            })
        
        df = pd.DataFrame(products)
        print(f"  ✓ Згенеровано {len(df)} продуктів")
        return df

    def _adjust_stockout_penalties_by_bom_cost(self) -> None:
        if self.products is None or self.components is None or self.bom is None:
            return

        if len(self.products) == 0 or len(self.components) == 0 or len(self.bom) == 0:
            return

        if "procurement_cost" not in self.components.columns:
            return

        comp_cost = (
            self.components[["id", "procurement_cost"]]
            .copy()
            .assign(id=lambda d: d["id"].astype(str))
        )
        comp_cost["procurement_cost"] = pd.to_numeric(comp_cost["procurement_cost"], errors="coerce").fillna(0.0)
        comp_cost_map = dict(zip(comp_cost["id"].tolist(), comp_cost["procurement_cost"].tolist()))

        b = self.bom.copy()
        if not {"product_id", "component_id", "quantity"}.issubset(set(b.columns)):
            return

        b["product_id"] = b["product_id"].astype(str)
        b["component_id"] = b["component_id"].astype(str)
        b["quantity"] = pd.to_numeric(b["quantity"], errors="coerce").fillna(0.0)

        b["comp_unit_cost"] = b["component_id"].map(lambda cid: float(comp_cost_map.get(str(cid), 0.0)))
        b["bom_cost"] = b["quantity"] * b["comp_unit_cost"]
        bom_unit_cost_by_product = b.groupby("product_id")["bom_cost"].sum().to_dict()

        p = self.products.copy()
        p["id"] = p["id"].astype(str)
        p["stockout_penalty"] = pd.to_numeric(p["stockout_penalty"], errors="coerce").fillna(0.0)

        new_penalties = []
        for pid, old_pen in zip(p["id"].tolist(), p["stockout_penalty"].tolist()):
            unit_cost = float(bom_unit_cost_by_product.get(str(pid), 0.0))
            target_pen = 2.0 * unit_cost
            new_penalties.append(float(max(float(old_pen), float(target_pen))))

        p["stockout_penalty"] = new_penalties
        self.products = p
    
    def _generate_components(self) -> pd.DataFrame:
        """Генерує components.csv"""
        print("\n[2/6] Генерація компонентів...")
        
        components = []
        for i in range(1, self.n_components + 1):
            component_id = f"C{i:03d}"
            components.append({
                'id': component_id,
                'name': f'Component_{component_id}',
                'volume': np.round(np.random.uniform(0.1, 2.0), 2),
                'holding_cost': np.round(np.random.uniform(0.5, 5.0), 2),
                'procurement_cost': np.round(np.random.uniform(5.0, 50.0), 2),
                'lead_time': np.random.randint(0, 4),
                'initial_inventory': np.round(np.random.uniform(0, 100), 1)
            })
        
        df = pd.DataFrame(components)
        print(f"  ✓ Згенеровано {len(df)} компонентів")
        return df
    
    def _generate_production_lines(self) -> pd.DataFrame:
        """Генерує production_lines.csv"""
        print("\n[3/6] Генерація виробничих ліній...")

        product_ids = [str(x) for x in self.products['id'].astype(str).tolist()]
        np.random.shuffle(product_ids)
        n_dedicated_products = int(round(len(product_ids) * self.dedicated_product_share))
        dedicated_products = sorted(product_ids[:n_dedicated_products])
        shared_products = sorted(product_ids[n_dedicated_products:])

        self._dedicated_products = dedicated_products
        self._shared_products = shared_products

        lines = []

        shared_line_ids = []
        for i in range(1, self.n_lines + 1):
            line_id = f"L{i:02d}"
            shared_line_ids.append(line_id)
            lines.append(
                {
                    'line_id': line_id,
                    'name': f'Line_{line_id}',
                    'capacity_hours': np.round(np.random.uniform(320, 420), 1),
                }
            )

        dedicated_line_ids = []
        for pid in dedicated_products:
            for k in range(1, self.dedicated_lines_per_product + 1):
                line_id = f"D_{pid}_{k}"
                dedicated_line_ids.append(line_id)
                lines.append(
                    {
                        'line_id': line_id,
                        'name': f'Line_{line_id}',
                        'capacity_hours': np.round(np.random.uniform(320, 420), 1),
                    }
                )

        self._shared_line_ids = shared_line_ids
        self._dedicated_line_ids = dedicated_line_ids

        df = pd.DataFrame(lines)
        print(f"  ✓ Згенеровано {len(df)} ліній")
        return df
    
    def _generate_line_products(self) -> pd.DataFrame:
        """Генерує line_products.csv з сумісностями та параметрами виробництва"""
        print("\n[4/6] Генерація сумісностей ліній і продуктів...")

        line_products = []

        dedicated_products = [str(x) for x in (self._dedicated_products or [])]
        shared_products = [str(x) for x in (self._shared_products or [])]
        shared_line_ids = [str(x) for x in (self._shared_line_ids or [])]
        dedicated_line_ids = [str(x) for x in (self._dedicated_line_ids or [])]

        if not shared_line_ids:
            shared_line_ids = [str(x) for x in self.production_lines['line_id'].astype(str).tolist()]

        # 1) Виділені лінії: тільки 1 продукт на лінію, по 2 лінії на продукт.
        for pid in dedicated_products:
            for k in range(1, self.dedicated_lines_per_product + 1):
                line_id = f"D_{pid}_{k}"
                line_products.append(
                    {
                        'line_id': line_id,
                        'product_id': pid,
                        'production_time': np.round(np.random.uniform(0.5, 3.0), 2),
                        'setup_cost': np.round(np.random.uniform(100, 500), 2),
                        'min_batch': np.round(np.random.uniform(5, 20), 1),
                    }
                )

        # 2) Спільний пул: перекриття як раніше, але тільки між shared-продуктами.
        if shared_products:
            for line_id in shared_line_ids:
                n_products_for_line = np.random.randint(
                    self.products_per_line[0],
                    self.products_per_line[1] + 1
                )

                selected_products = np.random.choice(
                    np.array(shared_products, dtype=object),
                    size=min(n_products_for_line, len(shared_products)),
                    replace=False,
                )

                for product_id in selected_products:
                    line_products.append(
                        {
                            'line_id': str(line_id),
                            'product_id': str(product_id),
                            'production_time': np.round(np.random.uniform(0.5, 3.0), 2),
                            'setup_cost': np.round(np.random.uniform(100, 500), 2),
                            'min_batch': np.round(np.random.uniform(5, 20), 1),
                        }
                    )

        # 3) Гарантія для shared: мінімум 2–3 альтернативні лінії на продукт.
        #    (для dedicated це не потрібно — вони вже покриті виділеними лініями)
        if shared_products and shared_line_ids:
            existing_pairs = {(r['line_id'], r['product_id']) for r in line_products}
            for pid in shared_products:
                current_lines = {lid for (lid, p) in existing_pairs if p == pid and lid in shared_line_ids}
                target_k = int(
                    np.random.randint(
                        self.shared_min_lines_per_product[0],
                        self.shared_min_lines_per_product[1] + 1,
                    )
                )
                if len(shared_line_ids) < target_k:
                    target_k = len(shared_line_ids)

                if len(current_lines) >= target_k:
                    continue

                missing_k = target_k - len(current_lines)
                candidate_lines = [lid for lid in shared_line_ids if lid not in current_lines]
                if not candidate_lines:
                    continue

                add_lines = np.random.choice(
                    np.array(candidate_lines, dtype=object),
                    size=min(missing_k, len(candidate_lines)),
                    replace=False,
                )
                for lid in add_lines:
                    if (str(lid), str(pid)) in existing_pairs:
                        continue
                    line_products.append(
                        {
                            'line_id': str(lid),
                            'product_id': str(pid),
                            'production_time': np.round(np.random.uniform(0.5, 3.0), 2),
                            'setup_cost': np.round(np.random.uniform(100, 500), 2),
                            'min_batch': 0.0,
                        }
                    )
                    existing_pairs.add((str(lid), str(pid)))

        df = pd.DataFrame(line_products)

        # Додаткова гарантія (на випадок крайніх параметрів): кожен продукт має бути покритий.
        if len(df) > 0:
            covered_products = set(df['product_id'].astype(str).unique().tolist())
        else:
            covered_products = set()

        all_products = set(self.products['id'].astype(str).tolist())
        missing_products = sorted(list(all_products - covered_products))

        if missing_products:
            all_line_ids = self.production_lines['line_id'].astype(str).tolist() + dedicated_line_ids
            for pid in missing_products:
                line_id = str(np.random.choice(all_line_ids))
                line_products.append(
                    {
                        'line_id': line_id,
                        'product_id': pid,
                        'production_time': np.round(np.random.uniform(0.5, 3.0), 2),
                        'setup_cost': np.round(np.random.uniform(100, 500), 2),
                        'min_batch': 0.0,
                    }
                )

            df = pd.DataFrame(line_products)

        # Унікалізація пар (line_id, product_id)
        if len(df) > 0:
            df = df.drop_duplicates(subset=['line_id', 'product_id'], keep='first').reset_index(drop=True)

        print(f"  ✓ Згенеровано {len(df)} сумісностей лінія-продукт")
        return df
    
    def _generate_bom(self) -> pd.DataFrame:
        """Генерує bom.csv (Bill of Materials)"""
        print("\n[5/6] Генерація BOM (специфікацій)...")
        
        bom_entries = []
        
        for product_id in self.products['id']:
            # Кількість компонентів для цього продукту
            n_components = np.random.randint(
                self.components_per_product[0],
                self.components_per_product[1] + 1
            )
            
            # Вибираємо випадкові компоненти
            selected_components = np.random.choice(
                self.components['id'].values,
                size=min(n_components, len(self.components)),
                replace=False
            )
            
            for component_id in selected_components:
                bom_entries.append({
                    'product_id': product_id,
                    'component_id': component_id,
                    'quantity': np.round(np.random.uniform(1.0, 5.0), 2)
                })
        
        df = pd.DataFrame(bom_entries)
        print(f"  ✓ Згенеровано {len(df)} BOM записів")
        return df
    
    def _generate_sales_history(self) -> pd.DataFrame:
        """
        Генерує sales_history.csv з різними патернами попиту.
        
        Типи попиту:
        - Звичайний стохастичний (60% продуктів)
        - Переривчастий/intermittent (30% продуктів)
        - Зі сплесками (10% продуктів)
        """
        print("\n[6/6] Генерація історії продажів...")
        
        sales_records = []
        
        # Початкова дата
        start_date = datetime(2024, 1, 1)
        dates = [start_date + timedelta(weeks=i) for i in range(self.history_periods)]
        
        # Розподіляємо продукти по типах попиту
        n_products = len(self.products)
        n_normal = int(n_products * 0.6)
        n_intermittent = int(n_products * 0.3)
        n_spiky = n_products - n_normal - n_intermittent
        
        products_list = self.products['id'].tolist()
        np.random.shuffle(products_list)
        
        products_normal = products_list[:n_normal]
        products_intermittent = products_list[n_normal:n_normal + n_intermittent]
        products_spiky = products_list[n_normal + n_intermittent:]
        
        demand_stats = {
            'normal': 0,
            'intermittent': 0,
            'spiky': 0,
            'total_zeros': 0
        }
        
        for product_id in self.products['id']:
            # Визначаємо базовий рівень попиту
            base_demand = np.random.uniform(10, 100)
            
            for date in dates:
                if product_id in products_normal:
                    # Звичайний стохастичний попит
                    demand = base_demand + np.random.normal(0, base_demand * 0.3)
                    demand = max(0, demand)
                    demand_stats['normal'] += 1
                    
                elif product_id in products_intermittent:
                    # Переривчастий попит (40% ймовірність нуля)
                    if np.random.random() < 0.4:
                        demand = 0
                        demand_stats['total_zeros'] += 1
                    else:
                        demand = base_demand + np.random.normal(0, base_demand * 0.4)
                        demand = max(0, demand)
                    demand_stats['intermittent'] += 1
                    
                else:  # products_spiky
                    # Попит зі сплесками (10% ймовірність сплеску)
                    if np.random.random() < 0.1:
                        # Сплеск: в 3-5 разів більше
                        demand = base_demand * np.random.uniform(3, 5)
                    else:
                        demand = base_demand + np.random.normal(0, base_demand * 0.25)
                        demand = max(0, demand)
                    demand_stats['spiky'] += 1
                
                sales_records.append({
                    'date': date.strftime('%Y-%m-%d'),
                    'product_id': product_id,
                    'quantity': np.round(demand, 1)
                })
        
        df = pd.DataFrame(sales_records)
        
        print(f"  ✓ Згенеровано {len(df)} записів продажів")
        print(f"    - Нормальний попит: {len(products_normal)} продуктів")
        print(f"    - Переривчастий: {len(products_intermittent)} продуктів")
        print(f"    - Зі сплесками: {len(products_spiky)} продуктів")
        print(f"    - Частка нульових продажів: {demand_stats['total_zeros']/len(df)*100:.1f}%")
        
        return df
    
    def _validate_consistency(self):
        """Валідує узгодженість даних"""
        print("\n" + "=" * 60)
        print("ВАЛІДАЦІЯ УЗГОДЖЕНОСТІ ДАНИХ")
        print("=" * 60)
        
        errors = []
        
        # Перевірка 1: sales_history -> products
        sales_products = set(self.sales_history['product_id'].unique())
        existing_products = set(self.products['id'].unique())
        invalid_sales = sales_products - existing_products
        if invalid_sales:
            errors.append(f"❌ sales_history містить неіснуючі product_id: {invalid_sales}")
        else:
            print("✓ sales_history: всі product_id існують")
        
        # Перевірка 2: bom -> components
        bom_components = set(self.bom['component_id'].unique())
        existing_components = set(self.components['id'].unique())
        invalid_bom = bom_components - existing_components
        if invalid_bom:
            errors.append(f"❌ bom містить неіснуючі component_id: {invalid_bom}")
        else:
            print("✓ bom: всі component_id існують")
        
        # Перевірка 3: bom -> products
        bom_products = set(self.bom['product_id'].unique())
        invalid_bom_prod = bom_products - existing_products
        if invalid_bom_prod:
            errors.append(f"❌ bom містить неіснуючі product_id: {invalid_bom_prod}")
        else:
            print("✓ bom: всі product_id існують")
        
        # Перевірка 4: line_products -> production_lines
        lp_lines = set(self.line_products['line_id'].unique())
        existing_lines = set(self.production_lines['line_id'].unique())
        invalid_lp_lines = lp_lines - existing_lines
        if invalid_lp_lines:
            errors.append(f"❌ line_products містить неіснуючі line_id: {invalid_lp_lines}")
        else:
            print("✓ line_products: всі line_id існують")
        
        # Перевірка 5: line_products -> products
        lp_products = set(self.line_products['product_id'].unique())
        invalid_lp_prod = lp_products - existing_products
        if invalid_lp_prod:
            errors.append(f"❌ line_products містить неіснуючі product_id: {invalid_lp_prod}")
        else:
            print("✓ line_products: всі product_id існують")
        
        # Перевірка 6: позитивні значення
        checks = [
            (self.products, 'volume', 'products'),
            (self.components, 'volume', 'components'),
            (self.production_lines, 'capacity_hours', 'production_lines'),
            (self.line_products, 'production_time', 'line_products'),
        ]
        
        for df, col, name in checks:
            if (df[col] <= 0).any():
                errors.append(f"❌ {name}.{col} містить невалідні значення (<= 0)")
            else:
                print(f"✓ {name}.{col}: всі значення > 0")
        
        # Перевірка 7: унікальність ID
        if self.products['id'].duplicated().any():
            errors.append("❌ products.id містить дублікати")
        else:
            print("✓ products.id: всі ID унікальні")
        
        if self.components['id'].duplicated().any():
            errors.append("❌ components.id містить дублікати")
        else:
            print("✓ components.id: всі ID унікальні")
        
        if self.production_lines['line_id'].duplicated().any():
            errors.append("❌ production_lines.line_id містить дублікати")
        else:
            print("✓ production_lines.line_id: всі ID унікальні")
        
        # Підсумок валідації
        print("\n" + "=" * 60)
        if errors:
            print("ВАЛІДАЦІЯ ПРОВАЛЕНА!")
            for error in errors:
                print(error)
            raise ValueError("Дані не пройшли валідацію узгодженості")
        else:
            print("✅ ВСІ ПЕРЕВІРКИ ПРОЙДЕНО УСПІШНО")
        print("=" * 60)
    
    def _save_all(self):
        """Зберігає всі DataFrame у CSV файли"""
        print("\n" + "=" * 60)
        print("ЗБЕРЕЖЕННЯ CSV ФАЙЛІВ")
        print("=" * 60)
        
        files = [
            (self.products, 'products.csv'),
            (self.components, 'components.csv'),
            (self.production_lines, 'production_lines.csv'),
            (self.line_products, 'line_products.csv'),
            (self.bom, 'bom.csv'),
            (self.sales_history, 'sales_history.csv')
        ]
        
        for df, filename in files:
            filepath = self.output_dir / filename
            df.to_csv(filepath, index=False)
            print(f"  ✓ {filename} ({len(df)} рядків)")
        
        # Зберігаємо також конфігурацію генератора
        config = {
            'n_products': self.n_products,
            'n_components': self.n_components,
            'n_lines': self.n_lines,
            'planning_horizon': self.planning_horizon,
            'history_periods': self.history_periods,
            'components_per_product': self.components_per_product,
            'products_per_line': self.products_per_line,
            'random_seed': self.random_seed,
            'generated_at': datetime.now().isoformat()
        }
        
        config_path = self.output_dir / 'generation_config.json'
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        print(f"  ✓ generation_config.json")
        
        print(f"\n📁 Файли збережено у: {self.output_dir.absolute()}")
    
    def _print_summary(self):
        """Друкує підсумкову статистику"""
        print("\n" + "=" * 60)
        print("ПІДСУМКОВА СТАТИСТИКА")
        print("=" * 60)
        
        print(f"\n📊 Розміри даних:")
        print(f"  • Продукти: {len(self.products)}")
        print(f"  • Компоненти: {len(self.components)}")
        print(f"  • Виробничі лінії: {len(self.production_lines)}")
        print(f"  • Сумісності лінія-продукт: {len(self.line_products)}")
        print(f"  • BOM записи: {len(self.bom)}")
        print(f"  • Історія продажів: {len(self.sales_history)} записів")
        
        print(f"\n📈 Характеристики попиту:")
        avg_demand = self.sales_history['quantity'].mean()
        total_zeros = (self.sales_history['quantity'] == 0).sum()
        zero_pct = total_zeros / len(self.sales_history) * 100
        print(f"  • Середній попит: {avg_demand:.1f} од.")
        print(f"  • Частка нульових продажів: {zero_pct:.1f}%")
        print(f"  • Діапазон попиту: {self.sales_history['quantity'].min():.1f} - {self.sales_history['quantity'].max():.1f}")
        
        print(f"\n🏭 Характеристики виробництва:")
        avg_capacity = self.production_lines['capacity_hours'].mean()
        avg_prod_time = self.line_products['production_time'].mean()
        avg_products_per_line = len(self.line_products) / len(self.production_lines)
        print(f"  • Середня потужність лінії: {avg_capacity:.1f} год/період")
        print(f"  • Середній час виробництва: {avg_prod_time:.2f} год/од")
        print(f"  • Середня кількість продуктів на лінію: {avg_products_per_line:.1f}")
        
        print(f"\n📦 Характеристики BOM:")
        avg_components = len(self.bom) / len(self.products)
        avg_quantity = self.bom['quantity'].mean()
        print(f"  • Середня кількість компонентів на продукт: {avg_components:.1f}")
        print(f"  • Середня кількість компонента в BOM: {avg_quantity:.2f}")
        
        print(f"\n💰 Економічні параметри:")
        print(f"  • Holding cost (продукти): {self.products['holding_cost'].mean():.2f} ± {self.products['holding_cost'].std():.2f}")
        print(f"  • Stockout penalty: {self.products['stockout_penalty'].mean():.2f} ± {self.products['stockout_penalty'].std():.2f}")
        print(f"  • Procurement cost (компоненти): {self.components['procurement_cost'].mean():.2f} ± {self.components['procurement_cost'].std():.2f}")
        print(f"  • Setup cost: {self.line_products['setup_cost'].mean():.2f} ± {self.line_products['setup_cost'].std():.2f}")
        
        print("\n" + "=" * 60)
        print("✅ ГЕНЕРАЦІЯ ЗАВЕРШЕНА УСПІШНО")
        print("=" * 60 + "\n")


def main():
    """Головна функція для запуску генератора"""
    
    # Конфігурація за замовчуванням (можна змінити)
    generator = SyntheticDataGenerator(
        n_products=20,
        n_components=40,
        n_lines=3,
        planning_horizon=8,
        history_periods=52,
        components_per_product=(3, 6),
        products_per_line=(5, 10),
        random_seed=42
    )
    
    # Генеруємо всі дані
    data = generator.generate_all()
    
    return data


if __name__ == "__main__":
    main()
