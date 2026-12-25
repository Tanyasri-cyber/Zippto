"""Bonus B: Four-week night demand forecasting with time-based holdout evaluation."""

from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.holtwinters import ExponentialSmoothing


def _compute_metrics(actual: np.ndarray, pred: np.ndarray, lower: np.ndarray, upper: np.ndarray) -> dict[str, float]:
    err = actual - pred
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err**2)))
    mape = float(np.mean(np.abs(err) / np.maximum(actual, 1e-9)) * 100.0)
    smape = float(np.mean(2.0 * np.abs(err) / (np.abs(actual) + np.abs(pred) + 1e-9)) * 100.0)
    coverage_95 = float(np.mean((actual >= lower) & (actual <= upper)) * 100.0)
    return {
        "MAE": mae,
        "RMSE": rmse,
        "MAPE_pct": mape,
        "sMAPE_pct": smape,
        "PI95_coverage_pct": coverage_95,
    }


def _fit_ols_trend_dow(train_df: pd.DataFrame, horizon_dates: pd.DatetimeIndex, start_date: pd.Timestamp) -> pd.DataFrame:
    """Fit OLS with linear time trend + day-of-week seasonality and compute prediction intervals."""
    def _design(dates: pd.Series | pd.DatetimeIndex) -> pd.DataFrame:
        t = (pd.to_datetime(dates) - start_date).dt.days if isinstance(dates, pd.Series) else (dates - start_date).days
        dow = pd.to_datetime(dates).dt.day_of_week if isinstance(dates, pd.Series) else dates.day_of_week
        X = pd.DataFrame({"const": 1.0, "t": np.asarray(t, dtype=float)})
        for d in range(1, 7):
            X[f"dow_{d}"] = (np.asarray(dow) == d).astype(float)
        return X

    X_train = _design(train_df["order_date_ist"])
    y_train = train_df["night_orders"].to_numpy(dtype=float)
    model = sm.OLS(y_train, X_train.to_numpy()).fit()

    X_fut = _design(horizon_dates)
    pred_res = model.get_prediction(X_fut.to_numpy())
    sf95 = pred_res.summary_frame(alpha=0.05)
    sf80 = pred_res.summary_frame(alpha=0.20)
    return pd.DataFrame(
        {
            "order_date_ist": horizon_dates,
            "forecast": np.maximum(sf95["mean"].to_numpy(), 0.0),
            "lower_80": np.maximum(sf80["obs_ci_lower"].to_numpy(), 0.0),
            "upper_80": np.maximum(sf80["obs_ci_upper"].to_numpy(), 0.0),
            "lower_95": np.maximum(sf95["obs_ci_lower"].to_numpy(), 0.0),
            "upper_95": np.maximum(sf95["obs_ci_upper"].to_numpy(), 0.0),
        }
    )


def _fit_holt_winters(train_df: pd.DataFrame, horizon_dates: pd.DatetimeIndex) -> pd.DataFrame:
    """Fit additive Holt-Winters with 7-day seasonal period and simulation intervals."""
    y = train_df["night_orders"].to_numpy(dtype=float)
    hw = ExponentialSmoothing(
        y,
        trend="add",
        damped_trend=True,
        seasonal="add",
        seasonal_periods=7,
    ).fit(optimized=True)
    fc = hw.forecast(len(horizon_dates))
    resid_std = float(np.std(hw.resid, ddof=1))
    # Approximate multi-step PI growth under additive errors
    steps = np.arange(1, len(horizon_dates) + 1)
    se = resid_std * np.sqrt(1.0 + 0.03 * (steps - 1))
    return pd.DataFrame(
        {
            "order_date_ist": horizon_dates,
            "forecast": np.maximum(fc, 0.0),
            "lower_80": np.maximum(fc - 1.2816 * se, 0.0),
            "upper_80": np.maximum(fc + 1.2816 * se, 0.0),
            "lower_95": np.maximum(fc - 1.96 * se, 0.0),
            "upper_95": np.maximum(fc + 1.96 * se, 0.0),
        }
    )


