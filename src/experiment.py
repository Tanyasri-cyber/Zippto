"""Experiment analysis for Zippto Night Owl free-delivery A/B test.

Respects user-level randomization (42,000 assigned customers):
- User-level denominators and tests for conversion, orders/user, repeat rate, CM/user.
- Cluster-robust standard errors (clustered by customer_id) for order-level metrics
  (AOV, CM/order) so multiple orders from the same user are never treated as independent.
"""

from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
import statsmodels.formula.api as smf


def _two_prop_test(k_t: int, n_t: int, k_c: int, n_c: int) -> dict[str, float]:
    p_t = k_t / n_t
    p_c = k_c / n_c
    diff = p_t - p_c
    p_pool = (k_t + k_c) / (n_t + n_c)
    se_pool = np.sqrt(p_pool * (1 - p_pool) * (1 / n_t + 1 / n_c))
    z_stat = diff / se_pool if se_pool > 0 else 0.0
    p_val = float(2 * (1 - stats.norm.cdf(abs(z_stat))))

    se_unpooled = np.sqrt(p_t * (1 - p_t) / n_t + p_c * (1 - p_c) / n_c)
    ci_low = diff - 1.96 * se_unpooled
    ci_high = diff + 1.96 * se_unpooled
    lift_pct = (diff / p_c * 100.0) if p_c != 0 else np.nan
    return {
        "treatment": float(p_t),
        "control": float(p_c),
        "abs_diff": float(diff),
        "lift_pct": float(lift_pct),
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
        "p_value": p_val,
        "test": "Two-proportion z-test",
    }


def _welch_mean_test(x_t: np.ndarray, x_c: np.ndarray) -> dict[str, float]:
    m_t = float(np.mean(x_t))
    m_c = float(np.mean(x_c))
    diff = m_t - m_c
    v_t = float(np.var(x_t, ddof=1))
    v_c = float(np.var(x_c, ddof=1))
    se = np.sqrt(v_t / len(x_t) + v_c / len(x_c))
    t_stat, p_val = stats.ttest_ind(x_t, x_c, equal_var=False)
    df_welch = (v_t / len(x_t) + v_c / len(x_c)) ** 2 / (
        (v_t / len(x_t)) ** 2 / (len(x_t) - 1) + (v_c / len(x_c)) ** 2 / (len(x_c) - 1)
    )
    t_crit = stats.t.ppf(0.975, df=df_welch)
    ci_low = diff - t_crit * se
    ci_high = diff + t_crit * se
    lift_pct = (diff / abs(m_c) * 100.0) if m_c != 0 else np.nan
    return {
        "treatment": m_t,
        "control": m_c,
        "abs_diff": diff,
        "lift_pct": float(lift_pct),
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
        "p_value": float(p_val),
        "test": "Welch t-test (user-level)",
    }


def _cluster_ols_test(df_orders: pd.DataFrame, col: str) -> dict[str, float]:
    """Estimate treatment vs control difference on order-level metric with SE clustered by customer_id."""
    sub = df_orders[["customer_id", "experiment_group", col]].dropna().copy()
    sub["is_treat"] = (sub["experiment_group"] == "free_delivery").astype(float)
    model = smf.ols(f"{col} ~ is_treat", data=sub).fit(
        cov_type="cluster", cov_kwds={"groups": sub["customer_id"]}
    )
    m_c = float(model.params["Intercept"])
    diff = float(model.params["is_treat"])
    m_t = m_c + diff
    se = float(model.bse["is_treat"])
    p_val = float(model.pvalues["is_treat"])
    ci_low = diff - 1.96 * se
    ci_high = diff + 1.96 * se
    lift_pct = (diff / abs(m_c) * 100.0) if m_c != 0 else np.nan
    return {
        "treatment": m_t,
        "control": m_c,
        "abs_diff": diff,
        "lift_pct": float(lift_pct),
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
        "p_value": p_val,
        "test": "Cluster-robust OLS (customer_id)",
    }


