"""Модуль прогнозування попиту.

Підтримує кілька базових методів прогнозування та автоматичний вибір методу.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from models import DemandForecast, ForecastDict


class BaseForecaster(ABC):
    """Базовий інтерфейс прогнозувача."""

    def __init__(self, product_id: str):
        self.product_id = product_id
        self.is_fitted = False

    @abstractmethod
    def fit(self, historical_data: pd.Series) -> None:
        raise NotImplementedError

    @abstractmethod
    def predict(self, horizon: int) -> List[DemandForecast]:
        raise NotImplementedError

    def validate(self, test_data: pd.Series) -> Dict[str, float]:
        if not self.is_fitted:
            raise ValueError("Модель не натренована. Спочатку викличте fit().")

        preds = self.predict(len(test_data))
        y_hat = np.array([f.expected_demand for f in preds], dtype=float)
        y_true = test_data.values.astype(float)

        mae = float(np.mean(np.abs(y_true - y_hat)))
        mse = float(np.mean((y_true - y_hat) ** 2))
        rmse = float(np.sqrt(mse))

        non_zero_mask = y_true != 0
        if bool(np.any(non_zero_mask)):
            mape = float(np.mean(np.abs((y_true[non_zero_mask] - y_hat[non_zero_mask]) / y_true[non_zero_mask])) * 100)
        else:
            mape = float("inf")

        return {"MAE": mae, "MSE": mse, "RMSE": rmse, "MAPE": mape}


class MovingAverageForecaster(BaseForecaster):
    """Ковзне середнє."""

    def __init__(self, product_id: str, window: int = 4):
        super().__init__(product_id)
        self.window = int(window)
        self.mean: float = 0.0
        self.std: float = 0.0

    def fit(self, historical_data: pd.Series) -> None:
        if len(historical_data) == 0:
            self.mean = 0.0
            self.std = 0.0
            self.is_fitted = True
            return

        rolling = historical_data.rolling(window=self.window, min_periods=1)
        self.mean = float(rolling.mean().iloc[-1])
        self.std = float(rolling.std(ddof=1).fillna(0.0).iloc[-1])
        self.is_fitted = True

    def predict(self, horizon: int) -> List[DemandForecast]:
        if not self.is_fitted:
            raise ValueError("Модель не натренована")

        horizon = int(horizon)
        return [
            DemandForecast(
                product_id=self.product_id,
                period=period,
                expected_demand=max(0.0, self.mean),
                std_deviation=max(0.0, self.std),
                forecast_method="moving_average",
            )
            for period in range(1, horizon + 1)
        ]


class ExponentialSmoothingForecaster(BaseForecaster):
    """Просте експоненційне згладжування (SES)."""

    def __init__(self, product_id: str, alpha: float = 0.3):
        super().__init__(product_id)
        self.alpha = float(alpha)
        self.level: float = 0.0
        self.residual_std: float = 0.0

    def fit(self, historical_data: pd.Series) -> None:
        if len(historical_data) == 0:
            self.level = 0.0
            self.residual_std = 0.0
            self.is_fitted = True
            return

        level = float(historical_data.iloc[0])
        residuals: List[float] = []

        for value in historical_data.iloc[1:]:
            value_f = float(value)
            forecast = level
            residuals.append(value_f - forecast)
            level = self.alpha * value_f + (1.0 - self.alpha) * level

        self.level = float(level)
        self.residual_std = float(np.std(np.array(residuals), ddof=1)) if len(residuals) > 1 else 0.0
        self.is_fitted = True

    def predict(self, horizon: int) -> List[DemandForecast]:
        if not self.is_fitted:
            raise ValueError("Модель не натренована")

        horizon = int(horizon)
        forecasts: List[DemandForecast] = []
        for period in range(1, horizon + 1):
            forecasts.append(
                DemandForecast(
                    product_id=self.product_id,
                    period=period,
                    expected_demand=max(0.0, self.level),
                    std_deviation=max(0.0, self.residual_std) * float(np.sqrt(period)),
                    forecast_method="exponential_smoothing",
                )
            )
        return forecasts


class CrostonForecaster(BaseForecaster):
    """Метод Кростона для переривчастого попиту."""

    def __init__(self, product_id: str, alpha: float = 0.1):
        super().__init__(product_id)
        self.alpha = float(alpha)
        self.demand_size: float = 0.0
        self.interval: float = 1.0

    def fit(self, historical_data: pd.Series) -> None:
        if len(historical_data) == 0:
            self.demand_size = 0.0
            self.interval = float(len(historical_data))
            self.is_fitted = True
            return

        non_zero = historical_data[historical_data > 0]
        if len(non_zero) == 0:
            self.demand_size = 0.0
            self.interval = float(len(historical_data))
            self.is_fitted = True
            return

        values = non_zero.values.astype(float)

        self.demand_size = float(values[0])

        if len(values) == 1:
            self.interval = float(len(historical_data))
            self.is_fitted = True
            return

        non_zero_positions = np.flatnonzero(historical_data.values > 0)
        intervals = np.diff(non_zero_positions)
        if len(intervals) == 0:
            self.interval = float(len(historical_data))
            self.is_fitted = True
            return

        self.interval = float(intervals[0])
        for i in range(1, len(values)):
            self.demand_size = self.alpha * float(values[i]) + (1.0 - self.alpha) * self.demand_size
            if i - 1 < len(intervals):
                self.interval = self.alpha * float(intervals[i - 1]) + (1.0 - self.alpha) * self.interval

        self.is_fitted = True

    def predict(self, horizon: int) -> List[DemandForecast]:
        if not self.is_fitted:
            raise ValueError("Модель не натренована")

        horizon = int(horizon)
        avg_demand = float(self.demand_size / self.interval) if self.interval > 0 else 0.0
        std = max(0.0, avg_demand * 0.5)

        return [
            DemandForecast(
                product_id=self.product_id,
                period=period,
                expected_demand=max(0.0, avg_demand),
                std_deviation=std,
                forecast_method="croston",
            )
            for period in range(1, horizon + 1)
        ]


class NaiveForecaster(BaseForecaster):
    """Наївний прогноз: останнє значення."""

    def __init__(self, product_id: str):
        super().__init__(product_id)
        self.last_value: float = 0.0
        self.std: float = 0.0

    def fit(self, historical_data: pd.Series) -> None:
        if len(historical_data) == 0:
            self.last_value = 0.0
            self.std = 0.0
        else:
            self.last_value = float(historical_data.iloc[-1])
            self.std = float(historical_data.std(ddof=1)) if len(historical_data) > 1 else 0.0
        self.is_fitted = True

    def predict(self, horizon: int) -> List[DemandForecast]:
        if not self.is_fitted:
            raise ValueError("Модель не натренована")

        horizon = int(horizon)
        return [
            DemandForecast(
                product_id=self.product_id,
                period=period,
                expected_demand=max(0.0, self.last_value),
                std_deviation=max(0.0, self.std),
                forecast_method="naive",
            )
            for period in range(1, horizon + 1)
        ]


class EnsembleForecaster(BaseForecaster):
    """Ансамбль прогнозів: усереднення декількох методів."""

    def __init__(self, product_id: str, methods: Optional[List[str]] = None):
        super().__init__(product_id)

        if methods is None:
            methods = ["moving_average", "exponential_smoothing", "naive"]

        self.forecasters: List[BaseForecaster] = []
        for method in methods:
            if method == "moving_average":
                self.forecasters.append(MovingAverageForecaster(product_id))
            elif method == "exponential_smoothing":
                self.forecasters.append(ExponentialSmoothingForecaster(product_id))
            elif method == "croston":
                self.forecasters.append(CrostonForecaster(product_id))
            elif method == "naive":
                self.forecasters.append(NaiveForecaster(product_id))

    def fit(self, historical_data: pd.Series) -> None:
        for forecaster in self.forecasters:
            forecaster.fit(historical_data)
        self.is_fitted = True

    def predict(self, horizon: int) -> List[DemandForecast]:
        if not self.is_fitted:
            raise ValueError("Моделі не натреновані")

        horizon = int(horizon)
        all_forecasts = [f.predict(horizon) for f in self.forecasters]

        ensemble: List[DemandForecast] = []
        for period_index in range(horizon):
            period_forecasts = [f[period_index] for f in all_forecasts]
            avg_demand = float(np.mean([f.expected_demand for f in period_forecasts]))
            avg_std = float(np.mean([f.std_deviation for f in period_forecasts]))

            ensemble.append(
                DemandForecast(
                    product_id=self.product_id,
                    period=period_index + 1,
                    expected_demand=max(0.0, avg_demand),
                    std_deviation=max(0.0, avg_std),
                    forecast_method="ensemble",
                )
            )

        return ensemble


def select_best_forecaster(
    product_id: str,
    historical_data: pd.Series,
    test_periods: int = 4,
) -> BaseForecaster:
    if len(historical_data) < test_periods + 4:
        forecaster = NaiveForecaster(product_id)
        forecaster.fit(historical_data)
        return forecaster

    train_data = historical_data.iloc[:-test_periods]
    test_data = historical_data.iloc[-test_periods:]

    zero_ratio = float((historical_data == 0).sum() / len(historical_data))
    is_intermittent = zero_ratio > 0.5

    if is_intermittent:
        candidates: List[BaseForecaster] = [
            CrostonForecaster(product_id),
            MovingAverageForecaster(product_id),
            NaiveForecaster(product_id),
        ]
    else:
        candidates = [
            MovingAverageForecaster(product_id),
            ExponentialSmoothingForecaster(product_id),
            EnsembleForecaster(product_id),
        ]

    best: Optional[BaseForecaster] = None
    best_rmse = float("inf")

    for forecaster in candidates:
        try:
            forecaster.fit(train_data)
            metrics = forecaster.validate(test_data)
            if float(metrics["RMSE"]) < best_rmse:
                best_rmse = float(metrics["RMSE"])
                best = forecaster
        except Exception:
            continue

    if best is None:
        best = NaiveForecaster(product_id)

    best.fit(historical_data)
    return best


def generate_forecasts_for_products(
    historical_sales: pd.DataFrame,
    horizon: int,
    auto_select: bool = True,
) -> ForecastDict:
    required = {"date", "product_id", "quantity"}
    missing = required - set(historical_sales.columns)
    if missing:
        raise ValueError(f"sales_history.csv: відсутні колонки: {sorted(missing)}")

    horizon = int(horizon)
    all_forecasts: ForecastDict = {}

    product_ids = list(historical_sales["product_id"].unique())
    print(
        "[FORECAST] Старт прогнозування: "
        f"products={len(product_ids)}, horizon={horizon}, auto_select={auto_select}"
    )

    progress_step = max(1, len(product_ids) // 10)

    for idx, product_id in enumerate(product_ids, start=1):
        if idx == 1 or idx % progress_step == 0 or idx == len(product_ids):
            print(f"[FORECAST] Прогрес: {idx}/{len(product_ids)} (product_id={product_id})")

        product_data = historical_sales[historical_sales["product_id"] == product_id].copy()
        product_data["date"] = pd.to_datetime(product_data["date"], errors="coerce")
        product_data = product_data.dropna(subset=["date"])
        ts = product_data.set_index("date")["quantity"].sort_index()

        forecaster: BaseForecaster
        if auto_select:
            forecaster = select_best_forecaster(product_id, ts)
        else:
            forecaster = EnsembleForecaster(product_id)
            forecaster.fit(ts)

        forecasts = forecaster.predict(horizon)
        for f in forecasts:
            all_forecasts[(product_id, f.period)] = f

    print(f"[FORECAST] Готово: forecasts={len(all_forecasts)}")
    return all_forecasts
