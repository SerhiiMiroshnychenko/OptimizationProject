# АРХІТЕКТУРА СИСТЕМИ ОПТИМІЗАЦІЇ

## 1. ЗАГАЛЬНА СТРУКТУРА

```
┌─────────────────────────────────────────────────────────────┐
│                    СИСТЕМА ОПТИМІЗАЦІЇ                       │
│                ВИРОБНИЦТВА ТА ЗАПАСІВ                        │
└─────────────────────────────────────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
        ▼                   ▼                   ▼
┌──────────────┐   ┌──────────────┐   ┌──────────────┐
│   DATA       │   │ FORECASTING  │   │ OPTIMIZATION │
│   LAYER      │──▶│   ENGINE     │──▶│   ENGINE     │
└──────────────┘   └──────────────┘   └──────────────┘
        │                   │                   │
        │                   │                   │
        ▼                   ▼                   ▼
┌──────────────────────────────────────────────────────┐
│            DECISION SUPPORT SYSTEM                    │
│  (Візуалізація, звіти, моніторинг KPI)               │
└──────────────────────────────────────────────────────┘
```

## 2. КОМПОНЕНТИ СИСТЕМИ

### 2.1. DATA LAYER (Рівень даних)

**Модулі:**
- `data_loader.py` - завантаження історичних даних
- `data_validator.py` - валідація та очистка даних
- `data_preprocessor.py` - підготовка даних для моделей

**Вхідні дані:**
```python
├── sales_history.csv          # Історія продажів
├── bom.csv                    # Специфікації продуктів (Bill of Materials)
├── production_lines.csv       # Характеристики виробничих ліній
├── inventory_levels.csv       # Поточні рівні запасів
├── components_catalog.csv     # Каталог компонентів
├── cost_parameters.csv        # Вартісні параметри
└── capacity_constraints.csv   # Обмеження потужностей
```

**Функціональність:**
- Автоматична валідація цілісності даних
- Виявлення аномалій та викидів
- Обробка пропущених значень
- Агрегація даних за потрібними періодами

### 2.2. FORECASTING ENGINE (Прогностичний модуль)

**Модулі:**
- `demand_forecaster.py` - прогнозування попиту
- `uncertainty_estimator.py` - оцінка невизначеності
- `intermittent_demand_handler.py` - обробка переривчастого попиту

**Методи прогнозування:**
1. **Часові ряди:**
   - ARIMA/SARIMA для стаціонарних рядів
   - Exponential Smoothing (Holt-Winters) для сезонності
   - Prophet (Facebook) для складних патернів

2. **Machine Learning:**
   - XGBoost/LightGBM для нелінійних залежностей
   - LSTM/GRU для довгострокових залежностей
   - Ensemble методи для підвищення точності

3. **Спеціалізовані методи:**
   - Croston's method для переривчастого попиту
   - Theta method для швидких прогнозів
   - Байєсівські методи для квантифікації невизначеності

**Вихідні дані:**
```python
forecast_output = {
    'expected_demand': np.array,      # E[D_it]
    'std_deviation': np.array,        # σ_it
    'confidence_intervals': dict,     # Довірчі інтервали
    'prediction_quality': dict        # Метрики якості (MAPE, RMSE)
}
```

### 2.3. OPTIMIZATION ENGINE (Оптимізаційний модуль)

**Модулі:**
- `milp_formulation.py` - формулювання MILP задачі
- `solver_interface.py` - інтерфейс до solver-ів
- `heuristics.py` - евристичні алгоритми
- `decomposition.py` - методи декомпозиції

**Підмодулі:**

#### A. MILP Formulation
```python
class ProductionOptimizer:
    def __init__(self, config):
        self.solver = config.solver  # 'gurobi', 'cplex', 'cbc'
        self.decomposition_method = config.decomposition
        
    def build_model(self, data, forecast):
        """Побудова оптимізаційної моделі"""
        
    def solve(self, time_limit=3600):
        """Розв'язання задачі"""
        
    def get_solution(self):
        """Отримання оптимального рішення"""
```

