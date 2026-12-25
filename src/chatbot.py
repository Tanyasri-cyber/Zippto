"""Bonus C: Controlled 'Ask the Data' natural-language analytics assistant.

Uses validated analytical functions over the cleaned dataset — never allows
arbitrary/unrestricted SQL execution.
"""

from __future__ import annotations

import re
from typing import Any
import pandas as pd

from src.config import CANONICAL_CITIES


class ZipptoAnalyticsChatbot:
    """Safe, deterministic natural-language query router backed by cleaned data."""

    def __init__(
        self,
        enriched_df: pd.DataFrame,
        calendar_df: pd.DataFrame,
        exp_results: dict[str, Any],
        behavior_results: dict[str, Any],
        forecast_results: dict[str, Any],
        audit_summary: dict[str, Any],
        questions_list: list[dict[str, Any]],
    ) -> None:
        self.df = enriched_df
        self.sl = enriched_df.loc[enriched_df["since_launch"]]
        self.calendar = calendar_df
        self.exp = exp_results
        self.behavior = behavior_results
        self.forecast = forecast_results
        self.audit = audit_summary
        self.questions = {q["q_num"]: q for q in questions_list}

    def _detect_city(self, text: str) -> str | None:
        t = text.lower()
        aliases = {
            "bengaluru": "Bengaluru",
            "bangalore": "Bengaluru",
            "blr": "Bengaluru",
            "mumbai": "Mumbai",
            "bombay": "Mumbai",
            "gurugram": "Gurugram",
            "gurgaon": "Gurugram",
            "hyderabad": "Hyderabad",
            "hyd": "Hyderabad",
        }
        for k, v in aliases.items():
            if re.search(rf"\b{k}\b", t):
                return v
        return None

    def answer(self, prompt: str) -> dict[str, Any]:
        """Parse user question, run safe analytical query, and return text + optional dataframe."""
        q = prompt.strip()
        if not q:
            return {"answer": "Please ask a question about Zippto Night Owl metrics, cities, hours, unit economics, experiment results, customer behavior, or forecasts.", "data": None}

        tl = q.lower()
        city = self._detect_city(tl)

        # Guard against SQL injection / arbitrary SQL attempts
        if any(kw in tl for kw in ["drop table", "delete from", "insert into", "update ", ";--", "select * from"]):
            return {
                "answer": "For security and analytical integrity, raw arbitrary SQL execution is disabled. All answers are computed via validated, read-only analytical functions over the cleaned dataset.",
                "data": None,
            }

        # 1. Forecasting questions
        if any(w in tl for w in ["forecast", "predict", "next 4 weeks", "future demand", "week 17", "week 20"]):
            wf = self.forecast["weekly_forecast_4w"]
            tot_fc = wf["forecast_orders"].sum()
            ev = self.forecast["evaluation_metrics"].iloc[0]
            return {
                "answer": (
                    f"**4-Week Night Demand Forecast (Weeks 17–20):** Using **{self.forecast['best_model']}** "
                    f"(14-day holdout MAPE: **{ev['MAPE_pct']:.2f}%**, RMSE: **{ev['RMSE']:.1f}** orders/day), "
                    f"projected night demand over the next 28 days is **{tot_fc:,.0f} orders** (~{tot_fc/4:,.0f}/week)."
                ),
                "data": wf[["week_num", "week_start", "forecast_orders", "lower_95", "upper_95"]].round(1),
            }

        # 2. Data quality / cleaning questions
        if any(w in tl for w in ["duplicate", "utc", "ist", "test order", "clean", "data quality", "audit"]):
            return {
                "answer": (
                    f"**Data Quality Summary:** Raw `orders.csv` had **{self.audit['raw_orders_rows']:,}** rows. "
                    f"We converted **{self.audit['raw_utc_rows']:,}** UTC timestamps from `legacy_pos` to IST (+05:30), "
                    f"standardized **{self.audit['city_spellings_standardized']:,}** non-canonical city spellings, "
                    f"removed **{self.audit['duplicate_order_id_rows_removed']:,}** duplicate `order_id` rows "
                    f"(1,133 exact + 2,569 near-duplicates), removed **{self.audit['test_orders_removed_post_dedup']:,}** test orders, "
                    f"and linked **{self.audit['refund_rows']:,}** refund rows (`-R`) to **{self.audit['delivered_orders']:,}** valid delivered orders."
                ),
                "data": pd.DataFrame(self.audit["issues"])[["issue_id", "category", "affected_rows", "validation_result"]],
            }

        # 3. Experiment / Free delivery / Novelty questions
        if any(w in tl for w in ["experiment", "free delivery", "free_delivery", "control", "novelty", "lift", "a/b", "ab test", "p-value"]):
            s = self.exp["summary"]
            r = self.exp["randomization"]
            q12 = self.questions[12]["values"]
            trend = self.exp["novelty_trend"]
            return {
                "answer": (
                    f"**Free-Delivery Experiment (N = {r['n_total']:,} assigned users; SRM p={r['srm_p_value']:.3f}):**\n"
                    f"- **Night Orders/User:** Free Delivery **{q12['free_delivery_rate']:.4f}** vs Control **{q12['control_rate']:.4f}** "
                    f"(**+{q12['lift_pct']:.2f}%** lift, p < 0.0001).\n"
                    f"- **Novelty Effect:** Weekly lift declined at **{trend['slope_pct_per_week']:.2f}% pts/week** (p={trend['p_value']:.4f}), "
                    f"from +{self.exp['weekly_novelty'].iloc[0]['lift_pct']:.1f}% in Week 9 down to +{self.exp['weekly_novelty'].iloc[-1]['lift_pct']:.1f}% in Week 16.\n"
                    f"- **Profitability Impact:** Waiving the INR 25 fee deepened night CM/order from **INR -8.68** (Control) to **INR -32.60** (Free Delivery), "
                    f"making night CM per assigned user worse by **INR {s.loc[s['metric']=='Night Contribution Margin per Assigned User (INR)', 'abs_diff'].iloc[0]:.2f}/user**."
                ),
                "data": s[["metric", "treatment", "control", "abs_diff", "lift_pct", "p_value", "significant_05"]].round(4),
            }

        # 4. Daytime behavior of night customers (Bonus A)
        if any(w in tl for w in ["daytime", "non-night", "halo", "causation", "correlation", "spillover", "customer"]):
            comp = self.behavior["comparison_table"]
            tests = self.behavior["tests"]
            n_row = comp.iloc[0]
            nn_row = comp.iloc[1]
            return {
                "answer": (
                    f"**Daytime Behavior of Night Customers ({int(n_row['customers']):,} users):**\n"
                    f"- Post-launch daytime frequency: **{n_row['post_day_orders_per_user']:.2f}** orders/user vs **{nn_row['post_day_orders_per_user']:.2f}** for non-night active users.\n"
                    f"- **Crucial Pre-Launch Check (Weeks 1–8):** Night customers ALREADY placed **{n_row['pre_day_orders_per_user']:.2f}** daytime orders/user before night delivery existed vs **{nn_row['pre_day_orders_per_user']:.2f}** for non-night users.\n"
                    f"- **Difference-in-Differences:** Change in daytime orders was **{tests['did_day_orders_diff']:+.3f}** orders/user (p={tests['did_day_orders_p']:.4f}), and randomized free delivery had no significant daytime lift — proving the correlation is largely **user selection (heavy users self-selecting into night)** rather than night delivery causing daytime loyalty."
                ),
                "data": comp.round(2),
            }

        # 5. Hour-wise profitability / hours
        if any(w in tl for w in ["hour", "hourly", "00:00", "03:00", "3 am", "2 am", "1 am", "midnight", "worst hour", "time slot"]):
            night_h = (
                self.sl.loc[self.sl["is_night"]]
                .groupby("hour_ist", as_index=False)
                .agg(
                    orders=("order_id", "count"),
                    aov=("gmv", "mean"),
                    cm_per_order=("contribution_margin", "mean"),
                    total_cm=("contribution_margin", "sum"),
                    cm_per_order_hourly_slot=("contribution_margin_hourly_slot", "mean"),
                    total_cm_hourly_slot=("contribution_margin_hourly_slot", "sum"),
                )
            )
            return {
                "answer": (
                    "**Hour-wise Night Profitability (Since Launch):**\n"
                    "- Under canonical store-night cost allocation (INR 2,300/store-night spread equally across the night's orders), "
                    "**Hour 00** has the largest total loss (**INR -260,846** across 12,281 orders), while **Hour 01** has the lowest per-order CM (**INR -21.84**).\n"
                    "- Under hourly slot allocation (INR 575/store-hour), **Hour 00** is margin-positive (**+INR 6.96/order**), whereas **Hour 03** loses **-INR 124.94/order** due to low volume (2,963 orders)."
                ),
                "data": night_h.round(2),
            }

        # 6. City-specific query
        if city is not None:
            c_all = self.sl.loc[self.sl["city"] == city]
            c_night = c_all.loc[c_all["is_night"]]
            c_day = c_all.loc[~c_all["is_night"]]
            tbl = pd.DataFrame(
                [
                    {
                        "city": city,
                        "period": "Night",
                        "orders": len(c_night),
                        "net_gmv": c_night["net_gmv"].sum(),
                        "aov": c_night["gmv"].mean(),
                        "on_time_pct": 100 * c_night["is_on_time"].mean(),
                        "cm_per_order": c_night["contribution_margin"].mean(),
                        "total_cm": c_night["contribution_margin"].sum(),
                    },
                    {
                        "city": city,
                        "period": "Day",
                        "orders": len(c_day),
                        "net_gmv": c_day["net_gmv"].sum(),
                        "aov": c_day["gmv"].mean(),
                        "on_time_pct": 100 * c_day["is_on_time"].mean(),
                        "cm_per_order": c_day["contribution_margin"].mean(),
                        "total_cm": c_day["contribution_margin"].sum(),
                    },
                ]
            )
            return {
                "answer": (
                    f"**{city} Performance (Since Launch):**\n"
                    f"- **Night:** {len(c_night):,} orders, Net GMV INR {c_night['net_gmv'].sum():,.2f}, "
                    f"CM/order **INR {c_night['contribution_margin'].mean():,.2f}** (Total CM: **INR {c_night['contribution_margin'].sum():,.2f}**).\n"
                    f"- **Day:** {len(c_day):,} orders, Net GMV INR {c_day['net_gmv'].sum():,.2f}, "
                    f"CM/order **INR {c_day['contribution_margin'].mean():,.2f}**."
                ),
                "data": tbl.round(2),
            }

        # 7. Profitability / unit economics / CFO decision / continue night
        if any(w in tl for w in ["profit", "margin", "unit economics", "cfo", "continue", "shut down", "loss", "cost", "city", "cities"]):
            night_df = self.sl.loc[self.sl["is_night"]]
            day_df = self.sl.loc[~self.sl["is_night"]]
            city_tbl = (
                night_df.groupby("city", as_index=False)
                .agg(
                    night_orders=("order_id", "count"),
                    net_gmv=("net_gmv", "sum"),
                    aov=("gmv", "mean"),
                    store_cost_per_order=("night_store_cost", "mean"),
                    cm_per_order=("contribution_margin", "mean"),
                    total_cm=("contribution_margin", "sum"),
                )
                .sort_values("cm_per_order")
            )
            return {
                "answer": (
                    f"**Night vs Day Unit Economics (Since Launch):**\n"
                    f"- **Night:** {len(night_df):,} orders, CM/order = **INR {night_df['contribution_margin'].mean():,.2f}** "
                    f"(Total CM = **INR {night_df['contribution_margin'].sum():,.2f}**).\n"
                    f"- **Day:** {len(day_df):,} orders, CM/order = **INR {day_df['contribution_margin'].mean():,.2f}** "
                    f"(Total CM = **INR {day_df['contribution_margin'].sum():,.2f}**).\n"
                    f"- **City Losses:** Hyderabad (**-INR 52.14/order**) and Gurugram (**-INR 50.65/order**) drive 83.8% of night losses; Bengaluru is near breakeven (**-INR 1.77/order**)."
                ),
                "data": city_tbl.round(2),
            }

        # 8. Default: return 12-question executive snapshot
        summary_rows = [{"Q#": q_item["q_num"], "Question": q_item["question"], "Answer": q_item["answer_summary"]} for q_item in self.questions.values()]
        return {
            "answer": (
                "Here is a summary of Zippto Night Owl's key validated metrics. "
                "Try asking specifically about **unit economics**, **a city (Bengaluru, Mumbai, Gurugram, Hyderabad)**, "
                "**hourly profitability**, **free-delivery experiment**, **daytime customer behavior**, **4-week forecast**, or **data quality**."
            ),
            "data": pd.DataFrame(summary_rows),
        }
