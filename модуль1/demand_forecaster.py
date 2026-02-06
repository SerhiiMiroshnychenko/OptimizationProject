"""
Модуль прогнозування попиту
Підтримує різні методи для стохастичного та переривчастого попиту
"""
import numpy as np
import pandas as pd
from typing import List, Dict, Tuple, Optional
from abc import ABC, abstractmethod
from dataclasses import dataclass
from scipy import stats

from models import DemandForecast


class BaseForecast(ABC):
    """Базовий клас для всіх методів прогнозування"""
    
    def __init__(self, product_id: str):
        self.product_id = product_id
        self.is_fitted = False
    
    @abstractmethod
    def fit(self, historical_data: pd.Series):
        """Тренування моделі на історичних даних"""
        pass
    
    @abstractmethod
    def predict(self, horizon: int) -> List[DemandForecast]:
        """Генерація прогнозів на задану кількість періодів"""
        pass
    
    def validate(self, test_data: pd.Series) -> Dict[str, float]:
        """Валідація моделі на тестових даних"""
        if not self.is_fitted:
            raise ValueError("Модель не натренована. Спочатку викличте fit()")
        
        predictions = self.predict(len(test_data))
        forecasted_values = np.array([f.expected_demand for f in predictions])
        
        # Метрики якості
        mae = np.mean(np.abs(test_data.values - forecasted_values))
        mse = np.mean((test_data.values - forecasted_values) ** 2)
        rmse = np.sqrt(mse)
        
        # MAPE (Mean Absolute Percentage Error)
        non_zero_mask = test_data.values != 0
        if non_zero_mask.any():
            mape = np.mean(np.abs((test_data.values[non_zero_mask] - 
                                   forecasted_values[non_zero_mask]) / 
                                  test_data.values[non_zero_mask])) * 100
        else:
            mape = np.inf
        
        return {
            'MAE': mae,
            'MSE': mse,
            'RMSE': rmse,
            'MAPE': mape
        }


class MovingAverageForecaster(BaseForecaster):
    """Прогнозування ковзним середнім (Simple Moving Average)"""
    
    def __init__(self, product_id: str, window: int = 4):
        super().__init__(product_id)
        self.window = window
        self.historical_data = None
        self.mean = None
        self.std = None
    
    def fit(self, historical_data: pd.Series):
        """Тренування на історичних даних"""
        self.historical_data = historical_data
        self.mean = historical_data.rolling(window=self.window).mean().iloc[-1]
        self.std = historical_data.rolling(window=self.window).std().iloc[-1]
        self.is_fitted = True
    
    def predict(self, horizon: int) -> List[DemandForecast]:
        """Прогноз константним середнім значенням"""
        if not self.is_fitted:
            raise ValueError("Модель не натренована")
        
        forecasts = []
        for period in range(1, horizon + 1):
            forecast = DemandForecast(
                product_id=self.product_id,
                period=period,
                expected_demand=self.mean if not np.isnan(self.mean) else 0,
                std_deviation=self.std if not np.isnan(self.std) else 0,
                forecast_method='moving_average'
            )
            forecasts.append(forecast)
        
        return forecasts


class ExponentialSmoothingForecaster(BaseForecaster):
    """Експоненційне згладжування (Simple Exponential Smoothing)"""
    
    def __init__(self, product_id: str, alpha: float = 0.3):
        super().__init__(product_id)
        self.alpha = alpha  # параметр згладжування
        self.level = None
        self.residuals = None
    
    def fit(self, historical_data: pd.Series):
        """Тренування моделі"""
        # Ініціалізація рівня
        self.level = historical_data.iloc[0]
        
        levels = [self.level]
        residuals = []
        
        # Оновлення рівня по кожному спостереженню
        for value in historical_data.iloc[1:]:
            forecast = self.level
            residual = value - forecast
            residuals.append(residual)
            
            # Оновлення рівня: L(t) = α * Y(t) + (1-α) * L(t-1)
            self.level = self.alpha * value + (1 - self.alpha) * self.level
            levels.append(self.level)
        
        self.residuals = np.array(residuals)
        self.is_fitted = True
    
    def predict(self, horizon: int) -> List[DemandForecast]:
        """Прогноз (константа для SES)"""
        if not self.is_fitted:
            raise ValueError("Модель не натренована")
        
        # Оцінка стандартного відхилення з резидуалів
        std = np.std(self.residuals) if len(self.residuals) > 0 else 0
        
        forecasts = []
        for period in range(1, horizon + 1):
            forecast = DemandForecast(
                product_id=self.product_id,
                period=period,
                expected_demand=max(0, self.level),
                std_deviation=std * np.sqrt(period),  # збільшується з горизонтом
                forecast_method='exponential_smoothing'
            )
            forecasts.append(forecast)
        
        return forecasts