def validate_randomization(
    customers_df: pd.DataFrame,
    exp_df: pd.DataFrame,
    enriched_df: pd.DataFrame,
) -> dict[str, Any]:
    """Validate SRM, city balance, and pre-experiment (Weeks 1-8) balance."""
    users = customers_df.merge(exp_df, on="customer_id", how="inner")
    grp_counts = users["experiment_group"].value_counts()
    n_treat = int(grp_counts.get("free_delivery", 0))
    n_ctrl = int(grp_counts.get("control", 0))
    n_total = n_treat + n_ctrl

    # 1. Sample Ratio Mismatch (50/50 expected)
    srm_stat, srm_p = stats.chisquare([n_treat, n_ctrl], f_exp=[n_total / 2, n_total / 2])

    # 2. City distribution chi-square
    city_ct = pd.crosstab(users["city"], users["experiment_group"])
    city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

    # 3. Pre-experiment (Weeks 1-8) customer-level activity balance
    pre = enriched_df.loc[~enriched_df["since_launch"]]
    pre_user = (
        pre.groupby("customer_id", as_index=False)
        .agg(
            pre_orders=("order_id", "count"),
            pre_gmv=("gmv", "sum"),
            pre_cm=("contribution_margin", "sum"),
            pre_on_time=("is_on_time", "mean"),
        )
    )
    users_pre = users.merge(pre_user, on="customer_id", how="left").fillna(
        {"pre_orders": 0, "pre_gmv": 0.0, "pre_cm": 0.0}
    )
    users_pre["pre_active"] = (users_pre["pre_orders"] > 0).astype(int)

    t_mask = users_pre["experiment_group"] == "free_delivery"
    pre_balance_rows = []
    for metric, label in [
        ("pre_active", "Pre-experiment active user rate"),
        ("pre_orders", "Pre-experiment orders per user"),
        ("pre_gmv", "Pre-experiment GMV per user (INR)"),
        ("pre_cm", "Pre-experiment CM per user (INR)"),
    ]:
        res = _welch_mean_test(
            users_pre.loc[t_mask, metric].to_numpy(dtype=float),
            users_pre.loc[~t_mask, metric].to_numpy(dtype=float),
        )
        res["metric"] = label
        pre_balance_rows.append(res)

    # Pre-experiment AOV among active users (clustered)
    pre_aov_res = _cluster_ols_test(pre, "gmv")
    pre_aov_res["metric"] = "Pre-experiment AOV (INR)"
    pre_balance_rows.append(pre_aov_res)

    return {
        "n_treatment": n_treat,
        "n_control": n_ctrl,
        "n_total": n_total,
        "treatment_share": n_treat / n_total,
        "srm_chi2": float(srm_stat),
        "srm_p_value": float(srm_p),
        "city_table": city_ct,
        "city_chi2": float(city_chi2),
        "city_p_value": float(city_p),
        "pre_balance": pd.DataFrame(pre_balance_rows),
    }


