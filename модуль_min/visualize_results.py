from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
from plotly.subplots import make_subplots


@dataclass(frozen=True)
class ReportPaths:
    module_dir: Path
    results_case_dir: Path

    @property
    def data_dir(self) -> Path:
        return self.module_dir / "data"

    @property
    def plots_dir(self) -> Path:
        return self.results_case_dir / "plots"

    @property
    def kpis_json(self) -> Path:
        return self.results_case_dir / "kpis.json"

    @property
    def production_plans_csv(self) -> Path:
        return self.results_case_dir / "production_plans.csv"

    @property
    def procurement_plans_csv(self) -> Path:
        return self.results_case_dir / "procurement_plans.csv"

    @property
    def inventory_levels_csv(self) -> Path:
        return self.results_case_dir / "inventory_levels.csv"

    @property
    def backorders_csv(self) -> Path:
        return self.results_case_dir / "backorders.csv"

    @property
    def products_csv(self) -> Path:
        return self.data_dir / "products.csv"

    @property
    def components_csv(self) -> Path:
        return self.data_dir / "components.csv"

    @property
    def production_lines_csv(self) -> Path:
        return self.data_dir / "production_lines.csv"

    @property
    def line_products_csv(self) -> Path:
        return self.data_dir / "line_products.csv"


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(str(path))
    return pd.read_csv(path)


def _read_json(path: Path) -> Dict[str, float]:
    if not path.exists():
        raise FileNotFoundError(str(path))
    return json.loads(path.read_text(encoding="utf-8"))


def _format_kpis(kpis: Dict[str, float]) -> pd.DataFrame:
    rows = []
    for k, v in kpis.items():
        if isinstance(v, (int, float)):
            rows.append({"metric": str(k), "value": float(v)})
        else:
            rows.append({"metric": str(k), "value": v})
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return df
    return df.sort_values("metric").reset_index(drop=True)


def _fig_kpi_table(kpis: Dict[str, float]) -> go.Figure:
    df = _format_kpis(kpis)
    if len(df) == 0:
        return go.Figure()

    def _fmt(x: object) -> str:
        if isinstance(x, (int, float)):
            if abs(float(x)) >= 1000:
                return f"{float(x):,.2f}"
            return f"{float(x):.6f}".rstrip("0").rstrip(".")
        return str(x)

    fig = go.Figure(
        data=[
            go.Table(
                header={"values": ["Метрика", "Значення"], "align": "left"},
                cells={
                    "values": [df["metric"].tolist(), [ _fmt(x) for x in df["value"].tolist() ]],
                    "align": "left",
                },
            )
        ]
    )
    fig.update_layout(title_text="KPI", margin=dict(l=10, r=10, t=40, b=10))
    return fig


def _fig_backorders(backorders: pd.DataFrame) -> go.Figure:
    if len(backorders) == 0:
        fig = go.Figure()
        fig.update_layout(title_text="Backorders (порожньо)")
        return fig

    df = backorders.copy()
    df["period"] = pd.to_numeric(df["period"], errors="coerce").astype(int)
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce").fillna(0.0)

    periods = sorted(df["period"].unique().tolist())
    products = sorted(df["product_id"].astype(str).unique().tolist())

    fig = go.Figure()
    for pid in products:
        s = df[df["product_id"].astype(str) == pid].set_index("period")["quantity"]
        y = [float(s.get(p, 0.0)) for p in periods]
        fig.add_trace(go.Bar(name=str(pid), x=periods, y=y))

    fig.update_layout(
        title_text="Backorders по періодах (stacked)",
        barmode="stack",
        xaxis_title="Період",
        yaxis_title="Backorder (од.)",
        margin=dict(l=10, r=10, t=50, b=10),
    )
    return fig