class CrostonForecaster(BaseForecaster):
    """
    Метод Кростона для переривчастого попиту (Intermittent Demand)
    Окремо прогнозує інтервали між попитом та розмір попиту
    """
    
    def __init__(self, product_id: str, alpha: float = 0.1):
        super().__init__(product_id)
        self.alpha = alpha
        self.demand_size = None  # середній розмір попиту (коли він є)
        self.interval = None  # середній інтервал між попитом
    
    def fit(self, historical_data: pd.Series):
        """Тренування моделі Кростона"""
        # Знайти ненульові попити та інтервали між ними
        non_zero_demands = historical_data[historical_data > 0]
        
        if len(non_zero_demands) == 0:
            # Якщо немає жодного попиту
            self.demand_size = 0
            self.interval = len(historical_data)
            self.is_fitted = True
            return
        
        # Ініціалізація
        self.demand_size = non_zero_demands.iloc[0]
        
        # Знаходимо індекси ненульових попитів
        non_zero_indices = historical_data[historical_data > 0].index.tolist()
        
        if len(non_zero_indices) > 1:
            # Інтервали між попитами
            intervals = np.diff(non_zero_indices)
            self.interval = intervals[0]
            
            # Оновлення оцінок з експоненційним згладжуванням
            for i in range(1, len(non_zero_demands)):
                # Оновлення розміру попиту
                self.demand_size = (self.alpha * non_zero_demands.iloc[i] + 
                                   (1 - self.alpha) * self.demand_size)
                
                # Оновлення інтервалу
                if i < len(intervals):
                    self.interval = (self.alpha * intervals[i] + 
                                    (1 - self.alpha) * self.interval)
        else:
            self.interval = len(historical_data)
        
        self.is_fitted = True
    
    def predict(self, horizon: int) -> List[DemandForecast]:
        """Прогноз за методом Кростона"""
        if not self.is_fitted:
            raise ValueError("Модель не натренована")
        
        # Середній попит = (розмір попиту) / (інтервал)
        if self.interval > 0:
            avg_demand = self.demand_size / self.interval
        else:
            avg_demand = 0
        
        # Стандартне відхилення (спрощена оцінка)
        std = avg_demand * 0.5  # евристична оцінка
        
        forecasts = []
        for period in range(1, horizon + 1):
            forecast = DemandForecast(
                product_id=self.product_id,
                period=period,
                expected_demand=max(0, avg_demand),
                std_deviation=std,
                forecast_method='croston'
            )
            forecasts.append(forecast)
        
        return forecasts


class NaiveForecastr(BaseForecaster):
    """Наївний прогноз (останнє значення + шум)"""
    
    def __init__(self, product_id: str):
        super().__init__(product_id)
        self.last_value = None
        self.std = None
    
    def fit(self, historical_data: pd.Series):
        """Тренування"""
        self.last_value = historical_data.iloc[-1]
        self.std = historical_data.std()
        self.is_fitted = True
    
    def predict(self, horizon: int) -> List[DemandForecast]:
        """Прогноз останнім значенням"""
        if not self.is_fitted:
            raise ValueError("Модель не натренована")
        
        forecasts = []
        for period in range(1, horizon + 1):
            forecast = DemandForecast(
                product_id=self.product_id,
                period=period,
                expected_demand=max(0, self.last_value),
                std_deviation=self.std,
                forecast_method='naive'
            )
            forecasts.append(forecast)
        
        return forecasts


