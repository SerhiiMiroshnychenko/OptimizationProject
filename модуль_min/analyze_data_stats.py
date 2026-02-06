from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

import pandas as pd


@dataclass
class Paths:
    base_dir: str

    @property
    def data_dir(self) -> str:
        return os.path.join(self.base_dir, "data")

    @property
    def results_dir(self) -> str:
        return os.path.join(self.base_dir, "results")

    @property
    def out_dir(self) -> str:
        return os.path.join(self.results_dir, "data_stats")


def _read_csv(paths: Paths, filename: str) -> Optional[pd.DataFrame]:
    file_path = os.path.join(paths.data_dir, filename)
    if not os.path.exists(file_path):
        print(f"[STATS] Файл не знайдено: {file_path}")
        return None
    try:
        return pd.read_csv(file_path)
    except Exception as e:
        print(f"[STATS] Помилка читання CSV {file_path}: {e}")
        return None


def _ensure_out_dir(paths: Paths) -> None:
    os.makedirs(paths.out_dir, exist_ok=True)


def _save_df(paths: Paths, df: pd.DataFrame, name: str) -> None:
    out_path = os.path.join(paths.out_dir, name)
    df.to_csv(out_path, index=False)
    print(f"[STATS] Збережено: {out_path}")


def _series_summary(s: pd.Series) -> pd.DataFrame:
    s = pd.to_numeric(s, errors="coerce")
    return pd.DataFrame(
        {
            "count": [int(s.count())],
            "min": [float(s.min()) if s.count() else None],
            "mean": [float(s.mean()) if s.count() else None],
            "median": [float(s.median()) if s.count() else None],
            "max": [float(s.max()) if s.count() else None],
        }
    )