def _fig_inventory_products(inventory: pd.DataFrame, products: pd.DataFrame, top_n: int = 12) -> go.Figure:
    if len(inventory) == 0:
        fig = go.Figure()
        fig.update_layout(title_text="Inventory (порожньо)")
        return fig

    inv = inventory.copy()
    inv = inv[inv["item_type"].astype(str) == "product"].copy()
    if len(inv) == 0:
        fig = go.Figure()
        fig.update_layout(title_text="Inventory: продукти (порожньо)")
        return fig

    inv["period"] = pd.to_numeric(inv["period"], errors="coerce").astype(int)
    inv["quantity"] = pd.to_numeric(inv["quantity"], errors="coerce").fillna(0.0)

    periods = sorted(inv["period"].unique().tolist())
    last_period = max(periods)

    last = inv[inv["period"] == last_period].groupby("item_id")["quantity"].sum().sort_values(ascending=False)
    top_items = last.head(int(top_n)).index.astype(str).tolist()

    name_map = {}
    if "id" in products.columns and "name" in products.columns:
        name_map = dict(zip(products["id"].astype(str).tolist(), products["name"].astype(str).tolist()))

    fig = go.Figure()
    for item_id in top_items:
        s = inv[inv["item_id"].astype(str) == str(item_id)].set_index("period")["quantity"]
        y = [float(s.get(p, 0.0)) for p in periods]
        fig.add_trace(go.Scatter(x=periods, y=y, mode="lines+markers", name=name_map.get(str(item_id), str(item_id))))

    fig.update_layout(
        title_text=f"Запаси продуктів: top-{len(top_items)} за запасом в останній період",
        xaxis_title="Період",
        yaxis_title="Запас (од.)",
        margin=dict(l=10, r=10, t=50, b=10),
    )
    return fig


def _capacity_utilization_frame(
    production_plans: pd.DataFrame,
    production_lines: pd.DataFrame,
    line_products: pd.DataFrame,
) -> pd.DataFrame:
    if len(production_plans) == 0:
        return pd.DataFrame(columns=["line_id", "period", "used_hours", "capacity_hours", "utilization"])

    pp = production_plans.copy()
    pp["period"] = pd.to_numeric(pp["period"], errors="coerce").astype(int)
    pp["quantity"] = pd.to_numeric(pp["quantity"], errors="coerce").fillna(0.0)

    lp = line_products[["line_id", "product_id", "production_time"]].copy()
    lp["production_time"] = pd.to_numeric(lp["production_time"], errors="coerce").fillna(0.0)

    merged = pp.merge(lp, on=["line_id", "product_id"], how="left")
    merged["production_time"] = pd.to_numeric(merged["production_time"], errors="coerce").fillna(0.0)
    merged["used_hours"] = merged["quantity"] * merged["production_time"]

    used = merged.groupby(["line_id", "period"], as_index=False)["used_hours"].sum()

    lines = production_lines[["line_id", "capacity_hours"]].copy()
    lines["capacity_hours"] = pd.to_numeric(lines["capacity_hours"], errors="coerce").fillna(0.0)

    df = used.merge(lines, on="line_id", how="left")
    df["capacity_hours"] = pd.to_numeric(df["capacity_hours"], errors="coerce").fillna(0.0)
    df["utilization"] = df.apply(lambda r: (float(r["used_hours"]) / float(r["capacity_hours"])) if float(r["capacity_hours"]) > 0 else 0.0, axis=1)
    return df


def _fig_capacity_heatmap(cap_df: pd.DataFrame) -> go.Figure:
    if len(cap_df) == 0:
        fig = go.Figure()
        fig.update_layout(title_text="Capacity heatmap (порожньо)")
        return fig

    df = cap_df.copy()
    df["period"] = pd.to_numeric(df["period"], errors="coerce").astype(int)

    max_util = df.groupby("line_id")["utilization"].max().sort_values(ascending=False)
    top_lines = max_util.head(40).index.astype(str).tolist()

    df = df[df["line_id"].astype(str).isin(top_lines)].copy()

    periods = sorted(df["period"].unique().tolist())
    lines = top_lines

    pivot = df.pivot_table(index="line_id", columns="period", values="utilization", aggfunc="sum", fill_value=0.0)
    z = [[float(pivot.get(p, pd.Series()).get(l, 0.0)) for p in periods] for l in lines]

    fig = go.Figure(
        data=go.Heatmap(
            z=z,
            x=periods,
            y=lines,
            colorscale="Viridis",
            zmin=0.0,
            zmax=1.0,
            colorbar=dict(title="util"),
        )
    )
    fig.update_layout(
        title_text="Heatmap завантаження ліній (top-40 за max util)",
        xaxis_title="Період",
        yaxis_title="Лінія",
        margin=dict(l=10, r=10, t=50, b=10),
        height=900,
    )
    return fig