class EnsembleForecaster(BaseForecaster):
    """
    Ансамбль прогнозів
    Комбінує різні методи для підвищення точності
    """
    
    def __init__(self, product_id: str, methods: Optional[List[str]] = None):
        super().__init__(product_id)
        
        if methods is None:
            methods = ['moving_average', 'exponential_smoothing', 'naive']
        
        self.forecasters = []
        
        # Створення індивідуальних прогнозувачів
        for method in methods:
            if method == 'moving_average':
                self.forecasters.append(MovingAverageForecaster(product_id))
            elif method == 'exponential_smoothing':
                self.forecasters.append(ExponentialSmoothingForecaster(product_id))
            elif method == 'croston':
                self.forecasters.append(CrostonForecaster(product_id))
            elif method == 'naive':
                self.forecasters.append(NaiveForecaster(product_id))
    
    def fit(self, historical_data: pd.Series):
        """Тренування всіх моделей"""
        for forecaster in self.forecasters:
            forecaster.fit(historical_data)
        self.is_fitted = True
    
    def predict(self, horizon: int) -> List[DemandForecast]:
        """Прогноз усередненням результатів"""
        if not self.is_fitted:
            raise ValueError("Моделі не натреновані")
        
        # Отримати прогнози від кожного методу
        all_forecasts = [f.predict(horizon) for f in self.forecasters]
        
        # Усереднити результати
        ensemble_forecasts = []
        for period in range(horizon):
            period_forecasts = [f[period] for f in all_forecasts]
            
            avg_demand = np.mean([f.expected_demand for f in period_forecasts])
            avg_std = np.mean([f.std_deviation for f in period_forecasts])
            
            forecast = DemandForecast(
                product_id=self.product_id,
                period=period + 1,
                expected_demand=avg_demand,
                std_deviation=avg_std,
                forecast_method='ensemble'
            )
            ensemble_forecasts.append(forecast)
        
        return ensemble_forecasts


def select_best_forecaster(product_id: str, 
                           historical_data: pd.Series,
                           test_periods: int = 4) -> BaseForecaster:
    """
    Автоматичний вибір найкращого методу прогнозування
    на основі cross-validation
    
    Args:
        product_id: ідентифікатор продукту
        historical_data: історичні дані
        test_periods: кількість періодів для тестування
        
    Returns:
        Найкращий forecaster
    """
    if len(historical_data) < test_periods + 4:
        print(f"Недостатньо даних для {product_id}, використовується Naive прогноз")
        forecaster = NaiveForecaster(product_id)
        forecaster.fit(historical_data)
        return forecaster
    
    # Розділення на train/test
    train_data = historical_data[:-test_periods]
    test_data = historical_data[-test_periods:]
    
    # Перевірка на переривчастий попит
    zero_ratio = (historical_data == 0).sum() / len(historical_data)
    is_intermittent = zero_ratio > 0.5
    
    # Вибір методів для тестування
    if is_intermittent:
        candidates = [
            CrostonForecaster(product_id),
            MovingAverageForecaster(product_id),
            NaiveForecaster(product_id)
        ]
    else:
        candidates = [
            MovingAverageForecaster(product_id),
            ExponentialSmoothingForecaster(product_id),
            EnsembleForecaster(product_id)
        ]
    
    # Оцінка кожного методу
    best_forecaster = None
    best_rmse = float('inf')
    
    for forecaster in candidates:
        try:
            forecaster.fit(train_data)
            metrics = forecaster.validate(test_data)
            
            if metrics['RMSE'] < best_rmse:
                best_rmse = metrics['RMSE']
                best_forecaster = forecaster
        except Exception as e:
            print(f"Помилка при тестуванні {forecaster.__class__.__name__}: {e}")
            continue
    
    if best_forecaster is None:
        # Якщо всі методи зазнали невдачі, використовуємо Naive
        best_forecaster = NaiveForecaster(product_id)
    
    # Перетренування на всіх даних
    best_forecaster.fit(historical_data)
    
    print(f"Обрано {best_forecaster.__class__.__name__} для {product_id} (RMSE: {best_rmse:.2f})")
    
    return best_forecaster


def generate_forecasts_for_products(historical_sales: pd.DataFrame,
                                    horizon: int = 8,
                                    auto_select: bool = True) -> Dict[Tuple[str, int], DemandForecast]:
    """
    Генерація прогнозів для всіх продуктів
    
    Args:
        historical_sales: DataFrame з колонками [date, product_id, quantity]
        horizon: горизонт прогнозування
        auto_select: автоматичний вибір найкращого методу
        
    Returns:
        Словник прогнозів {(product_id, period): DemandForecast}
    """
    all_forecasts = {}
    
    # Групування по продуктах
    for product_id in historical_sales['product_id'].unique():
        product_data = historical_sales[historical_sales['product_id'] == product_id]
        
        # Створення часового ряду
        ts = product_data.set_index('date')['quantity']
        ts = ts.sort_index()
        
        # Вибір forecaster-а
        if auto_select:
            forecaster = select_best_forecaster(product_id, ts)
        else:
            # За замовчуванням використовуємо ансамбль
            forecaster = EnsembleForecaster(product_id)
            forecaster.fit(ts)
        
        # Генерація прогнозів
        forecasts = forecaster.predict(horizon)
        
        # Додавання до результату
        for forecast in forecasts:
            all_forecasts[(product_id, forecast.period)] = forecast
    
    return all_forecasts
