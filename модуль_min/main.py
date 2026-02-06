"""Точка входу для `модуль_min`.

Цикл:
- завантаження CSV з `data/`
- прогнозування попиту
- побудова та розв'язання MILP
- розрахунок KPI
- експорт результатів у `results/`
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple

from forecasting.demand_forecaster import generate_forecasts_for_products
from models import SolverConfig, SystemConstraints
from optimization.milp_model import ProductionInventoryOptimizer
from utils.data_loader import load_all_from_data_dir
from utils.kpi_calculator import calculate_kpis
from utils.result_exporter import export_results


def _print_iter_separator(iter_no: int, *, width: int = 93) -> None:
    n = int(iter_no)
    s = f"{n:04d}"
    w = int(width)
    if w < len(s) + 2:
        w = len(s) + 2
    left = (w - len(s)) // 2
    right = w - len(s) - left
    print("=" * left + s + "=" * right)


def _solve_with_storage_capacity(
    *,
    storage_capacity: float,
    planning_horizon: int,
    service_level_target: float,
    forecasts,
    loaded,
    solver_config: SolverConfig,
    iter_no: int,
    iter_tag: str,
):
    constraints = SystemConstraints(
        total_storage_capacity=float(storage_capacity),
        planning_horizon=int(planning_horizon),
        service_level_target=float(service_level_target),
    )

    optimizer = ProductionInventoryOptimizer(
        products=loaded.products,
        components=loaded.components,
        production_lines=loaded.lines,
        bom=loaded.bom,
        constraints=constraints,
        solver_config=solver_config,
    )

    optimizer.build_model(demand_forecasts=forecasts)
    _print_iter_separator(iter_no)
    print(
        f"[OPT-ITER {iter_no:04d}] {iter_tag}: "
        f"solve(capacity={storage_capacity:,.2f}) -> запуск solver"
    )
    return optimizer.solve()


def recommend_storage_capacity(
    *,
    initial_capacity: float,
    planning_horizon: int,
    service_level_target: float,
    forecasts,
    loaded,
    solver_config: SolverConfig,
    max_capacity: float = 1_000_000.0,
    bin_search_tol: float = 1.0,
    max_exp_iters: int = 20,
    max_bin_iters: int = 30,
) -> Optional[Tuple[float, str]]:
    cap0 = float(initial_capacity)
    if cap0 <= 0:
        cap0 = 1.0

    iter_no = 0

    r0 = _solve_with_storage_capacity(
        storage_capacity=cap0,
        planning_horizon=planning_horizon,
        service_level_target=service_level_target,
        forecasts=forecasts,
        loaded=loaded,
        solver_config=solver_config,
        iter_no=iter_no,
        iter_tag="[STORAGE-SEARCH][INITIAL]",
    )
    if str(r0.status).lower() == "optimal":
        print(f"[STORAGE-SEARCH] initial_capacity={cap0:,.2f}: вже optimal")
        return cap0, "optimal"

    print(f"[STORAGE-SEARCH] initial_capacity={cap0:,.2f}: статус={r0.status}")

    low = cap0
    high: Optional[float] = None

    cap = cap0
    for _ in range(int(max_exp_iters)):
        cap = min(float(max_capacity), cap * 2.0)
        iter_no += 1
        r = _solve_with_storage_capacity(
            storage_capacity=cap,
            planning_horizon=planning_horizon,
            service_level_target=service_level_target,
            forecasts=forecasts,
            loaded=loaded,
            solver_config=solver_config,
            iter_no=iter_no,
            iter_tag="[STORAGE-SEARCH][EXP]",
        )
        if str(r.status).lower() == "optimal":
            print(f"[STORAGE-SEARCH] exp: capacity={cap:,.2f}: optimal")
            high = cap
            break

        print(f"[STORAGE-SEARCH] exp: capacity={cap:,.2f}: статус={r.status}")
        low = cap
        if cap >= float(max_capacity):
            break

    if high is None:
        return None

    lo = float(low)
    hi = float(high)
    best = hi

    for _ in range(int(max_bin_iters)):
        if hi - lo <= float(bin_search_tol):
            break

        mid = (lo + hi) / 2.0
        iter_no += 1
        r = _solve_with_storage_capacity(
            storage_capacity=mid,
            planning_horizon=planning_horizon,
            service_level_target=service_level_target,
            forecasts=forecasts,
            loaded=loaded,
            solver_config=solver_config,
            iter_no=iter_no,
            iter_tag="[STORAGE-SEARCH][BIN]",
        )
        if str(r.status).lower() == "optimal":
            print(f"[STORAGE-SEARCH] bin: lo={lo:,.2f}, mid={mid:,.2f}, hi={hi:,.2f}: optimal")
            best = mid
            hi = mid
        else:
            print(f"[STORAGE-SEARCH] bin: lo={lo:,.2f}, mid={mid:,.2f}, hi={hi:,.2f}: статус={r.status}")
            lo = mid

    return float(best), "optimal"


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    data_dir = base_dir / "data"
    results_dir = base_dir / "results"

    print("=" * 60)
    print("[MAIN] Старт модуль_min")
    print(f"[MAIN] data_dir={data_dir}")
    print(f"[MAIN] results_dir={results_dir}")
    print("=" * 60)

    loaded = load_all_from_data_dir(data_dir)

    # Основні параметри (можна змінювати)
    planning_horizon = 8
    service_level_target = 0.95
    total_storage_capacity = 60000.0

    constraints = SystemConstraints(
        total_storage_capacity=total_storage_capacity,
        planning_horizon=planning_horizon,
        service_level_target=service_level_target,
    )

    solver_config = SolverConfig(
        solver_name="CBC",
        time_limit=600,
        mip_gap=0.05,
        threads=4,
        log_output=False,
    )

    print(
        "[MAIN] Параметри: "
        f"planning_horizon={planning_horizon}, service_level_target={service_level_target}, "
        f"total_storage_capacity={total_storage_capacity}"
    )

    forecasts = generate_forecasts_for_products(
        historical_sales=loaded.sales_history,
        horizon=constraints.planning_horizon,
        auto_select=True,
    )

    print("[MAIN] Побудова та розв'язання MILP")

    optimizer = ProductionInventoryOptimizer(
        products=loaded.products,
        components=loaded.components,
        production_lines=loaded.lines,
        bom=loaded.bom,
        constraints=constraints,
        solver_config=solver_config,
    )

    optimizer.build_model(demand_forecasts=forecasts)
    _print_iter_separator(0)
    print(
        f"[OPT-ITER {0:04d}] [MAIN][CURRENT]: "
        f"solve(capacity={constraints.total_storage_capacity:,.2f}) -> запуск solver"
    )
    result_current = optimizer.solve()
    constraints_current = constraints

    result_recommended = None
    recommended_capacity = None

    if str(result_current.status).lower() != "optimal":
        print(
            f"[MAIN] Статус={result_current.status} при поточній місткості складу "
            f"({constraints_current.total_storage_capacity:,.2f}) -> запускаю підбір рекомендованої місткості"
        )
        rec = recommend_storage_capacity(
            initial_capacity=constraints_current.total_storage_capacity,
            planning_horizon=constraints_current.planning_horizon,
            service_level_target=constraints_current.service_level_target,
            forecasts=forecasts,
            loaded=loaded,
            solver_config=solver_config,
        )
        if rec is None:
            print(
                "Рекомендація: не вдалося знайти місткість складу, яка дає optimal у межах пошуку. "
                "Спробуйте збільшити max_capacity або спростити дані."
            )
        else:
            recommended_capacity, _ = rec
            print(
                "Рекомендація: збільшіть total_storage_capacity мінімум до "
                f"{recommended_capacity:,.2f} (поточне: {constraints_current.total_storage_capacity:,.2f})."
            )
            print("[MAIN] Розрахунок альтернативного плану для рекомендованої місткості складу")
            result_recommended = _solve_with_storage_capacity(
                storage_capacity=float(recommended_capacity),
                planning_horizon=constraints_current.planning_horizon,
                service_level_target=constraints_current.service_level_target,
                forecasts=forecasts,
                loaded=loaded,
                solver_config=solver_config,
                iter_no=0,
                iter_tag="[MAIN][RECOMMENDED]",
            )
            print(f"[MAIN] Статус для рекомендованої місткості: {result_recommended.status}")

            total_expected_demand = float(sum(f.expected_demand for f in forecasts.values()))
            total_backorder = float(sum(b.quantity for b in result_recommended.backorders))
            if total_expected_demand > 0:
                fill_rate = max(0.0, 1.0 - total_backorder / total_expected_demand)
            else:
                fill_rate = 1.0
            print(
                "[MAIN][DIAG] Підсумок для рекомендованої місткості: "
                f"expected_demand={total_expected_demand:,.2f}, backorder={total_backorder:,.2f}, fill_rate≈{fill_rate:.4f}"
            )

            if str(result_recommended.status).lower() == "optimal" and total_backorder > 1e-6:
                print(
                    "[MAIN][DIAG] Увага: навіть при optimal є backorder. "
                    "Найчастіше причина: занадто малий stockout_penalty у products.csv (штраф за дефіцит)."
                )

    print("[MAIN] Розрахунок KPI")

    result_current.kpis = calculate_kpis(
        result=result_current,
        forecasts=forecasts,
        products=loaded.products,
        components=loaded.components,
        lines=loaded.lines,
        total_storage_capacity=constraints_current.total_storage_capacity,
    )

    if result_recommended is not None and recommended_capacity is not None:
        result_recommended.kpis = calculate_kpis(
            result=result_recommended,
            forecasts=forecasts,
            products=loaded.products,
            components=loaded.components,
            lines=loaded.lines,
            total_storage_capacity=float(recommended_capacity),
        )

    export_results(result_current, results_dir / "current_capacity")
    if result_recommended is not None:
        export_results(result_recommended, results_dir / "recommended_capacity")

    print("[MAIN] Експорт завершено")

    print("=" * 60)
    print(f"[SUMMARY] Поточна місткість складу: {constraints_current.total_storage_capacity:,.2f}")
    print(f"[SUMMARY] Статус: {result_current.status}")
    print(f"[SUMMARY] Service level: {result_current.kpis.get('service_level')}")
    if str(result_current.status).lower() != "optimal":
        print(
            "[SUMMARY] Увага: для поточної місткості складу немає optimal-розв'язку, тому KPI неінформативні. "
            "Рекомендована місткість (якщо знайдена) наведена нижче."
        )
    print(f"[SUMMARY] Результати (поточна місткість): {results_dir / 'current_capacity'}")

    if result_recommended is not None and recommended_capacity is not None:
        print("-" * 60)
        print(f"[SUMMARY] Рекомендована місткість складу: {float(recommended_capacity):,.2f}")
        print(
            "[SUMMARY] Примітка: показники нижче отримані при ЗМІНЕНІЙ місткості складу (рекомендованій), "
            "а не при поточній."
        )
        print(f"[SUMMARY] Статус: {result_recommended.status}")
        print(f"[SUMMARY] Service level: {result_recommended.kpis.get('service_level')}")
        print(f"[SUMMARY] Результати (рекомендована місткість): {results_dir / 'recommended_capacity'}")

    print("=" * 60)


if __name__ == "__main__":
    main()