def _fig_procurement(procurement: pd.DataFrame, components: pd.DataFrame, top_n: int = 12) -> go.Figure:
    if len(procurement) == 0:
        fig = go.Figure()
        fig.update_layout(title_text="Procurement (порожньо)")
        return fig

    pr = procurement.copy()
    pr["period"] = pd.to_numeric(pr["period"], errors="coerce").astype(int)
    pr["quantity"] = pd.to_numeric(pr["quantity"], errors="coerce").fillna(0.0)

    comp = components[["id", "procurement_cost"]].copy()
    comp["procurement_cost"] = pd.to_numeric(comp["procurement_cost"], errors="coerce").fillna(0.0)

    pr = pr.merge(comp, left_on="component_id", right_on="id", how="left")
    pr["procurement_cost"] = pd.to_numeric(pr["procurement_cost"], errors="coerce").fillna(0.0)
    pr["cost"] = pr["quantity"] * pr["procurement_cost"]

    totals = pr.groupby("component_id")["cost"].sum().sort_values(ascending=False)
    top_components = totals.head(int(top_n)).index.astype(str).tolist()

    pr = pr[pr["component_id"].astype(str).isin(top_components)].copy()
    periods = sorted(pr["period"].unique().tolist())

    fig = go.Figure()
    for cid in top_components:
        s = pr[pr["component_id"].astype(str) == cid].set_index("period")["cost"]
        y = [float(s.get(p, 0.0)) for p in periods]
        fig.add_trace(go.Bar(name=str(cid), x=periods, y=y))

    fig.update_layout(
        title_text=f"Закупівлі: top-{len(top_components)} компонентів за вартістю (stacked)",
        barmode="stack",
        xaxis_title="Період",
        yaxis_title="Вартість закупівель",
        margin=dict(l=10, r=10, t=50, b=10),
    )
    return fig


def _storage_snapshot(
    products: pd.DataFrame,
    components: pd.DataFrame,
    inventory_levels: pd.DataFrame,
    period: int,
    use_initial_for_period_1: bool,
) -> pd.DataFrame:
    p = products[["id", "name", "volume", "initial_inventory"]].copy()
    p["id"] = p["id"].astype(str)
    p["volume"] = pd.to_numeric(p["volume"], errors="coerce").fillna(0.0)
    p["initial_inventory"] = pd.to_numeric(p["initial_inventory"], errors="coerce").fillna(0.0)

    c = components[["id", "name", "volume", "initial_inventory"]].copy()
    c["id"] = c["id"].astype(str)
    c["volume"] = pd.to_numeric(c["volume"], errors="coerce").fillna(0.0)
    c["initial_inventory"] = pd.to_numeric(c["initial_inventory"], errors="coerce").fillna(0.0)

    if use_initial_for_period_1 and int(period) == 1:
        p_qty = p[["id", "name", "volume"]].copy()
        p_qty["item_type"] = "product"
        p_qty["quantity"] = p["initial_inventory"].astype(float)

        c_qty = c[["id", "name", "volume"]].copy()
        c_qty["item_type"] = "component"
        c_qty["quantity"] = c["initial_inventory"].astype(float)

        snap = pd.concat([p_qty, c_qty], ignore_index=True)
    else:
        inv = inventory_levels.copy()
        inv["period"] = pd.to_numeric(inv["period"], errors="coerce").astype(int)
        inv["quantity"] = pd.to_numeric(inv["quantity"], errors="coerce").fillna(0.0)
        inv = inv[inv["period"] == int(period)].copy()

        prod = inv[inv["item_type"].astype(str) == "product"].merge(
            p[["id", "name", "volume"]], left_on="item_id", right_on="id", how="left"
        )
        prod["item_type"] = "product"

        comp = inv[inv["item_type"].astype(str) == "component"].merge(
            c[["id", "name", "volume"]], left_on="item_id", right_on="id", how="left"
        )
        comp["item_type"] = "component"

        snap = pd.concat([prod[["id", "name", "volume", "item_type", "quantity"]], comp[["id", "name", "volume", "item_type", "quantity"]]], ignore_index=True)

    snap["quantity"] = pd.to_numeric(snap["quantity"], errors="coerce").fillna(0.0)
    snap["volume"] = pd.to_numeric(snap["volume"], errors="coerce").fillna(0.0)
    snap["used_volume"] = snap["quantity"] * snap["volume"]
    snap["name"] = snap["name"].astype(str).fillna(snap["id"].astype(str))
    return snap