#### B. Solver Interface
Підтримка multiple solver-ів:
- **Комерційні:** Gurobi, CPLEX
- **Open-source:** CBC, SCIP, GLPK
- **Метаевристики:** Genetic Algorithm, Simulated Annealing

#### C. Декомпозиція
```python
class RollingHorizonOptimizer:
    """Rolling horizon approach для великих систем"""
    
    def __init__(self, horizon=12, execution_window=2):
        self.total_horizon = horizon
        self.execution_window = execution_window
        self.planning_window = horizon // 2
        
    def optimize_iteratively(self, data):
        """Ітеративна оптимізація з ковзним вікном"""
```

### 2.4. DECISION SUPPORT SYSTEM (Система підтримки рішень)

**Модулі:**
- `kpi_calculator.py` - розрахунок ключових показників
- `sensitivity_analyzer.py` - аналіз чутливості
- `scenario_manager.py` - управління сценаріями
- `report_generator.py` - генерація звітів

**Візуалізація:**
- Дашборд реального часу (Plotly Dash / Streamlit)
- Інтерактивні графіки результатів
- Порівняння сценаріїв
- Аналіз "що-якщо" (What-if analysis)

## 3. ІНТЕГРАЦІЙНІ ІНТЕРФЕЙСИ

### 3.1. Вхідні інтерфейси
```python
# REST API для інтеграції з ERP
POST /api/v1/optimize
GET  /api/v1/forecast
GET  /api/v1/inventory/status

# Файлові інтерфейси
- CSV/Excel import/export
- JSON для конфігурацій
- Pickle для збереження моделей
```

### 3.2. Вихідні інтерфейси
```python
# Формати вихідних даних
production_plan = {
    'products': [
        {
            'product_id': 'P001',
            'line_id': 'L1',
            'period': 1,
            'quantity': 150,
            'start_time': '2024-01-15 08:00',
            'end_time': '2024-01-15 16:00'
        },
        ...
    ],
    'procurement': [
        {
            'component_id': 'C001',
            'quantity': 5000,
            'order_date': '2024-01-10',
            'expected_delivery': '2024-01-14'
        },
        ...
    ],
    'kpi': {
        'total_cost': 125000.50,
        'service_level': 0.97,
        'capacity_utilization': 0.85,
        'stockout_rate': 0.03
    }
}
```

## 4. ПОТІК ДАНИХ

```
1. ЗБІР ДАНИХ
   ├── Історичні продажі → Database
   ├── Поточні запаси → Database
   ├── BOM & параметри → Database
   └── Обмеження системи → Config files

2. ПІДГОТОВКА ДАНИХ
   ├── Валідація → Cleaned data
   ├── Агрегація → Time series
   └── Feature engineering → ML features

3. ПРОГНОЗУВАННЯ
   ├── Тренування моделей → Trained models
   ├── Генерація прогнозів → Forecasts
   └── Оцінка невизначеності → Uncertainty bounds

4. ОПТИМІЗАЦІЯ
   ├── Формулювання задачі → MILP model
   ├── Розв'язання → Optimal solution
   └── Постобробка → Production plan

5. ВИКОНАННЯ ТА МОНІТОРИНГ
   ├── Експорт планів → ERP/MES systems
   ├── Моніторинг виконання → Real-time tracking
   └── Оновлення моделей → Feedback loop
```

## 5. МОДУЛЬНА СТРУКТУРА ПРОЄКТУ

