import sys
import os
import re
from pathlib import Path
import pandas as pd
import plotly.io as pio
from plotly.subplots import make_subplots

# Додаємо шлях до проєкту, щоб імпортувати існуючий модуль без його зміни
project_dir = Path(r"D:\PROJECTs\MY\OptimizationProject")
sys.path.append(str(project_dir))

from модуль_min.visualize_results import (
    ReportPaths, _read_csv, _read_json, _fig_kpi_table, _fig_backorders,
    _fig_inventory_products, _capacity_utilization_frame, _fig_capacity_heatmap,
    _fig_procurement, _fig_storage_distribution, _fig_storage_over_time,
    _fig_storage_treemap_by_period
)


def build_presentation_all_products():
    module_dir = project_dir / "модуль_min"
    results_case_dir = module_dir / "results" / "current_capacity"

    paths = ReportPaths(module_dir=module_dir, results_case_dir=results_case_dir)

    kpis = _read_json(paths.kpis_json)
    products = _read_csv(paths.products_csv)
    components = _read_csv(paths.components_csv)
    production_lines = _read_csv(paths.production_lines_csv)
    line_products = _read_csv(paths.line_products_csv)

    production_plans = _read_csv(paths.production_plans_csv) if paths.production_plans_csv.exists() else pd.DataFrame()
    procurement_plans = _read_csv(
        paths.procurement_plans_csv) if paths.procurement_plans_csv.exists() else pd.DataFrame()
    inventory_levels = _read_csv(paths.inventory_levels_csv) if paths.inventory_levels_csv.exists() else pd.DataFrame()

    # Встановлюємо надзвичайно великий top_n, щоб відмалювалися ВСІ продукти
    large_top_n = 999999

    fig_kpi = _fig_kpi_table(kpis)
    fig_inv = _fig_inventory_products(inventory_levels, products, top_n=large_top_n)

    cap_df = _capacity_utilization_frame(production_plans, production_lines, line_products)
    fig_cap = _fig_capacity_heatmap(cap_df)

    fig_proc = _fig_procurement(procurement_plans, components, top_n=large_top_n)

    if len(inventory_levels) > 0 and "period" in inventory_levels.columns:
        inventory_levels["period"] = pd.to_numeric(inventory_levels["period"], errors="coerce").fillna(1).astype(int)
        last_period = int(inventory_levels["period"].max())
    else:
        last_period = 1

    fig_storage_start = _fig_storage_distribution(
        products=products, components=components, inventory_levels=inventory_levels,
        period=1, title="Розподіл складу: початок", use_initial_for_period_1=True, top_n=large_top_n
    )
    fig_storage_end = _fig_storage_distribution(
        products=products, components=components, inventory_levels=inventory_levels,
        period=last_period, title="Розподіл складу: кінець", use_initial_for_period_1=True, top_n=large_top_n
    )

    fig_storage_steps = _fig_storage_treemap_by_period(
        products=products, components=components, inventory_levels=inventory_levels,
        top_n=large_top_n, use_initial_for_period_1=True,
    )

    storage_html_start_end = pio.to_html(
        make_subplots(rows=1, cols=2, specs=[[{"type": "treemap"}, {"type": "treemap"}]],
                      subplot_titles=("Початок", "Кінець"))
        .add_trace(fig_storage_start.data[0], row=1, col=1)
        .add_trace(fig_storage_end.data[0], row=1, col=2)
        .update_layout(height=750, margin=dict(l=10, r=10, t=60, b=10)),
        include_plotlyjs=False, full_html=False
    )

    kpi_desc = "<ul style='margin-top:0'><li><b>Service Level (сервісний рівень):</b> частка задоволеного попиту.</li><li><b>Capacity Utilization:</b> рівень завантаження виробничих ліній.</li><li><b>Total Cost:</b> сумарні витрати системи.</li><li><b>Storage Utilization:</b> частка використаного місця на складах.</li><li><b>Fill Rate:</b> показник виконання замовлень у повному обсязі.</li></ul><p style='margin:0'>Ці метрики дозволяють комплексно оцінювати ефективність роботи плану постачання.</p>"

    figs = [
        ("KPI (Ключові показники ефективності)", pio.to_html(fig_kpi, include_plotlyjs=False, full_html=False),
         kpi_desc),
        ("Запаси (Inventory - Усі продукти)", pio.to_html(fig_inv, include_plotlyjs=False, full_html=False),
         "<p>Динаміка залишків для всієї номенклатури готової продукції на складах по періодах. Показує загальний обсяг накопичення продукції та дозволяє ідентифікувати товари зі значним запасом.</p>"),
        ("Теплова карта завантаження ліній (Capacity Heatmap)",
         pio.to_html(fig_cap, include_plotlyjs=False, full_html=False),
         "<p>Візуалізація рівня використання кожної виробничої лінії з часом. Допомагає виявити 'вузькі місця' або недозавантажені потужності.</p>"),
        ("Закупівлі (Procurement - Усі компоненти)", pio.to_html(fig_proc, include_plotlyjs=False, full_html=False),
         "<p>Витрати на закупівлю по періодах для кожної позиції компонентів (сировини).</p>"),
        ("Початок та кінець періоду (Storage start/end)", storage_html_start_end,
         "<p>Порівняння обсягів зайнятого простору компонентами та готовою продукцією в перший та останній періоди планування.</p>"),
        ("Зміна структури складу по періодах (Анімація)",
         pio.to_html(fig_storage_steps, include_plotlyjs=False, full_html=False),
         "<p>Інтерактивний Treemap: відображає зміну об'ємів запасів крок за кроком для всієї номенклатури продуктів та компонентів.</p>"),
    ]

    slides_content = []

    slides_content.append('''
      <section>
        <h2>Система оптимізації виробництва та запасів</h2>
        <p>Презентація результатів моделювання базового сценарію <strong>Current Capacity</strong></p>
        <p style="font-size: 0.8em; color: #666;">Звіт з результатами роботи інтелектуальної системи підтримки рішень (DSS)</p>
      </section>

      <section>
        <h2 style="font-size: 1.0em;">Опис проєкту</h2>
        <ul style="font-size: 0.7em; text-align: left;">
          <li><b>Цільова функція (MILP):</b> Мінімізація сукупних витрат на горизонті планування (зберігання готової продукції та компонентів, закупівлі, штрафи за дефіцит, перемикання ліній).</li>
          <li><b>Обмеження:</b> Баланси (MRP-логіка), квоти, потужності ліній, місткість складів, перемикання, страхові запаси (SS).</li>
          <li><b>Рішення:</b> Прогнозування (Forecasting) на базі статистичних та ML алгоритмів (ARIMA, Prophet, XGBoost, LSTM) з використанням бібліотек Prophet, statsmodels, xgboost. Знаходження глобального оптимуму (Optimization Engine) на основі змішано-цілочисельного лінійного програмування (MILP) через солвери Gurobi, CPLEX, PuLP.</li>
          <li><b>Базовий сценарій (Current Capacity):</b> Розрахунок з використанням поточних наявних потужностей та обмежень.</li>
        </ul>
      </section>
    ''')

    for title, html_div, explanation in figs:
        # Патчер стилів для повноекранного відображення
        html_div = re.sub(r'height:\s*\d+px;?', 'height: 75vh;', html_div)
        html_div = re.sub(r'height:\s*100%;?', 'height: 75vh;', html_div)
        html_div = re.sub(r'width:\s*\d+px;?', 'width: 95vw;', html_div)
        if 'width:' not in html_div:
            html_div = html_div.replace('style="', 'style="width: 95vw; ')

        slides_content.append(f'''
        <section>
          <h2 style="font-size: 0.9em; margin-bottom: 5px;">{title}</h2>
          <div style="font-size: 0.55em; text-align: left; padding: 0 4%; color: #333; margin-bottom: 5px;">
            {explanation}
          </div>
          {html_div}
        </section>
        ''')

    template = f'''<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>Оптимізація виробництва - Презентація (All Products)</title>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/reveal.js/4.3.1/reset.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/reveal.js/4.3.1/reveal.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/reveal.js/4.3.1/theme/white.css">
  <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
  <style>
    .reveal .slides section {{
      padding: 0;
      width: 100vw !important;
      height: 100vh !important;
    }}
    .reveal h2 {{
      margin-top: 1vh !important;
      margin-bottom: 1vh !important;
    }}
    .reveal .plotly-graph-div {{
      width: 95vw !important;
      height: 75vh !important;
      margin: 0 auto;
    }}
  </style>
</head>
<body>
  <div class="reveal">
    <div class="slides">
      {''.join(slides_content)}
    </div>
  </div>

  <script src="https://cdnjs.cloudflare.com/ajax/libs/reveal.js/4.3.1/reveal.js"></script>
  <script>
    Reveal.initialize({{
      hash: true,
      width: "100%",
      height: "100%",
      margin: 0,
      minScale: 1,
      maxScale: 1,
      slideNumber: true
    }});

    Reveal.on('slidechanged', function(event) {{
      window.dispatchEvent(new Event('resize'));
    }});
  </script>
</body>
</html>'''

    out_file = Path(r"D:\PROJECTs\MY\OptimizationProject\презентації\optimization_presentation_all_products.html")
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(template, encoding='utf-8')
    print(f"Презентацію успішно згенеровано! Файл збережено в:\\n{{out_file}}")


if __name__ == "__main__":
    build_presentation_all_products()