def run_experiment_analysis(
    customers_df: pd.DataFrame,
    exp_df: pd.DataFrame,
    enriched_df: pd.DataFrame,
) -> dict[str, Any]:
    """Run full statistical experiment evaluation and weekly novelty analysis."""
    rand_val = validate_randomization(customers_df, exp_df, enriched_df)

    users = customers_df.merge(exp_df, on="customer_id", how="inner")
    sl = enriched_df.loc[enriched_df["since_launch"]].copy()
    sl_night = sl.loc[sl["is_night"]].copy()
    sl_day = sl.loc[~sl["is_night"]].copy()

    # User-level aggregation since launch
    u_night = (
        sl_night.groupby("customer_id", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_cm=("contribution_margin", "sum"),
            night_cm_ref_adj=("contribution_margin_refund_adj", "sum"),
        )
    )
    u_day = (
        sl_day.groupby("customer_id", as_index=False)
        .agg(
            day_orders=("order_id", "count"),
            day_gmv=("gmv", "sum"),
            day_cm=("contribution_margin", "sum"),
        )
    )
    u = users.merge(u_night, on="customer_id", how="left").merge(u_day, on="customer_id", how="left")
    for col in ["night_orders", "night_gmv", "night_cm", "night_cm_ref_adj", "day_orders", "day_gmv", "day_cm"]:
        u[col] = u[col].fillna(0.0)

    u["night_converted"] = (u["night_orders"] >= 1).astype(int)
    u["night_repeat_assigned"] = (u["night_orders"] >= 2).astype(int)
    u["total_orders"] = u["night_orders"] + u["day_orders"]
    u["total_cm"] = u["night_cm"] + u["day_cm"]

    t_u = u.loc[u["experiment_group"] == "free_delivery"]
    c_u = u.loc[u["experiment_group"] == "control"]
    t_buyers = t_u.loc[t_u["night_orders"] >= 1]
    c_buyers = c_u.loc[c_u["night_orders"] >= 1]

    metrics = []

    def add_metric(name: str, res: dict[str, float], unit: str, denominator: str) -> None:
        res["metric"] = name
        res["unit"] = unit
        res["denominator"] = denominator
        res["significant_05"] = bool(res["p_value"] < 0.05)
        metrics.append(res)

    add_metric(
        "Night Conversion Rate",
        _two_prop_test(int(t_u["night_converted"].sum()), len(t_u), int(c_u["night_converted"].sum()), len(c_u)),
        "proportion",
        "All assigned users",
    )
    add_metric(
        "Night Orders per Assigned User",
        _welch_mean_test(t_u["night_orders"].to_numpy(), c_u["night_orders"].to_numpy()),
        "orders/user",
        "All assigned users",
    )
    add_metric(
        "Night Order Frequency (Buyers)",
        _welch_mean_test(t_buyers["night_orders"].to_numpy(), c_buyers["night_orders"].to_numpy()),
        "orders/buyer",
        "Night buyers (>=1 order)",
    )
    add_metric(
        "Night Repeat Rate (Among Buyers)",
        _two_prop_test(int(t_buyers["night_repeat_assigned"].sum()), len(t_buyers), int(c_buyers["night_repeat_assigned"].sum()), len(c_buyers)),
        "proportion",
        "Night buyers (>=1 order)",
    )
    add_metric(
        "Night Repeat Rate (All Assigned)",
        _two_prop_test(int(t_u["night_repeat_assigned"].sum()), len(t_u), int(c_u["night_repeat_assigned"].sum()), len(c_u)),
        "proportion",
        "All assigned users",
    )
    add_metric(
        "Night AOV (INR)",
        _cluster_ols_test(sl_night, "gmv"),
        "INR/order",
        "Night orders (clustered by user)",
    )
    add_metric(
        "Night Contribution Margin per Order (INR)",
        _cluster_ols_test(sl_night, "contribution_margin"),
        "INR/order",
        "Night orders (clustered by user)",
    )
    add_metric(
        "Night Contribution Margin per Assigned User (INR)",
        _welch_mean_test(t_u["night_cm"].to_numpy(), c_u["night_cm"].to_numpy()),
        "INR/user",
        "All assigned users",
    )
    add_metric(
        "Day Orders per Assigned User (Post-Launch)",
        _welch_mean_test(t_u["day_orders"].to_numpy(), c_u["day_orders"].to_numpy()),
        "orders/user",
        "All assigned users",
    )
    add_metric(
        "Day CM per Assigned User (Post-Launch, INR)",
        _welch_mean_test(t_u["day_cm"].to_numpy(), c_u["day_cm"].to_numpy()),
        "INR/user",
        "All assigned users",
    )
    add_metric(
        "Total Orders per Assigned User (Post-Launch)",
        _welch_mean_test(t_u["total_orders"].to_numpy(), c_u["total_orders"].to_numpy()),
        "orders/user",
        "All assigned users",
    )
    add_metric(
        "Total Contribution Margin per Assigned User (INR)",
        _welch_mean_test(t_u["total_cm"].to_numpy(), c_u["total_cm"].to_numpy()),
        "INR/user",
        "All assigned users",
    )

    summary_df = pd.DataFrame(metrics)

    # Weekly Novelty Effect Analysis (Weeks 9 to 16)
    weekly_rows = []
    n_t = len(t_u)
    n_c = len(c_u)
    for wk in range(9, 17):
        wk_night = sl_night.loc[sl_night["week_num"] == wk]
        wk_user_counts = wk_night.groupby("customer_id")["order_id"].count()
        u_wk = users[["customer_id", "experiment_group"]].copy()
        u_wk["wk_orders"] = u_wk["customer_id"].map(wk_user_counts).fillna(0.0)
        u_wk["wk_conv"] = (u_wk["wk_orders"] >= 1).astype(int)
        t_w = u_wk.loc[u_wk["experiment_group"] == "free_delivery"]
        c_w = u_wk.loc[u_wk["experiment_group"] == "control"]

        ord_res = _welch_mean_test(t_w["wk_orders"].to_numpy(), c_w["wk_orders"].to_numpy())
        conv_res = _two_prop_test(int(t_w["wk_conv"].sum()), n_t, int(c_w["wk_conv"].sum()), n_c)

        wk_cm_t = float(wk_night.loc[wk_night["experiment_group"] == "free_delivery", "contribution_margin"].sum()) / n_t
        wk_cm_c = float(wk_night.loc[wk_night["experiment_group"] == "control", "contribution_margin"].sum()) / n_c

        weekly_rows.append(
            {
                "week_num": wk,
                "treatment_orders": int(t_w["wk_orders"].sum()),
                "control_orders": int(c_w["wk_orders"].sum()),
                "treatment_orders_per_user": ord_res["treatment"],
                "control_orders_per_user": ord_res["control"],
                "abs_lift_orders_per_user": ord_res["abs_diff"],
                "lift_pct": ord_res["lift_pct"],
                "ci_low": ord_res["ci_low"],
                "ci_high": ord_res["ci_high"],
                "p_value": ord_res["p_value"],
                "treatment_conv": conv_res["treatment"],
                "control_conv": conv_res["control"],
                "conv_lift_pct": conv_res["lift_pct"],
                "treatment_cm_per_user": wk_cm_t,
                "control_cm_per_user": wk_cm_c,
            }
        )
    weekly_df = pd.DataFrame(weekly_rows)

    # Trend test of weekly lift % over weeks 9..16
    slope, intercept, r_val, trend_p, std_err = stats.linregress(weekly_df["week_num"], weekly_df["lift_pct"])

    # City-level experiment breakdown
    city_rows = []
    for city, c_users in users.groupby("city"):
        c_ids = set(c_users["customer_id"])
        sub_u = u.loc[u["customer_id"].isin(c_ids)]
        sub_t = sub_u.loc[sub_u["experiment_group"] == "free_delivery"]
        sub_c = sub_u.loc[sub_u["experiment_group"] == "control"]
        ord_r = _welch_mean_test(sub_t["night_orders"].to_numpy(), sub_c["night_orders"].to_numpy())
        cm_r = _welch_mean_test(sub_t["night_cm"].to_numpy(), sub_c["night_cm"].to_numpy())
        city_rows.append(
            {
                "city": city,
                "n_treatment": len(sub_t),
                "n_control": len(sub_c),
                "t_orders_per_user": ord_r["treatment"],
                "c_orders_per_user": ord_r["control"],
                "orders_lift_pct": ord_r["lift_pct"],
                "orders_p_value": ord_r["p_value"],
                "t_cm_per_user": cm_r["treatment"],
                "c_cm_per_user": cm_r["control"],
                "cm_diff_per_user": cm_r["abs_diff"],
            }
        )
    city_exp_df = pd.DataFrame(city_rows)

    return {
        "randomization": rand_val,
        "summary": summary_df,
        "weekly_novelty": weekly_df,
        "novelty_trend": {
            "slope_pct_per_week": float(slope),
            "r_squared": float(r_val**2),
            "p_value": float(trend_p),
        },
        "city_breakdown": city_exp_df,
        "user_level_table": u,
    }