def _fig_storage_distribution(
    products: pd.DataFrame,
    components: pd.DataFrame,
    inventory_levels: pd.DataFrame,
    period: int,
    title: str,
    top_n: int = 25,
    use_initial_for_period_1: bool = True,
) -> go.Figure:
    snap = _storage_snapshot(products, components, inventory_levels, period=period, use_initial_for_period_1=use_initial_for_period_1)
    if len(snap) == 0:
        fig = go.Figure()
        fig.update_layout(title_text=f"{title} (порожньо)")
        return fig

    snap = snap.sort_values("used_volume", ascending=False).reset_index(drop=True)

    top = snap.head(int(top_n)).copy()
    rest = snap.iloc[int(top_n):].copy()

    if len(rest) > 0:
        rest_row = {
            "id": "OTHER",
            "name": "Інші",
            "volume": 0.0,
            "item_type": "other",
            "quantity": 0.0,
            "used_volume": float(rest["used_volume"].sum()),
        }
        top = pd.concat([top, pd.DataFrame([rest_row])], ignore_index=True)

    fig = go.Figure(
        go.Treemap(
            labels=top["name"].tolist(),
            parents=["" for _ in range(len(top))],
            values=top["used_volume"].tolist(),
            hovertemplate="%{label}<br>Обсяг=%{value:,.2f}<extra></extra>",
        )
    )
    fig.update_layout(title_text=title, margin=dict(l=10, r=10, t=50, b=10), height=700)
    return fig


def _treemap_topn_labels_values(snap: pd.DataFrame, top_n: int) -> Tuple[list[str], list[float]]:
    if len(snap) == 0:
        return [], []

    s = snap.copy()
    s["used_volume"] = pd.to_numeric(s["used_volume"], errors="coerce").fillna(0.0)
    s["name"] = s["name"].astype(str)
    s = s.sort_values("used_volume", ascending=False).reset_index(drop=True)

    top = s.head(int(top_n)).copy()
    rest = s.iloc[int(top_n):].copy()
    if len(rest) > 0:
        top = pd.concat(
            [
                top,
                pd.DataFrame(
                    [
                        {
                            "name": "Інші",
                            "used_volume": float(rest["used_volume"].sum()),
                        }
                    ]
                ),
            ],
            ignore_index=True,
        )

    labels = top["name"].tolist()
    values = [float(x) for x in top["used_volume"].tolist()]
    return labels, values


