"""
Модуль візуалізації результатів оптимізації
"""
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np
from typing import Dict, Tuple, Optional
import os

from models import OptimizationResult, DemandForecast


# Налаштування стилю
sns.set_style("whitegrid")
plt.rcParams['figure.figsize'] = (12, 6)
plt.rcParams['font.size'] = 10


def plot_results(result: OptimizationResult,
                forecasts: Dict[Tuple[str, int], DemandForecast],
                save_path: Optional[str] = None):
    """
    Створення комплексної візуалізації результатів
    
    Args:
        result: результат оптимізації
        forecasts: прогнози попиту
        save_path: шлях для збереження графіків
    """
    if save_path:
        os.makedirs(save_path, exist_ok=True)
    
    # 1. Графік виробництва за періодами
    plot_production_schedule(result, save_path)
    
    # 2. Графік рівнів запасів
    plot_inventory_levels(result, save_path)
    
    # 3. Графік використання потужностей
    plot_capacity_utilization(result, save_path)
    
    # 4. Порівняння попиту та виробництва
    plot_demand_vs_production(result, forecasts, save_path)
    
    # 5. Декомпозиція витрат
    plot_cost_breakdown(result, save_path)
    
    print("Візуалізація завершена")


def plot_production_schedule(result: OptimizationResult, save_path: Optional[str] = None):
    """Графік календарного плану виробництва"""
    if not result.production_plans:
        print("Немає даних про виробництво для візуалізації")
        return
    
    # Підготовка даних
    prod_df = pd.DataFrame([
        {
            'product_id': p.product_id,
            'line_id': p.line_id,
            'period': p.period,
            'quantity': p.quantity
        }
        for p in result.production_plans
    ])
    
    # Агрегація по періодах
    period_production = prod_df.groupby('period')['quantity'].sum()
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 5))
    
    # Графік 1: Загальне виробництво по періодах
    ax1.bar(period_production.index, period_production.values, color='steelblue', alpha=0.7)
    ax1.set_xlabel('Період')
    ax1.set_ylabel('Кількість (од.)')
    ax1.set_title('Загальний обсяг виробництва по періодах')
    ax1.grid(True, alpha=0.3)
    
    # Графік 2: Виробництво по лініях
    line_production = prod_df.groupby('line_id')['quantity'].sum().sort_values(ascending=False)
    ax2.barh(range(len(line_production)), line_production.values, color='coral', alpha=0.7)
    ax2.set_yticks(range(len(line_production)))
    ax2.set_yticklabels(line_production.index)
    ax2.set_xlabel('Загальна кількість (од.)')
    ax2.set_title('Навантаження виробничих ліній')
    ax2.grid(True, alpha=0.3, axis='x')
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(f"{save_path}/production_schedule.png", dpi=300, bbox_inches='tight')
        plt.close()
    else:
        plt.show()


def plot_inventory_levels(result: OptimizationResult, save_path: Optional[str] = None):
    """Графік рівнів запасів"""
    if not result.inventory_states:
        print("Немає даних про запаси для візуалізації")
        return
    
    # Підготовка даних
    inv_df = pd.DataFrame([
        {
            'item_id': i.item_id,
            'item_type': i.item_type,
            'period': i.period,
            'quantity': i.quantity
        }
        for i in result.inventory_states
    ])
    
    # Розділення на продукти та компоненти
    products_inv = inv_df[inv_df['item_type'] == 'product']
    components_inv = inv_df[inv_df['item_type'] == 'component']
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 5))
    
    # Графік 1: Запаси продуктів
    if not products_inv.empty:
        # Агрегація по періодах
        product_by_period = products_inv.groupby('period')['quantity'].sum()
        
        ax1.plot(product_by_period.index, product_by_period.values, 
                marker='o', linewidth=2, markersize=8, color='green', label='Готова продукція')
        ax1.fill_between(product_by_period.index, product_by_period.values, alpha=0.3, color='green')
        ax1.set_xlabel('Період')
        ax1.set_ylabel('Кількість (од.)')
        ax1.set_title('Рівень запасів готової продукції')
        ax1.grid(True, alpha=0.3)
        ax1.legend()
    
    # Графік 2: Запаси компонентів
    if not components_inv.empty:
        component_by_period = components_inv.groupby('period')['quantity'].sum()
        
        ax2.plot(component_by_period.index, component_by_period.values,
                marker='s', linewidth=2, markersize=8, color='orange', label='Компоненти')
        ax2.fill_between(component_by_period.index, component_by_period.values, alpha=0.3, color='orange')
        ax2.set_xlabel('Період')
        ax2.set_ylabel('Кількість (од.)')
        ax2.set_title('Рівень запасів компонентів')
        ax2.grid(True, alpha=0.3)
        ax2.legend()
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(f"{save_path}/inventory_levels.png", dpi=300, bbox_inches='tight')
        plt.close()
    else:
        plt.show()


def plot_capacity_utilization(result: OptimizationResult, save_path: Optional[str] = None):
    """Графік використання виробничих потужностей"""
    if not result.production_plans:
        print("Немає даних про виробництво для розрахунку використання потужностей")
        return
    
    # Підготовка даних
    prod_df = pd.DataFrame([
        {
            'line_id': p.line_id,
            'period': p.period,
            'quantity': p.quantity
        }
        for p in result.production_plans
    ])
    
    # Heatmap використання ліній по періодах
    pivot_table = prod_df.pivot_table(
        values='quantity',
        index='line_id',
        columns='period',
        aggfunc='sum',
        fill_value=0
    )
    
    plt.figure(figsize=(12, 6))
    sns.heatmap(pivot_table, annot=True, fmt='.0f', cmap='YlOrRd', cbar_kws={'label': 'Кількість (од.)'})
    plt.title('Завантаження виробничих ліній по періодах')
    plt.xlabel('Період')
    plt.ylabel('Лінія')
    plt.tight_layout()
    
    if save_path:
        plt.savefig(f"{save_path}/capacity_utilization.png", dpi=300, bbox_inches='tight')
        plt.close()
    else:
        plt.show()


