"""Об'єднання синтетичних даних у `data_union/`.
 
 Очікувана структура вхідної директорії:
 - ./data1/
 - ./data2/
 
 Скрипт створює ОДИН об'єднаний набір CSV прямо у `data_union/`.
 
 Оскільки обидва набори зазвичай мають однакові ID (P001, C001, L01, ...),
 під час об'єднання застосовується префіксація:
 - data1 -> A_
 - data2 -> B_
 
 Використання:
 - python union_data.py
 
 Примітка: цей файл не викликає оптимізацію, лише готує дані.
 """

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, Tuple

import pandas as pd


REQUIRED_FILES: Tuple[str, ...] = (
    "products.csv",
    "components.csv",
    "production_lines.csv",
    "line_products.csv",
    "bom.csv",
    "sales_history.csv",
)


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _require_files(dataset_dir: Path) -> None:
    missing = [f for f in REQUIRED_FILES if not (dataset_dir / f).exists()]
    if missing:
        raise FileNotFoundError(f"В {dataset_dir} відсутні файли: {missing}")


def _prefix_ids(df: pd.DataFrame, column: str, prefix: str) -> pd.DataFrame:
    if column not in df.columns:
        return df
    df = df.copy()
    df[column] = df[column].astype(str).map(lambda x: f"{prefix}{x}")
    return df


def _merge_two_datasets(
    a_dir: Path,
    b_dir: Path,
    out_dir: Path,
    prefix_a: str = "A_",
    prefix_b: str = "B_",
) -> None:
    _require_files(a_dir)
    _require_files(b_dir)

    _ensure_dir(out_dir)

    # ---------- products ----------
    prod_a = pd.read_csv(a_dir / "products.csv")
    prod_b = pd.read_csv(b_dir / "products.csv")
    prod_a = _prefix_ids(prod_a, "id", prefix_a)
    prod_b = _prefix_ids(prod_b, "id", prefix_b)
    products = pd.concat([prod_a, prod_b], ignore_index=True)

    # ---------- components ----------
    comp_a = pd.read_csv(a_dir / "components.csv")
    comp_b = pd.read_csv(b_dir / "components.csv")
    comp_a = _prefix_ids(comp_a, "id", prefix_a)
    comp_b = _prefix_ids(comp_b, "id", prefix_b)
    components = pd.concat([comp_a, comp_b], ignore_index=True)

    # ---------- production_lines ----------
    lines_a = pd.read_csv(a_dir / "production_lines.csv")
    lines_b = pd.read_csv(b_dir / "production_lines.csv")
    lines_a = _prefix_ids(lines_a, "line_id", prefix_a)
    lines_b = _prefix_ids(lines_b, "line_id", prefix_b)
    production_lines = pd.concat([lines_a, lines_b], ignore_index=True)

    # ---------- line_products ----------
    lp_a = pd.read_csv(a_dir / "line_products.csv")
    lp_b = pd.read_csv(b_dir / "line_products.csv")
    lp_a = _prefix_ids(lp_a, "line_id", prefix_a)
    lp_b = _prefix_ids(lp_b, "line_id", prefix_b)
    lp_a = _prefix_ids(lp_a, "product_id", prefix_a)
    lp_b = _prefix_ids(lp_b, "product_id", prefix_b)
    line_products = pd.concat([lp_a, lp_b], ignore_index=True)

    # ---------- bom ----------
    bom_a = pd.read_csv(a_dir / "bom.csv")
    bom_b = pd.read_csv(b_dir / "bom.csv")
    bom_a = _prefix_ids(bom_a, "product_id", prefix_a)
    bom_b = _prefix_ids(bom_b, "product_id", prefix_b)
    bom_a = _prefix_ids(bom_a, "component_id", prefix_a)
    bom_b = _prefix_ids(bom_b, "component_id", prefix_b)
    bom = pd.concat([bom_a, bom_b], ignore_index=True)

    # ---------- sales_history ----------
    sales_a = pd.read_csv(a_dir / "sales_history.csv")
    sales_b = pd.read_csv(b_dir / "sales_history.csv")
    sales_a = _prefix_ids(sales_a, "product_id", prefix_a)
    sales_b = _prefix_ids(sales_b, "product_id", prefix_b)
    sales_history = pd.concat([sales_a, sales_b], ignore_index=True)

    # Запис
    products.to_csv(out_dir / "products.csv", index=False)
    components.to_csv(out_dir / "components.csv", index=False)
    production_lines.to_csv(out_dir / "production_lines.csv", index=False)
    line_products.to_csv(out_dir / "line_products.csv", index=False)
    bom.to_csv(out_dir / "bom.csv", index=False)
    sales_history.to_csv(out_dir / "sales_history.csv", index=False)

    # Метадані
    meta: Dict[str, object] = {
        "source_a": str(a_dir),
        "source_b": str(b_dir),
        "prefix_a": prefix_a,
        "prefix_b": prefix_b,
        "rows": {
            "products": int(len(products)),
            "components": int(len(components)),
            "production_lines": int(len(production_lines)),
            "line_products": int(len(line_products)),
            "bom": int(len(bom)),
            "sales_history": int(len(sales_history)),
        },
    }
    with (out_dir / "union_metadata.json").open("w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


def build_union(base_dir: Path) -> Path:
    base_dir = base_dir.resolve()
    data1 = base_dir / "data1"
    data2 = base_dir / "data2"

    _require_files(data1)
    _require_files(data2)

    variant1_root = base_dir.parent
    out_root = (variant1_root / "модуль_min" / "data").resolve()
    _ensure_dir(out_root)

    _merge_two_datasets(data1, data2, out_root, prefix_a="A_", prefix_b="B_")
    return out_root


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--base-dir",
        type=str,
        default=str(Path(__file__).resolve().parent),
        help="Базова директорія, де є data1/, data2/ та буде створено data_union/",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    out_root = build_union(base_dir=Path(args.base_dir))
    print(f"Готово: {out_root}")


if __name__ == "__main__":
    main()