```
production_optimization/
│
├── config/                      # Конфігурації
│   ├── default_config.yaml
│   ├── solver_params.yaml
│   └── forecast_params.yaml
│
├── data/                        # Дані
│   ├── raw/                     # Сирі дані
│   ├── processed/               # Оброблені дані
│   └── results/                 # Результати
│
├── models/                      # Моделі даних
│   ├── __init__.py
│   ├── product.py
│   ├── component.py
│   ├── production_line.py
│   └── inventory.py
│
├── forecasting/                 # Прогнозування
│   ├── __init__.py
│   ├── base_forecaster.py
│   ├── arima_forecaster.py
│   ├── ml_forecaster.py
│   └── ensemble_forecaster.py
│
├── optimization/                # Оптимізація
│   ├── __init__.py
│   ├── milp_model.py
│   ├── solver.py
│   ├── heuristics.py
│   └── decomposition.py
│
├── utils/                       # Допоміжні функції
│   ├── __init__.py
│   ├── data_loader.py
│   ├── validators.py
│   ├── kpi_calculator.py
│   └── visualization.py
│
├── api/                         # REST API
│   ├── __init__.py
│   ├── routes.py
│   └── schemas.py
│
├── tests/                       # Тести
│   ├── test_models.py
│   ├── test_forecasting.py
│   ├── test_optimization.py
│   └── test_integration.py
│
├── docs/                        # Документація
│   ├── mathematical_model.md
│   ├── architecture.md
│   └── api_documentation.md
│
├── examples/                    # Приклади використання
│   ├── simple_example.py
│   └── advanced_example.py
│
├── main.py                      # Головний файл
├── requirements.txt             # Залежності
└── README.md                    # Опис проєкту
```

## 6. ТЕХНОЛОГІЧНИЙ СТЕК

### Backend
- **Python 3.9+**
- **Оптимізація:** PuLP, Pyomo, OR-Tools, Gurobi/CPLEX
- **Прогнозування:** statsmodels, prophet, scikit-learn, XGBoost
- **Дані:** pandas, numpy, scipy
- **API:** FastAPI, Flask

### Database
- **PostgreSQL** - реляційні дані
- **TimescaleDB** - часові ряди
- **Redis** - кешування

### Візуалізація
- **Plotly/Dash** - інтерактивні дашборди
- **Streamlit** - швидке прототипування
- **Matplotlib/Seaborn** - статичні графіки

### DevOps
- **Docker** - контейнеризація
- **Kubernetes** - оркестрація (для великих систем)
- **GitHub Actions / GitLab CI** - CI/CD

## 7. СТРАТЕГІЯ РОЗГОРТАННЯ

### 7.1. Локальне розгортання
```bash
# Встановлення залежностей
pip install -r requirements.txt

# Запуск оптимізації
python main.py --config config/default_config.yaml
```

### 7.2. Docker
```dockerfile
FROM python:3.9-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["python", "main.py"]
```

### 7.3. Cloud (AWS/Azure/GCP)
- Lambda/Cloud Functions для періодичних запусків
- EC2/VM для постійних сервісів
- S3/Blob Storage для даних
- RDS для баз даних

## 8. БЕЗПЕКА ТА МАСШТАБОВАНІСТЬ

### Безпека:
- Шифрування даних (at rest & in transit)
- Автентифікація API (JWT tokens)
- Role-based access control (RBAC)
- Аудит логів

### Масштабованість:
- Горизонтальне масштабування через queue (Celery + Redis)
- Розподілена оптимізація для надвеликих систем
- Кешування проміжних результатів
- Паралелізація прогнозування по продуктах

## 9. МОНІТОРИНГ ТА ОБСЛУГОВУВАННЯ

### Метрики системи:
- Час розв'язання оптимізаційних задач
- Точність прогнозів (MAPE, RMSE)
- Service Level досягнутий vs цільовий
- Використання ресурсів (CPU, RAM)

### Alerting:
- Падіння точності прогнозів нижче порогу
- Неможливість знайти допустиме рішення
- Критичні відхилення від плану

### Logging:
- Структуровані логи (JSON)
- Централізований збір (ELK stack)
- Ретенція логів 90 днів