def analyze(paths: Paths) -> None:
    _ensure_out_dir(paths)

    products = _read_csv(paths, "products.csv")
    components = _read_csv(paths, "components.csv")
    production_lines = _read_csv(paths, "production_lines.csv")
    line_products = _read_csv(paths, "line_products.csv")
    bom = _read_csv(paths, "bom.csv")

    # -------------------- Products / Components basic stats --------------------
    if products is not None:
        req_cols = {"id", "volume", "holding_cost", "stockout_penalty", "initial_inventory"}
        missing = req_cols - set(products.columns)
        if missing:
            print(f"[STATS] products.csv: відсутні колонки: {sorted(missing)}")
        else:
            prod_initial_volume_total = float((products["initial_inventory"] * products["volume"]).sum())
            prod_volume_total = float(products["volume"].sum())
            prod_initial_total = float(products["initial_inventory"].sum())

            print("[STATS] products.csv:")
            print(f"  - n_products: {len(products)}")
            print(f"  - initial_inventory_total: {prod_initial_total:,.2f}")
            print(f"  - volume_total (sum volumes): {prod_volume_total:,.2f}")
            print(f"  - initial_volume_total: {prod_initial_volume_total:,.2f}")

            _save_df(paths, _series_summary(products["volume"]), "products_volume_summary.csv")
            _save_df(paths, _series_summary(products["initial_inventory"]), "products_initial_inventory_summary.csv")
            _save_df(paths, _series_summary(products["holding_cost"]), "products_holding_cost_summary.csv")
            _save_df(paths, _series_summary(products["stockout_penalty"]), "products_stockout_penalty_summary.csv")

    if components is not None:
        req_cols = {"id", "volume", "holding_cost", "procurement_cost", "initial_inventory"}
        missing = req_cols - set(components.columns)
        if missing:
            print(f"[STATS] components.csv: відсутні колонки: {sorted(missing)}")
        else:
            comp_initial_volume_total = float((components["initial_inventory"] * components["volume"]).sum())
            comp_volume_total = float(components["volume"].sum())
            comp_initial_total = float(components["initial_inventory"].sum())

            print("[STATS] components.csv:")
            print(f"  - n_components: {len(components)}")
            print(f"  - initial_inventory_total: {comp_initial_total:,.2f}")
            print(f"  - volume_total (sum volumes): {comp_volume_total:,.2f}")
            print(f"  - initial_volume_total: {comp_initial_volume_total:,.2f}")

            _save_df(paths, _series_summary(components["volume"]), "components_volume_summary.csv")
            _save_df(paths, _series_summary(components["initial_inventory"]), "components_initial_inventory_summary.csv")
            _save_df(paths, _series_summary(components["holding_cost"]), "components_holding_cost_summary.csv")
            _save_df(paths, _series_summary(components["procurement_cost"]), "components_procurement_cost_summary.csv")

    # -------------------- Production lines stats --------------------
    if production_lines is not None and "capacity_hours" in production_lines.columns:
        print("[STATS] production_lines.csv:")
        print(f"  - n_lines: {len(production_lines)}")
        print(f"  - capacity_per_period_total: {float(production_lines['capacity_hours'].sum()):,.2f}")
        _save_df(paths, _series_summary(production_lines["capacity_hours"]), "lines_capacity_hours_summary.csv")

    # -------------------- Compatibility stats (line_products) --------------------
    if line_products is not None:
        req_cols = {"line_id", "product_id", "production_time", "setup_cost", "min_batch"}
        missing = req_cols - set(line_products.columns)
        if missing:
            print(f"[STATS] line_products.csv: відсутні колонки: {sorted(missing)}")
        else:
            lp = line_products.copy()

            # Скільки ліній на продукт
            lines_per_product = (
                lp.groupby("product_id")["line_id"].nunique().reset_index(name="lines_count")
            )
            _save_df(paths, lines_per_product.sort_values("lines_count", ascending=True), "lines_per_product.csv")

            # Скільки продуктів на лінію
            products_per_line = (
                lp.groupby("line_id")["product_id"].nunique().reset_index(name="products_count")
            )
            _save_df(paths, products_per_line.sort_values("products_count", ascending=True), "products_per_line.csv")

            # Розподіл production_time
            _save_df(paths, _series_summary(lp["production_time"]), "production_time_summary.csv")

            # Для кожного продукту: мінімальний production_time серед сумісних ліній
            min_pt = (
                lp.groupby("product_id")["production_time"].min().reset_index(name="min_production_time")
            )
            _save_df(paths, min_pt.sort_values("min_production_time", ascending=False), "min_production_time_per_product.csv")

            # Зведення для друку
            print("[STATS] line_products.csv:")
            print(f"  - n_compat_rows: {len(lp)}")
            print(
                "  - lines_per_product[min/avg/max]: "
                f"({int(lines_per_product['lines_count'].min())}/"
                f"{float(lines_per_product['lines_count'].mean()):.2f}/"
                f"{int(lines_per_product['lines_count'].max())})"
            )
            print(
                "  - products_per_line[min/avg/max]: "
                f"({int(products_per_line['products_count'].min())}/"
                f"{float(products_per_line['products_count'].mean()):.2f}/"
                f"{int(products_per_line['products_count'].max())})"
            )

    # -------------------- BOM stats --------------------
    if bom is not None:
        req_cols = {"product_id", "component_id", "quantity"}
        missing = req_cols - set(bom.columns)
        if missing:
            print(f"[STATS] bom.csv: відсутні колонки: {sorted(missing)}")
        else:
            b = bom.copy()
            b["quantity"] = pd.to_numeric(b["quantity"], errors="coerce").fillna(0.0)
            b = b[b["quantity"] > 0]

            comps_per_product = (
                b.groupby("product_id")["component_id"].nunique().reset_index(name="components_count")
            )
            _save_df(paths, comps_per_product.sort_values("components_count", ascending=False), "components_per_product.csv")

            products_per_comp = (
                b.groupby("component_id")["product_id"].nunique().reset_index(name="products_count")
            )
            _save_df(paths, products_per_comp.sort_values("products_count", ascending=False), "products_per_component.csv")

            qty_summary = _series_summary(b["quantity"])
            _save_df(paths, qty_summary, "bom_quantity_summary.csv")

            print("[STATS] bom.csv:")
            print(f"  - n_bom_rows_nonzero: {len(b)}")
            print(
                "  - components_per_product[min/avg/max]: "
                f"({int(comps_per_product['components_count'].min())}/"
                f"{float(comps_per_product['components_count'].mean()):.2f}/"
                f"{int(comps_per_product['components_count'].max())})"
            )
            print(
                "  - products_per_component[min/avg/max]: "
                f"({int(products_per_comp['products_count'].min())}/"
                f"{float(products_per_comp['products_count'].mean()):.2f}/"
                f"{int(products_per_comp['products_count'].max())})"
            )

    # -------------------- Markdown summary --------------------
    report_lines = []
    report_lines.append("# Data statistics report\n")
    report_lines.append(f"- base_dir: `{paths.base_dir}`")
    report_lines.append(f"- data_dir: `{paths.data_dir}`")
    report_lines.append(f"- out_dir: `{paths.out_dir}`\n")

    report_lines.append("## Generated files\n")
    try:
        files = sorted(os.listdir(paths.out_dir))
    except Exception:
        files = []

    for f in files:
        report_lines.append(f"- `{f}`")

    report_path = os.path.join(paths.out_dir, "REPORT.md")
    with open(report_path, "w", encoding="utf-8") as fp:
        fp.write("\n".join(report_lines) + "\n")
    print(f"[STATS] Збережено: {report_path}")


def main() -> None:
    # Скрипт запускай з будь-якої директорії — він сам визначить base_dir як директорію файлу.
    base_dir = os.path.dirname(os.path.abspath(__file__))
    analyze(Paths(base_dir=base_dir))


if __name__ == "__main__":
    main()
