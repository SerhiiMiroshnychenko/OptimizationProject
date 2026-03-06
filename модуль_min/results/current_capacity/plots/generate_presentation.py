import os
from bs4 import BeautifulSoup
import re

html_path = r'visual_report.html'
out_path = r'optimization_presentation.html'

with open(html_path, 'r', encoding='utf-8') as f:
    soup = BeautifulSoup(f, 'html.parser')

tabs = soup.find_all('div', class_='tabcontent')

tab_titles = [
    'KPI (Ключові показники ефективності)',
    'Заборгованості (Backorders)',
    'Запаси (Inventory top-12)',
    'Теплова карта завантаження ліній (Capacity Heatmap)',
    'Закупівлі (Procurement)',
    'Початок та кінець періоду (Storage start/end)',
    'Запаси по періодах (Storage over time)',
    'Зміна структури складу по періодах (Storage by step)'
]

slides_content = []

slides_content.append('''
      <section>
        <h2>Система оптимізації виробництва та запасів</h2>
        <p>Презентація результатів моделювання базового сценарію <strong>Current Capacity</strong></p>
        <p style="font-size: 0.8em; color: #666;">Звіт з результатами роботи інтелектуальної системи підтримки рішень (DSS)</p>
      </section>

      <section>
        <h2>Опис проєкту</h2>
        <ul style="font-size: 0.7em; text-align: left;">
          <li><b>Цільова функція (MILP):</b> Мінімізація сукупних витрат на горизонті планування (зберігання готової продукції та компонентів, закупівлі, штрафи за дефіцит, перемикання ліній).</li>
          <li><b>Обмеження:</b> Баланси готової продукції та компонентів (MRP-логіка), виробничі потужності ліній, місткість складів, логіка перемикання, страхові запаси (SS).</li>
          <li><b>Рішення:</b> Прогнозування на базі сучасних алгоритмів (Forecasting Engine) та знаходження глобального оптимуму або близького до нього рішення (Optimization Engine).</li>
          <li><b>Базовий сценарій (Current Capacity):</b> Розрахунок з використанням поточних наявних та обмежених потужностей.</li>
        </ul>
      </section>
''')

for i, tab in enumerate(tabs):
    div = tab.find('div', class_=re.compile(r'plotly-graph-div'))
    script = tab.find('script')

    if div and script:
        # Змінюємо висоту графіків для кращого відображення на слайдах
        style = div.get('style', '')
        style = re.sub(r'height:\s*\d+px;?', 'height: 85vh;', style)
        style = re.sub(r'height:\s*100%;?', 'height: 85vh;', style)
        style = re.sub(r'width:\s*\d+px;?', 'width: 95vw;', style)
        if 'width' not in style:
            style += ' width: 95vw;'
        div['style'] = style

        div_html = str(div)
        script_html = str(script)

        slide_title = tab_titles[i] if i < len(tab_titles) else f'Графік {i + 1}'

        slide_html = f'''
        <section>
          <h2 style="font-size: 1.2em;">{slide_title}</h2>
          {div_html}
          {script_html}
        </section>
        '''
        slides_content.append(slide_html)

# Додаємо обгортку Reveal.js
template = f'''<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>Оптимізація виробництва - Презентація (Current Capacity)</title>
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
      margin-top: 2vh !important;
      margin-bottom: 2vh !important;
    }}
    .reveal .plotly-graph-div {{
      width: 95vw !important;
      height: 85vh !important;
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

    // Перемальовуємо графіки plotly при зміні слайду
    Reveal.on('slidechanged', function(event) {{
      window.dispatchEvent(new Event('resize'));
    }});
  </script>
</body>
</html>'''

with open(out_path, 'w', encoding='utf-8') as f:
    f.write(template)

print(f"Презентацію успішно згенеровано! Файл збережено в:\\n{{out_path}}")
