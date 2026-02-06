r"""Генератор синтетичних даних для тестування `модуль_min`.

Скрипт створює узгоджені CSV файли у `..\модуль_min\data\`.

Формати CSV узгоджені з `модуль_min/utils/data_loader.py`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class GeneratorConfig:
    # Відтворюваність
    random_seed: int = 42

    # Масштаб системи
    n_products: int = 100
    n_components: int = 300
    n_lines: int = 15

    # BOM та сумісність
    components_per_product_min: int = 3
    components_per_product_max: int = 6
    products_per_line_min: int = 6
    products_per_line_max: int = 10

    # Схема сумісностей ліній/продуктів
    dedicated_product_share: float = 0.50
    dedicated_lines_per_product: int = 2
    shared_min_lines_per_product_min: int = 2
    shared_min_lines_per_product_max: int = 3

    # Часові параметри
    history_periods: int = 104  # кількість точок історії
    history_period_days: int = 7  # крок по датах (тиждень)

    # Параметри попиту
    intermittent_share: float = 0.30  # частка продуктів з intermittent попитом
    intermittent_zero_share: float = 0.45  # частка нульових періодів для intermittent
    spike_probability: float = 0.08  # ймовірність сплеску в періоді
    spike_multiplier_min: float = 2.0
    spike_multiplier_max: float = 4.0

    # Цільові «розумні» масштаби для ресурсів
    total_storage_capacity: float = 500.0  # для орієнтирів (не пишеться у CSV)


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _sample_positive(rng: np.random.Generator, low: float, high: float) -> float:
    return float(rng.uniform(low, high))


def _choose_unique(rng: np.random.Generator, items: List[str], k: int) -> List[str]:
    if k <= 0:
        return []
    if not items:
        return []
    k = min(k, len(items))
    picked = rng.choice(items, size=k, replace=False)
    return [str(x) for x in picked]


def _split_products(
    cfg: GeneratorConfig,
    rng: np.random.Generator,
    products_df: pd.DataFrame,
) -> Tuple[List[str], List[str]]:
    product_ids = products_df["id"].astype(str).tolist()
    rng.shuffle(product_ids)
    n_dedicated = int(round(len(product_ids) * float(cfg.dedicated_product_share)))
    dedicated = sorted(product_ids[:n_dedicated])
    shared = sorted(product_ids[n_dedicated:])
    return dedicated, shared


def _generate_products(cfg: GeneratorConfig, rng: np.random.Generator) -> pd.DataFrame:
    rows: List[Dict[str, object]] = []
    for i in range(1, cfg.n_products + 1):
        product_id = f"P{i:03d}"
        volume = _sample_positive(rng, 0.2, 2.5)
        holding_cost = float(rng.uniform(5.0, 20.0))
        stockout_penalty = float(rng.uniform(50.0, 250.0))
        initial_inventory = float(rng.uniform(200.0, 450.0))

        rows.append(
            {
                "id": product_id,
                "name": f"Product {i}",
                "volume": volume,
                "holding_cost": holding_cost,
                "stockout_penalty": stockout_penalty,
                "initial_inventory": initial_inventory,
            }
        )

    return pd.DataFrame(rows)


def _generate_components(cfg: GeneratorConfig, rng: np.random.Generator) -> pd.DataFrame:
    rows: List[Dict[str, object]] = []
    for j in range(1, cfg.n_components + 1):
        comp_id = f"C{j:03d}"
        volume = _sample_positive(rng, 0.02, 0.4)
        holding_cost = float(rng.uniform(0.5, 5.0))
        procurement_cost = float(rng.uniform(10.0, 120.0))
        lead_time = int(rng.integers(1, 3))
        initial_inventory = float(rng.uniform(0.0, 250.0))

        rows.append(
            {
                "id": comp_id,
                "name": f"Component {j}",
                "volume": volume,
                "holding_cost": holding_cost,
                "procurement_cost": procurement_cost,
                "lead_time": lead_time,
                "initial_inventory": initial_inventory,
            }
        )

    return pd.DataFrame(rows)


def _generate_lines(
    cfg: GeneratorConfig,
    rng: np.random.Generator,
    dedicated_products: List[str],
) -> pd.DataFrame:
    rows: List[Dict[str, object]] = []

    # 1) Спільний пул ліній
    for l in range(1, cfg.n_lines + 1):
        line_id = f"L{l}"
        capacity_hours = float(rng.uniform(320.0, 480.0))
        rows.append({"line_id": line_id, "name": f"Line {l}", "capacity_hours": capacity_hours})

    # 2) Виділені лінії під dedicated-продукти
    for pid in dedicated_products:
        for k in range(1, int(cfg.dedicated_lines_per_product) + 1):
            line_id = f"D_{pid}_{k}"
            capacity_hours = float(rng.uniform(320.0, 480.0))
            rows.append({"line_id": line_id, "name": f"Line {line_id}", "capacity_hours": capacity_hours})

    return pd.DataFrame(rows)


def _generate_line_products(
    cfg: GeneratorConfig,
    rng: np.random.Generator,
    products_df: pd.DataFrame,
    lines_df: pd.DataFrame,
    dedicated_products: List[str],
    shared_products: List[str],
) -> pd.DataFrame:
    product_ids = products_df["id"].astype(str).tolist()
    line_ids = lines_df["line_id"].astype(str).tolist()

    shared_line_ids = [lid for lid in line_ids if not str(lid).startswith("D_")]

    rows: List[Dict[str, object]] = []

    # 1) Виділені лінії: тільки 1 продукт на лінію, по 2 лінії на продукт.
    for pid in dedicated_products:
        for k in range(1, int(cfg.dedicated_lines_per_product) + 1):
            line_id = f"D_{pid}_{k}"
            production_time = float(rng.uniform(0.6, 2.2))
            setup_cost = float(rng.uniform(80.0, 450.0))
            min_batch = float(rng.choice([0.0, float(rng.integers(5, 25))], p=[0.6, 0.4]))
            rows.append(
                {
                    "line_id": line_id,
                    "product_id": pid,
                    "production_time": production_time,
                    "setup_cost": setup_cost,
                    "min_batch": min_batch,
                }
            )

    # 2) Спільний пул: перекриття як раніше, але тільки між shared-продуктами.
    for line_id in shared_line_ids:
        products_per_line = int(rng.integers(cfg.products_per_line_min, cfg.products_per_line_max + 1))
        compatible = _choose_unique(rng, shared_products, products_per_line)

        for product_id in compatible:
            production_time = float(rng.uniform(0.6, 2.2))  # год/од
            setup_cost = float(rng.uniform(80.0, 450.0))
            min_batch = float(rng.choice([0.0, float(rng.integers(5, 25))], p=[0.6, 0.4]))

            rows.append(
                {
                    "line_id": line_id,
                    "product_id": product_id,
                    "production_time": production_time,
                    "setup_cost": setup_cost,
                    "min_batch": min_batch,
                }
            )

    # 3) Гарантія для shared: мінімум 2–3 альтернативні лінії на продукт (у shared пулі).
    existing_pairs = {(r["line_id"], r["product_id"]) for r in rows}
    for pid in shared_products:
        current_lines = {lid for (lid, p) in existing_pairs if p == pid and lid in shared_line_ids}
        target_k = int(
            rng.integers(int(cfg.shared_min_lines_per_product_min), int(cfg.shared_min_lines_per_product_max) + 1)
        )
        if len(shared_line_ids) < target_k:
            target_k = len(shared_line_ids)

        if len(current_lines) >= target_k:
            continue

        missing_k = target_k - len(current_lines)
        candidate_lines = [lid for lid in shared_line_ids if lid not in current_lines]
        if not candidate_lines:
            continue

        add_lines = _choose_unique(rng, candidate_lines, missing_k)
        for lid in add_lines:
            if (lid, pid) in existing_pairs:
                continue
            rows.append(
                {
                    "line_id": lid,
                    "product_id": pid,
                    "production_time": float(rng.uniform(0.8, 2.5)),
                    "setup_cost": float(rng.uniform(80.0, 450.0)),
                    "min_batch": 0.0,
                }
            )
            existing_pairs.add((lid, pid))

    # Гарантія: кожен продукт повинен бути сумісний хоча б з однією лінією.
    products_covered = {r["product_id"] for r in rows}

    missing_products = [pid for pid in product_ids if pid not in products_covered]
    if missing_products:
        for pid in missing_products:
            line_id = str(rng.choice(line_ids))
            if (line_id, pid) in existing_pairs:
                continue
            rows.append(
                {
                    "line_id": line_id,
                    "product_id": pid,
                    "production_time": float(rng.uniform(0.8, 2.5)),
                    "setup_cost": float(rng.uniform(80.0, 450.0)),
                    "min_batch": 0.0,
                }
            )

    df = pd.DataFrame(rows)

    # Унікалізація пар (line_id, product_id)
    df = df.drop_duplicates(subset=["line_id", "product_id"], keep="first").reset_index(drop=True)

    return df


def _generate_bom(
    cfg: GeneratorConfig,
    rng: np.random.Generator,
    products_df: pd.DataFrame,
    components_df: pd.DataFrame,
) -> pd.DataFrame:
    product_ids = products_df["id"].astype(str).tolist()
    component_ids = components_df["id"].astype(str).tolist()

    rows: List[Dict[str, object]] = []
    for pid in product_ids:
        k = int(rng.integers(cfg.components_per_product_min, cfg.components_per_product_max + 1))
        comps = _choose_unique(rng, component_ids, k)
        for cid in comps:
            qty = float(rng.uniform(1.0, 10.0))
            rows.append({"product_id": pid, "component_id": cid, "quantity": qty})

    df = pd.DataFrame(rows)
    df = df.drop_duplicates(subset=["product_id", "component_id"], keep="first").reset_index(drop=True)
    return df


def _adjust_stockout_penalties_by_bom_cost(
    products_df: pd.DataFrame,
    components_df: pd.DataFrame,
    bom_df: pd.DataFrame,
) -> pd.DataFrame:
    if products_df is None or components_df is None or bom_df is None:
        return products_df

    if len(products_df) == 0 or len(components_df) == 0 or len(bom_df) == 0:
        return products_df

    if "procurement_cost" not in components_df.columns:
        return products_df

    comp_cost = components_df[["id", "procurement_cost"]].copy()
    comp_cost["id"] = comp_cost["id"].astype(str)
    comp_cost["procurement_cost"] = pd.to_numeric(comp_cost["procurement_cost"], errors="coerce").fillna(0.0)
    comp_cost_map = dict(zip(comp_cost["id"].tolist(), comp_cost["procurement_cost"].tolist()))

    b = bom_df.copy()
    if not {"product_id", "component_id", "quantity"}.issubset(set(b.columns)):
        return products_df

    b["product_id"] = b["product_id"].astype(str)
    b["component_id"] = b["component_id"].astype(str)
    b["quantity"] = pd.to_numeric(b["quantity"], errors="coerce").fillna(0.0)

    b["comp_unit_cost"] = b["component_id"].map(lambda cid: float(comp_cost_map.get(str(cid), 0.0)))
    b["bom_cost"] = b["quantity"] * b["comp_unit_cost"]
    bom_unit_cost_by_product = b.groupby("product_id")["bom_cost"].sum().to_dict()

    p = products_df.copy()
    p["id"] = p["id"].astype(str)
    if "stockout_penalty" not in p.columns:
        p["stockout_penalty"] = 0.0
    p["stockout_penalty"] = pd.to_numeric(p["stockout_penalty"], errors="coerce").fillna(0.0)

    new_penalties = []
    for pid, old_pen in zip(p["id"].tolist(), p["stockout_penalty"].tolist()):
        unit_cost = float(bom_unit_cost_by_product.get(str(pid), 0.0))
        target_pen = 2.0 * unit_cost
        new_penalties.append(float(max(float(old_pen), float(target_pen))))

    p["stockout_penalty"] = new_penalties
    return p


def _generate_sales_history(
    cfg: GeneratorConfig,
    rng: np.random.Generator,
    products_df: pd.DataFrame,
) -> pd.DataFrame:
    product_ids = products_df["id"].astype(str).tolist()

    n_intermittent = int(round(cfg.n_products * cfg.intermittent_share))
    intermittent_products = set(_choose_unique(rng, product_ids, n_intermittent))

    end_dt = date.today()
    start_dt = end_dt - timedelta(days=cfg.history_period_days * (cfg.history_periods - 1))
    dates = [start_dt + timedelta(days=cfg.history_period_days * i) for i in range(cfg.history_periods)]

    rows: List[Dict[str, object]] = []

    for pid in product_ids:
        base = float(rng.uniform(15.0, 120.0))
        noise_scale = base * float(rng.uniform(0.10, 0.35))

        # Сезонність: один цикл на ~13 періодів (прибл. квартал при тижнях)
        season_amp = base * float(rng.uniform(0.05, 0.30))
        season = season_amp * np.sin(np.arange(cfg.history_periods) * 2.0 * np.pi / 13.0)

        series = base + season + rng.normal(0.0, noise_scale, size=cfg.history_periods)
        series = np.maximum(0.0, series)

        if pid in intermittent_products:
            zero_mask = rng.random(cfg.history_periods) < cfg.intermittent_zero_share
            series[zero_mask] = 0.0

        # Сплески
        spike_mask = rng.random(cfg.history_periods) < cfg.spike_probability
        if bool(np.any(spike_mask)):
            mult = rng.uniform(cfg.spike_multiplier_min, cfg.spike_multiplier_max, size=cfg.history_periods)
            series = np.where(spike_mask, series * mult, series)

        for dt, qty in zip(dates, series.tolist()):
            rows.append({"date": dt.isoformat(), "product_id": pid, "quantity": float(qty)})

    return pd.DataFrame(rows)


def generate_and_write_csv(target_data_dir: Path, cfg: GeneratorConfig) -> None:
    rng = np.random.default_rng(cfg.random_seed)

    _ensure_dir(target_data_dir)

    products_df = _generate_products(cfg, rng)
    components_df = _generate_components(cfg, rng)
    dedicated_products, shared_products = _split_products(cfg, rng, products_df)
    lines_df = _generate_lines(cfg, rng, dedicated_products)

    line_products_df = _generate_line_products(
        cfg,
        rng,
        products_df,
        lines_df,
        dedicated_products,
        shared_products,
    )
    bom_df = _generate_bom(cfg, rng, products_df, components_df)
    products_df = _adjust_stockout_penalties_by_bom_cost(products_df, components_df, bom_df)
    sales_df = _generate_sales_history(cfg, rng, products_df)

    products_df.to_csv(target_data_dir / "products.csv", index=False)
    components_df.to_csv(target_data_dir / "components.csv", index=False)
    lines_df.to_csv(target_data_dir / "production_lines.csv", index=False)
    line_products_df.to_csv(target_data_dir / "line_products.csv", index=False)
    bom_df.to_csv(target_data_dir / "bom.csv", index=False)
    sales_df.to_csv(target_data_dir / "sales_history.csv", index=False)

    # Мінімальне резюме
    print("Синтетичні дані згенеровано.")
    print(f"products: {len(products_df)}")
    print(f"components: {len(components_df)}")
    print(f"lines: {len(lines_df)}")
    print(f"line_products: {len(line_products_df)}")
    print(f"bom rows: {len(bom_df)}")
    print(f"sales_history rows: {len(sales_df)}")


def main() -> None:
    cfg = GeneratorConfig()

    base_dir = Path(__file__).resolve().parent
    target_data_dir = (base_dir / ".." / "синтетичні дані" / "data2").resolve()

    generate_and_write_csv(target_data_dir=target_data_dir, cfg=cfg)


if __name__ == "__main__":
    main()