def run_night_demand_forecast(enriched_df: pd.DataFrame, holdout_days: int = 14) -> dict[str, Any]:
    """Evaluate holdout performance and generate 4-week (28-day) night demand forecast."""
    night = enriched_df.loc[enriched_df["since_launch"] & enriched_df["is_night"]].copy()
    daily = (
        night.groupby("order_date_ist", as_index=False)
        .agg(night_orders=("order_id", "count"), night_gmv=("gmv", "sum"))
        .sort_values("order_date_ist")
        .reset_index(drop=True)
    )
    daily["day_of_week"] = daily["order_date_ist"].dt.day_name()
    daily["week_num"] = ((daily["order_date_ist"] - daily["order_date_ist"].min()).dt.days // 7) + 9

    start_date = daily["order_date_ist"].min()
    train = daily.iloc[:-holdout_days].copy()
    test = daily.iloc[-holdout_days:].copy()
    test_dates = pd.DatetimeIndex(test["order_date_ist"])

    ols_test = _fit_ols_trend_dow(train, test_dates, start_date)
    hw_test = _fit_holt_winters(train, test_dates)

    # Seasonal naive benchmark (same day last week)
    naive_pred = train["night_orders"].iloc[-7:].to_numpy(dtype=float)
    naive_fc = np.tile(naive_pred, int(np.ceil(holdout_days / 7)))[:holdout_days]
    naive_resid_std = float(np.std(train["night_orders"].diff(7).dropna(), ddof=1))

    y_test = test["night_orders"].to_numpy(dtype=float)
    eval_rows = []
    for name, pred_df in [("OLS Trend + DOW", ols_test), ("Damped Holt-Winters (7d)", hw_test)]:
        m = _compute_metrics(y_test, pred_df["forecast"].to_numpy(), pred_df["lower_95"].to_numpy(), pred_df["upper_95"].to_numpy())
        m["model"] = name
        eval_rows.append(m)
    naive_m = _compute_metrics(
        y_test,
        naive_fc,
        naive_fc - 1.96 * naive_resid_std,
        naive_fc + 1.96 * naive_resid_std,
    )
    naive_m["model"] = "Seasonal Naive (t-7d)"
    eval_rows.append(naive_m)
    eval_df = pd.DataFrame(eval_rows).sort_values("RMSE")

    best_model_name = str(eval_df.iloc[0]["model"])

    # Fit on full 56-day history to forecast next 28 days (Weeks 17-20)
    last_date = daily["order_date_ist"].max()
    future_dates = pd.date_range(last_date + pd.Timedelta(days=1), periods=28, freq="D")

    fc_ols = _fit_ols_trend_dow(daily, future_dates, start_date)
    fc_hw = _fit_holt_winters(daily, future_dates)
    fc_best = fc_hw.copy() if "Holt-Winters" in best_model_name else fc_ols.copy()
    fc_best["model"] = best_model_name
    fc_best["week_num"] = ((fc_best["order_date_ist"] - start_date).dt.days // 7) + 9
    fc_best["day_of_week"] = fc_best["order_date_ist"].dt.day_name()

    # Weekly aggregated forecast (sum of daily point forecasts; analytical variance sum for intervals)
    weekly_hist = (
        daily.groupby("week_num", as_index=False)
        .agg(
            week_start=("order_date_ist", "min"),
            actual_orders=("night_orders", "sum"),
        )
    )
    # Approximate weekly 95% interval via sqrt(sum of daily half-widths^2) assuming approx independent daily innovations
    fc_best["half_95"] = (fc_best["upper_95"] - fc_best["forecast"])
    fc_best["half_80"] = (fc_best["upper_80"] - fc_best["forecast"])
    weekly_fc = (
        fc_best.groupby("week_num", as_index=False)
        .agg(
            week_start=("order_date_ist", "min"),
            forecast_orders=("forecast", "sum"),
            half_95_sum_sq=("half_95", lambda x: float(np.sqrt(np.sum(np.square(x))))),
            half_80_sum_sq=("half_80", lambda x: float(np.sqrt(np.sum(np.square(x))))),
        )
    )
    weekly_fc["lower_95"] = np.maximum(weekly_fc["forecast_orders"] - weekly_fc["half_95_sum_sq"], 0.0)
    weekly_fc["upper_95"] = weekly_fc["forecast_orders"] + weekly_fc["half_95_sum_sq"]
    weekly_fc["lower_80"] = np.maximum(weekly_fc["forecast_orders"] - weekly_fc["half_80_sum_sq"], 0.0)
    weekly_fc["upper_80"] = weekly_fc["forecast_orders"] + weekly_fc["half_80_sum_sq"]

    # Day-of-week seasonality summary
    dow_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    dow_summary = (
        daily.groupby("day_of_week", as_index=False)["night_orders"]
        .mean()
        .assign(day_of_week=lambda d: pd.Categorical(d["day_of_week"], categories=dow_order, ordered=True))
        .sort_values("day_of_week")
    )

    return {
        "daily_history": daily,
        "holdout_actual": test,
        "holdout_ols": ols_test,
        "holdout_hw": hw_test,
        "evaluation_metrics": eval_df,
        "best_model": best_model_name,
        "daily_forecast_28d": fc_best,
        "weekly_history": weekly_hist,
        "weekly_forecast_4w": weekly_fc,
        "dow_seasonality": dow_summary,
    }