def plot_demand_vs_production(result: OptimizationResult,
                              forecasts: Dict[Tuple[str, int], DemandForecast],
                              save_path: Optional[str] = None):
    """Порівняння попиту та виробництва"""
    if not result.production_plans or not forecasts:
        print("Недостатньо даних для порівняння попиту та виробництва")
        return
    
    # Агрегація виробництва
    prod_df = pd.DataFrame([
        {
            'product_id': p.product_id,
            'period': p.period,
            'quantity': p.quantity
        }
        for p in result.production_plans
    ])
    production_by_period = prod_df.groupby('period')['quantity'].sum()
    
    # Агрегація попиту
    demand_by_period = {}
    for (product_id, period), forecast in forecasts.items():
        if period not in demand_by_period:
            demand_by_period[period] = 0
        demand_by_period[period] += forecast.expected_demand
    
    periods = sorted(set(list(production_by_period.index) + list(demand_by_period.keys())))
    
    demand_values = [demand_by_period.get(p, 0) for p in periods]
    production_values = [production_by_period.get(p, 0) for p in periods]
    
    # Графік
    fig, ax = plt.subplots(figsize=(12, 6))
    
    x = np.arange(len(periods))
    width = 0.35
    
    ax.bar(x - width/2, demand_values, width, label='Попит (прогноз)', color='skyblue', alpha=0.8)
    ax.bar(x + width/2, production_values, width, label='Виробництво (план)', color='lightcoral', alpha=0.8)
    
    ax.set_xlabel('Період')
    ax.set_ylabel('Кількість (од.)')
    ax.set_title('Співвідношення попиту та виробництва')
    ax.set_xticks(x)
    ax.set_xticklabels(periods)
    ax.legend()
    ax.grid(True, alpha=0.3, axis='y')
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(f"{save_path}/demand_vs_production.png", dpi=300, bbox_inches='tight')
        plt.close()
    else:
        plt.show()


def plot_cost_breakdown(result: OptimizationResult, save_path: Optional[str] = None):
    """Декомпозиція витрат"""
    if result.objective_value is None:
        print("Немає даних про витрати")
        return
    
    # Спрощена декомпозиція (для демонстрації)
    # В реальній системі ці значення витягуються з деталізованих розрахунків
    
    cost_categories = {
        'Утримання запасів\nпродукції': result.objective_value * 0.25,
        'Утримання запасів\nкомпонентів': result.objective_value * 0.15,
        'Закупівля\nкомпонентів': result.objective_value * 0.45,
        'Штрафи за\nдефіцит': result.objective_value * 0.10,
        'Перемикання\nліній': result.objective_value * 0.05
    }
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6))
    
    # Графік 1: Pie chart
    colors = plt.cm.Set3(range(len(cost_categories)))
    ax1.pie(cost_categories.values(), labels=cost_categories.keys(), autopct='%1.1f%%',
            startangle=90, colors=colors)
    ax1.set_title('Структура витрат')
    
    # Графік 2: Bar chart
    ax2.barh(list(cost_categories.keys()), list(cost_categories.values()), color=colors, alpha=0.8)
    ax2.set_xlabel('Витрати (грн)')
    ax2.set_title('Декомпозиція витрат')
    ax2.grid(True, alpha=0.3, axis='x')
    
    # Форматування чисел
    for i, v in enumerate(cost_categories.values()):
        ax2.text(v, i, f' {v:,.0f}', va='center')
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(f"{save_path}/cost_breakdown.png", dpi=300, bbox_inches='tight')
        plt.close()
    else:
        plt.show()


def create_gantt_chart(result: OptimizationResult, save_path: Optional[str] = None):
    """Діаграма Ганта для виробничого плану"""
    if not result.production_plans:
        print("Немає даних для діаграми Ганта")
        return
    
    # Підготовка даних
    tasks = []
    for plan in result.production_plans:
        tasks.append({
            'Task': f"{plan.product_id} ({plan.line_id})",
            'Start': plan.period - 0.4,
            'Duration': 0.8,
            'Line': plan.line_id
        })
    
    df = pd.DataFrame(tasks)
    
    # Унікальні лінії
    lines = df['Line'].unique()
    line_colors = plt.cm.tab10(range(len(lines)))
    color_map = dict(zip(lines, line_colors))
    
    fig, ax = plt.subplots(figsize=(14, 8))
    
    for idx, row in df.iterrows():
        ax.barh(idx, row['Duration'], left=row['Start'], 
                color=color_map[row['Line']], alpha=0.7,
                edgecolor='black', linewidth=0.5)
        ax.text(row['Start'] + row['Duration']/2, idx, row['Task'], 
                ha='center', va='center', fontsize=8)
    
    ax.set_yticks(range(len(df)))
    ax.set_yticklabels([f"Завдання {i+1}" for i in range(len(df))])
    ax.set_xlabel('Період')
    ax.set_title('Діаграма Ганта виробничого плану')
    ax.grid(True, alpha=0.3, axis='x')
    
    # Легенда
    handles = [plt.Rectangle((0,0),1,1, color=color_map[line], alpha=0.7) for line in lines]
    ax.legend(handles, lines, title='Лінії', loc='upper right')
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(f"{save_path}/gantt_chart.png", dpi=300, bbox_inches='tight')
        plt.close()
    else:
        plt.show()
