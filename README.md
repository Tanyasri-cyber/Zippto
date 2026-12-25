# Zippto Night Owl Business Analytics — Round 2

Complete end-to-end analytics solution evaluating Zippto's midnight-to-4 AM (`00:00–04:00 IST`) quick-commerce delivery expansion across 16 weeks (340,249 raw rows -> 316,981 cleaned delivered orders) and 42,000 experiment users.

---

## Executive Decision Summary

**Recommendation:** **Do NOT continue midnight–4 AM unchanged.** Pivot immediately to a **restructured Night Owl model**:
1. **Terminate Free Delivery immediately:** Free delivery lifted night orders/user by `+14.85%` overall (`p < 0.0001`), but suffered **100% novelty decay** (`+36.57%` in Week 9 down to `-0.03%`, `p = 0.994` in Week 16) while deepening per-order losses by `-INR 24.60/order` (`-INR 19.17/assigned user`).
2. **Exit or consolidate Hyderabad (`-INR 52.14/order`) and Gurugram (`-INR 50.65/order`):** These two cities generate **83.8%** of total night losses (`-INR 529,276` of `-INR 631,513`), whereas **Bengaluru (`+INR 10.58/order`)** and **Mumbai (`+INR 4.31/order`)** are already **margin-positive in the Control group** (paying the `INR 25` delivery fee).
3. **Trim operating hours to `00:00–02:00 IST`:** `00:00–02:00` captures **71.8%** of night demand (`21,077 / 29,343`), with Hour 00 margin-positive under hourly-slot fixed-cost allocation (`+INR 6.90/order`), while `02:00–04:00` incurs severe idle fixed-cost burn.

---

## Repository Structure

```text
zippto/
├── data/
│   ├── raw/                  # Original immutable dataset & zip archive
│   └── processed/            # Cleaned parquets, store-night calendar, audit JSON, summary CSVs
├── notebooks/                # Executed Jupyter notebooks (EDA/cleaning, unit economics, experiment/bonus)
├── sql/
│   ├── schema.sql            # PostgreSQL DDL, views, and indexes
│   └── business_questions.sql# Exact PostgreSQL queries for Q1–Q12
├── src/
│   ├── config.py             # Paths, constants, cost sheet loaders
│   ├── ingestion.py          # Raw dataset ingestion
│   ├── cleaning.py           # Reproducible cleaning pipeline & 9-dimension audit
│   ├── unit_economics.py     # Revenue/cost/CM calculations & store-night calendar
│   ├── experiment.py         # Randomization checks, user-level & clustered inference, novelty decay
│   ├── customer_behavior.py  # Bonus A: Daytime behavior (DiD & selection vs causation)
│   ├── forecasting.py        # Bonus B: 4-week night demand forecasting & holdout evaluation
│   ├── chatbot.py            # Bonus C: Controlled 'Ask the Data' natural-language assistant
│   ├── questions.py          # Python calculation of all 12 business questions
│   ├── db.py                 # PostgreSQL bulk loader & SQL query runner
│   ├── verify_postgres.py    # Automated PostgreSQL 17 vs Python parity validator
│   ├── reports_gen.py        # High-DPI charts & 6 PDF deliverables (incl. 1-page CFO Memo)
│   └── pipeline.py           # Full pipeline orchestrator
├── dashboard/
│   ├── app.py                # Streamlit multi-page entrypoint
│   ├── data_loader.py        # Shared filters, dynamic KPI engine, caching
│   └── pages/                # 7 interactive Plotly pages (6 mandatory + Forecast/Chatbot)
├── reports/                  # Generated PDF reports, CFO Memo, and figures/
├── tests/                    # Automated pytest verification suite
├── requirements.txt
├── .env.example
├── .gitignore
└── LICENSE
```

---

## Setup & Execution Instructions

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the Full Analytics Pipeline
Executes ingestion, data cleaning & audit, unit economics, experiment evaluation, all 12 business questions, and bonus forecasting/customer behavior modules:
```bash
python -m src.pipeline
```

### 3. PostgreSQL Setup & SQL Validation
Configure `.env` from `.env.example` (pointing to your PostgreSQL instance with database `zippto_night_owl`), then load the schema and validate all 12 SQL queries against Python:
```bash
python -m src.verify_postgres
```
*(Or execute `sql/schema.sql` and `sql/business_questions.sql` directly in `psql`.)*

### 4. Generate PDF Reports & CFO Memo
```bash
python -m src.reports_gen
```
Outputs in `reports/`:
- `cfo_memo.pdf` (1-page executive memo)
- `zippto_complete_business_analysis.pdf`
- `data_quality_audit_report.pdf`
- `unit_economics_report.pdf`
- `experiment_analysis_report.pdf`
- `ai_judgment_report.pdf`

### 5. Launch Interactive Streamlit Dashboard
```bash
streamlit run dashboard/app.py
```

### 6. Run Automated Tests
```bash
pytest -v
```