def _fig_storage_treemap_by_period(
    products: pd.DataFrame,
    components: pd.DataFrame,
    inventory_levels: pd.DataFrame,
    top_n: int = 25,
    use_initial_for_period_1: bool = True,
) -> go.Figure:
    if len(inventory_levels) > 0 and "period" in inventory_levels.columns:
        inv = inventory_levels.copy()
        inv["period"] = pd.to_numeric(inv["period"], errors="coerce").fillna(1).astype(int)
        last_period = int(inv["period"].max())
    else:
        last_period = 1

    periods = list(range(1, last_period + 1))

    base = make_subplots(
        rows=1,
        cols=2,
        specs=[[{"type": "treemap"}, {"type": "treemap"}]],
        subplot_titles=("Початок", "Кінець"),
    )

    snap_begin_1 = _storage_snapshot(
        products=products,
        components=components,
        inventory_levels=inventory_levels,
        period=1,
        use_initial_for_period_1=use_initial_for_period_1,
    )
    snap_end_1 = _storage_snapshot(
        products=products,
        components=components,
        inventory_levels=inventory_levels,
        period=1,
        use_initial_for_period_1=False,
    )

    labels_b, values_b = _treemap_topn_labels_values(snap_begin_1, top_n=top_n)
    labels_e, values_e = _treemap_topn_labels_values(snap_end_1, top_n=top_n)

    base.add_trace(
        go.Treemap(
            labels=labels_b,
            parents=["" for _ in range(len(labels_b))],
            values=values_b,
            hovertemplate="%{label}<br>Обсяг=%{value:,.2f}<extra></extra>",
        ),
        row=1,
        col=1,
    )
    base.add_trace(
        go.Treemap(
            labels=labels_e,
            parents=["" for _ in range(len(labels_e))],
            values=values_e,
            hovertemplate="%{label}<br>Обсяг=%{value:,.2f}<extra></extra>",
        ),
        row=1,
        col=2,
    )

    frames = []
    for t in periods:
        snap_begin = _storage_snapshot(
            products=products,
            components=components,
            inventory_levels=inventory_levels,
            period=1 if t == 1 else int(t - 1),
            use_initial_for_period_1=use_initial_for_period_1,
        )
        if t > 1:
            snap_begin = _storage_snapshot(
                products=products,
                components=components,
                inventory_levels=inventory_levels,
                period=int(t - 1),
                use_initial_for_period_1=False,
            )

        snap_end = _storage_snapshot(
            products=products,
            components=components,
            inventory_levels=inventory_levels,
            period=int(t),
            use_initial_for_period_1=False,
        )

        lb, vb = _treemap_topn_labels_values(snap_begin, top_n=top_n)
        le, ve = _treemap_topn_labels_values(snap_end, top_n=top_n)

        frames.append(
            go.Frame(
                name=f"t{t}",
                data=[
                    go.Treemap(
                        labels=lb,
                        parents=["" for _ in range(len(lb))],
                        values=vb,
                        hovertemplate="%{label}<br>Обсяг=%{value:,.2f}<extra></extra>",
                    ),
                    go.Treemap(
                        labels=le,
                        parents=["" for _ in range(len(le))],
                        values=ve,
                        hovertemplate="%{label}<br>Обсяг=%{value:,.2f}<extra></extra>",
                    ),
                ],
            )
        )

    steps = []
    for t in periods:
        steps.append(
            {
                "args": [[f"t{t}"], {"frame": {"duration": 0, "redraw": True}, "mode": "immediate"}],
                "label": str(t),
                "method": "animate",
            }
        )

    base.update_layout(
        title_text="Розподіл складу (обсяг) по кроках", 
        height=720,
        margin=dict(l=10, r=10, t=70, b=10),
        updatemenus=[
            {
                "type": "buttons",
                "direction": "left",
                "x": 0.0,
                "y": 1.10,
                "buttons": [
                    {
                        "label": "Play",
                        "method": "animate",
                        "args": [
                            None,
                            {
                                "frame": {"duration": 700, "redraw": True},
                                "fromcurrent": True,
                                "transition": {"duration": 150},
                            },
                        ],
                    },
                    {
                        "label": "Pause",
                        "method": "animate",
                        "args": [[None], {"frame": {"duration": 0, "redraw": False}, "mode": "immediate"}],
                    },
                ],
            }
        ],
        sliders=[
            {
                "active": 0,
                "y": -0.02,
                "x": 0.05,
                "len": 0.90,
                "currentvalue": {"prefix": "Період: ", "visible": True},
                "steps": steps,
            }
        ],
    )

    base.frames = frames
    return base


def _storage_used_volume_by_period(
    products: pd.DataFrame,
    components: pd.DataFrame,
    inventory_levels: pd.DataFrame,
    use_initial_for_period_1: bool,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Повертає:
    - df_totals: period -> used_volume_product/used_volume_component/used_volume_total
    - df_items: period,item_type,id,name,used_volume (для побудови stacked по top-N)
    """

    if len(inventory_levels) > 0 and "period" in inventory_levels.columns:
        inv = inventory_levels.copy()
        inv["period"] = pd.to_numeric(inv["period"], errors="coerce").fillna(1).astype(int)
        periods = sorted(inv["period"].unique().tolist())
        last_period = int(max(periods)) if periods else 1
    else:
        inv = pd.DataFrame(columns=["item_id", "item_type", "period", "quantity"])
        last_period = 1

    all_periods = list(range(1, last_period + 1))

    p = products[["id", "name", "volume", "initial_inventory"]].copy()
    p["id"] = p["id"].astype(str)
    p["name"] = p["name"].astype(str)
    p["volume"] = pd.to_numeric(p["volume"], errors="coerce").fillna(0.0)
    p["initial_inventory"] = pd.to_numeric(p["initial_inventory"], errors="coerce").fillna(0.0)

    c = components[["id", "name", "volume", "initial_inventory"]].copy()
    c["id"] = c["id"].astype(str)
    c["name"] = c["name"].astype(str)
    c["volume"] = pd.to_numeric(c["volume"], errors="coerce").fillna(0.0)
    c["initial_inventory"] = pd.to_numeric(c["initial_inventory"], errors="coerce").fillna(0.0)

    inv = inv.copy()
    if len(inv) > 0:
        inv["item_id"] = inv["item_id"].astype(str)
        inv["item_type"] = inv["item_type"].astype(str)
        inv["quantity"] = pd.to_numeric(inv["quantity"], errors="coerce").fillna(0.0)

    item_rows = []
    totals_rows = []

    for t in all_periods:
        if use_initial_for_period_1 and t == 1:
            prod_snap = p[["id", "name", "volume"]].copy()
            prod_snap["item_type"] = "product"
            prod_snap["quantity"] = p["initial_inventory"].astype(float)

            comp_snap = c[["id", "name", "volume"]].copy()
            comp_snap["item_type"] = "component"
            comp_snap["quantity"] = c["initial_inventory"].astype(float)

            snap = pd.concat([prod_snap, comp_snap], ignore_index=True)
        else:
            inv_t = inv[inv["period"] == int(t)].copy()
            prod = inv_t[inv_t["item_type"] == "product"].merge(
                p[["id", "name", "volume"]], left_on="item_id", right_on="id", how="left"
            )
            prod["item_type"] = "product"
            prod = prod.rename(columns={"quantity": "quantity"})

            comp = inv_t[inv_t["item_type"] == "component"].merge(
                c[["id", "name", "volume"]], left_on="item_id", right_on="id", how="left"
            )
            comp["item_type"] = "component"

            snap = pd.concat(
                [
                    prod[["id", "name", "volume", "item_type", "quantity"]],
                    comp[["id", "name", "volume", "item_type", "quantity"]],
                ],
                ignore_index=True,
            )

        snap["quantity"] = pd.to_numeric(snap["quantity"], errors="coerce").fillna(0.0)
        snap["volume"] = pd.to_numeric(snap["volume"], errors="coerce").fillna(0.0)
        snap["used_volume"] = snap["quantity"] * snap["volume"]

        for r in snap[["item_type", "id", "name", "used_volume"]].to_dict("records"):
            item_rows.append(
                {
                    "period": int(t),
                    "item_type": str(r["item_type"]),
                    "id": str(r["id"]),
                    "name": str(r["name"]),
                    "used_volume": float(r["used_volume"]),
                }
            )

        prod_vol = float(snap[snap["item_type"] == "product"]["used_volume"].sum())
        comp_vol = float(snap[snap["item_type"] == "component"]["used_volume"].sum())
        totals_rows.append(
            {
                "period": int(t),
                "products_used_volume": prod_vol,
                "components_used_volume": comp_vol,
                "total_used_volume": prod_vol + comp_vol,
            }
        )

    df_totals = pd.DataFrame(totals_rows)
    df_items = pd.DataFrame(item_rows)
    return df_totals, df_items


def _fig_storage_over_time(
    products: pd.DataFrame,
    components: pd.DataFrame,
    inventory_levels: pd.DataFrame,
    top_n: int = 20,
    use_initial_for_period_1: bool = True,
) -> go.Figure:
    df_totals, df_items = _storage_used_volume_by_period(
        products=products,
        components=components,
        inventory_levels=inventory_levels,
        use_initial_for_period_1=use_initial_for_period_1,
    )

    if len(df_totals) == 0:
        fig = go.Figure()
        fig.update_layout(title_text="Склад у часі (порожньо)")
        return fig

    periods = df_totals["period"].astype(int).tolist()

    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.10,
        subplot_titles=(
            "Заповнення складу (обсяг) по періодах",
            f"Розподіл складу (обсяг) по періодах: top-{int(top_n)} позицій + Інші",
        ),
    )

    fig.add_trace(
        go.Scatter(
            x=periods,
            y=df_totals["products_used_volume"].tolist(),
            mode="lines+markers",
            name="Products volume",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=periods,
            y=df_totals["components_used_volume"].tolist(),
            mode="lines+markers",
            name="Components volume",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=periods,
            y=df_totals["total_used_volume"].tolist(),
            mode="lines+markers",
            name="Total volume",
        ),
        row=1,
        col=1,
    )

    df_items = df_items.copy()
    df_items["used_volume"] = pd.to_numeric(df_items["used_volume"], errors="coerce").fillna(0.0)
    item_totals = df_items.groupby(["item_type", "id", "name"], as_index=False)["used_volume"].sum()
    item_totals = item_totals.sort_values("used_volume", ascending=False).reset_index(drop=True)
    top_keys = item_totals.head(int(top_n))[["item_type", "id"]].apply(lambda r: (str(r["item_type"]), str(r["id"])), axis=1).tolist()
    top_set = set(top_keys)

    df_items["key"] = df_items[["item_type", "id"]].apply(lambda r: (str(r["item_type"]), str(r["id"])), axis=1)
    df_top = df_items[df_items["key"].isin(top_set)].copy()
    df_other = df_items[~df_items["key"].isin(top_set)].copy()

    df_other_grouped = df_other.groupby("period", as_index=False)["used_volume"].sum()

    # Stacked bar: кожен top-item як серія
    series_order = item_totals.head(int(top_n)).copy()
    for _, r in series_order.iterrows():
        itype = str(r["item_type"])
        iid = str(r["id"])
        name = str(r["name"])
        s = df_top[(df_top["item_type"].astype(str) == itype) & (df_top["id"].astype(str) == iid)].set_index("period")["used_volume"]
        y = [float(s.get(p, 0.0)) for p in periods]
        fig.add_trace(go.Bar(name=name, x=periods, y=y), row=2, col=1)

    y_other = [float(df_other_grouped.set_index("period")["used_volume"].get(p, 0.0)) for p in periods]
    fig.add_trace(go.Bar(name="Інші", x=periods, y=y_other), row=2, col=1)

    fig.update_layout(
        barmode="stack",
        height=950,
        margin=dict(l=10, r=10, t=70, b=10),
        xaxis2_title="Період",
        yaxis_title="Обсяг (volume)",
        yaxis2_title="Обсяг (volume)",
    )
    return fig


def _html_tabs(sections: Dict[str, str], title: str) -> str:
    tab_ids = [f"tab_{i}" for i in range(len(sections))]
    labels = list(sections.keys())

    buttons = []
    for i, (tab_id, label) in enumerate(zip(tab_ids, labels)):
        active = " active" if i == 0 else ""
        buttons.append(f"<button class='tablink{active}' onclick=\"openTab('{tab_id}')\">{label}</button>")

    bodies = []
    for i, tab_id in enumerate(tab_ids):
        display = "block" if i == 0 else "none"
        bodies.append(f"<div id='{tab_id}' class='tabcontent' style='display:{display};'>{sections[labels[i]]}</div>")

    css = """
    <style>
      body { font-family: Arial, sans-serif; margin: 0; padding: 0; }
      .header { padding: 12px 16px; border-bottom: 1px solid #e5e5e5; }
      .tabs { display: flex; gap: 8px; padding: 10px 16px; border-bottom: 1px solid #e5e5e5; flex-wrap: wrap; }
      .tablink { background: #f3f3f3; border: 1px solid #ddd; padding: 8px 12px; cursor: pointer; border-radius: 6px; }
      .tablink.active { background: #111827; color: white; border-color: #111827; }
      .tabcontent { padding: 12px 16px; }
    </style>
    """

    js = """
    <script>
      function openTab(tabId) {
        var i;
        var contents = document.getElementsByClassName('tabcontent');
        for (i = 0; i < contents.length; i++) { contents[i].style.display = 'none'; }

        var links = document.getElementsByClassName('tablink');
        for (i = 0; i < links.length; i++) { links[i].classList.remove('active'); }

        document.getElementById(tabId).style.display = 'block';

        // активна кнопка
        for (i = 0; i < links.length; i++) {
          if (links[i].getAttribute('onclick') === "openTab('" + tabId + "')") {
            links[i].classList.add('active');
          }
        }
      }
    </script>
    """

    return (
        "<!DOCTYPE html>\n"
        "<html><head><meta charset='utf-8'>"
        f"<title>{title}</title>"
        "<script src='https://cdn.plot.ly/plotly-2.27.0.min.js'></script>"
        f"{css}</head><body>"
        f"<div class='header'><h2 style='margin:0;'>{title}</h2></div>"
        f"<div class='tabs'>{''.join(buttons)}</div>"
        f"{''.join(bodies)}"
        f"{js}"
        "</body></html>"
    )


def build_report(results_case_dir: Optional[Path] = None) -> Path:
    module_dir = Path(__file__).resolve().parent
    if results_case_dir is None:
        results_case_dir = (module_dir / "results" / "current_capacity").resolve()

    paths = ReportPaths(module_dir=module_dir, results_case_dir=results_case_dir)
    paths.plots_dir.mkdir(parents=True, exist_ok=True)

    kpis = _read_json(paths.kpis_json)

    products = _read_csv(paths.products_csv)
    components = _read_csv(paths.components_csv)
    production_lines = _read_csv(paths.production_lines_csv)
    line_products = _read_csv(paths.line_products_csv)

    production_plans = _read_csv(paths.production_plans_csv) if paths.production_plans_csv.exists() else pd.DataFrame()
    procurement_plans = _read_csv(paths.procurement_plans_csv) if paths.procurement_plans_csv.exists() else pd.DataFrame()
    inventory_levels = _read_csv(paths.inventory_levels_csv) if paths.inventory_levels_csv.exists() else pd.DataFrame()
    backorders = _read_csv(paths.backorders_csv) if paths.backorders_csv.exists() else pd.DataFrame()

    fig_kpi = _fig_kpi_table(kpis)
    fig_bo = _fig_backorders(backorders)
    fig_inv = _fig_inventory_products(inventory_levels, products)

    cap_df = _capacity_utilization_frame(production_plans, production_lines, line_products)
    fig_cap = _fig_capacity_heatmap(cap_df)

    fig_proc = _fig_procurement(procurement_plans, components)

    # Розподіл складу: на початок горизонту (period=1) та на кінець (period=T)
    if len(inventory_levels) > 0 and "period" in inventory_levels.columns:
        inventory_levels["period"] = pd.to_numeric(inventory_levels["period"], errors="coerce").fillna(1).astype(int)
        last_period = int(inventory_levels["period"].max())
    else:
        last_period = 1

    fig_storage_start = _fig_storage_distribution(
        products=products,
        components=components,
        inventory_levels=inventory_levels,
        period=1,
        title="Розподіл складу (обсяг): початок горизонту (t=1, initial_inventory)",
        use_initial_for_period_1=True,
    )

    fig_storage_end = _fig_storage_distribution(
        products=products,
        components=components,
        inventory_levels=inventory_levels,
        period=last_period,
        title=f"Розподіл складу (обсяг): кінець горизонту (t={last_period})",
        use_initial_for_period_1=True,
    )

    fig_storage_time = _fig_storage_over_time(
        products=products,
        components=components,
        inventory_levels=inventory_levels,
        top_n=20,
        use_initial_for_period_1=True,
    )

    fig_storage_steps = _fig_storage_treemap_by_period(
        products=products,
        components=components,
        inventory_levels=inventory_levels,
        top_n=25,
        use_initial_for_period_1=True,
    )

    storage_html = pio.to_html(
        make_subplots(
            rows=1,
            cols=2,
            specs=[[{"type": "treemap"}, {"type": "treemap"}]],
            subplot_titles=("Початок", "Кінець"),
        ).add_trace(fig_storage_start.data[0], row=1, col=1)
        .add_trace(fig_storage_end.data[0], row=1, col=2)
        .update_layout(height=750, margin=dict(l=10, r=10, t=60, b=10)),
        include_plotlyjs=False,
        full_html=False,
    )

    sections = {
        "KPI": pio.to_html(fig_kpi, include_plotlyjs=False, full_html=False),
        "Backorders": pio.to_html(fig_bo, include_plotlyjs=False, full_html=False),
        "Inventory": pio.to_html(fig_inv, include_plotlyjs=False, full_html=False),
        "Capacity heatmap": pio.to_html(fig_cap, include_plotlyjs=False, full_html=False),
        "Procurement": pio.to_html(fig_proc, include_plotlyjs=False, full_html=False),
        "Storage start/end": storage_html,
        "Storage over time": pio.to_html(fig_storage_time, include_plotlyjs=False, full_html=False),
        "Storage by step": pio.to_html(fig_storage_steps, include_plotlyjs=False, full_html=False),
    }

    title = f"Optimization Report: {results_case_dir.name}"
    html = _html_tabs(sections=sections, title=title)

    out_path = paths.plots_dir / "visual_report.html"
    out_path.write_text(html, encoding="utf-8")
    return out_path


def main() -> None:
    out = build_report()
    print(str(out))


if __name__ == "__main__":
    main()
