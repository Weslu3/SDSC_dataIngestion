"""
run_holt_forecast.py

Holt's Linear (Double Exponential Smoothing) — Production Forecast Generator.
Fits Holt's Linear per in-scope program + college-wide aggregate using SSE-optimized
alpha and beta parameters over AY 2022-23 through AY 2025-26 (8 semesters).
Generates only AY 2026-2027 and writes gold.pred_holt_forecast.

Adapted and standardized from pred_holt_baseline.py / holt_linear_forecaster.py.

Usage:
    python scripts/03_predictive/run_holt_forecast.py
"""

import os
import sys
import logging
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
from scipy.optimize import minimize
import psycopg2
import psycopg2.extras

PARENT_DIR = str(Path(__file__).resolve().parent.parent)
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

try:
    from db_utils import get_connection
except ImportError:
    from dotenv import load_dotenv
    load_dotenv()

    def get_connection():
        required = ["SUPABASE_DB_HOST", "SUPABASE_DB_USER", "SUPABASE_DB_PASSWORD"]
        missing = [v for v in required if not os.getenv(v)]
        if missing:
            raise ValueError(f"Missing required environment variables: {', '.join(missing)}")
        return psycopg2.connect(
            host=os.getenv("SUPABASE_DB_HOST"),
            port=int(os.getenv("SUPABASE_DB_PORT", "5432")),
            dbname=os.getenv("SUPABASE_DB_NAME", "postgres"),
            user=os.getenv("SUPABASE_DB_USER"),
            password=os.getenv("SUPABASE_DB_PASSWORD"),
            options="-c search_path=public,bronze,silver,gold,archive,meta",
            sslmode="require",
        )

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger(__name__)

EXPECTED_PERIODS = 8
LAST_TRAIN_AY = "2025-2026"
ANNUAL_OFFSET_PAIRS = [(1, 1, 2)]
OPTIMIZER_STARTS = [0.2, 0.5, 0.8]


# ──────────────────────────────────────────────────────────────
# HOLT'S EQUATIONS
# ──────────────────────────────────────────────────────────────

def holt_fit(series, alpha, beta):
    n = len(series)
    L = [0.0] * n
    T = [0.0] * n
    fitted = [0.0] * n

    L[0] = series[0]
    T[0] = series[1] - series[0] if n > 1 else 0.0
    fitted[0] = L[0]

    for t in range(1, n):
        L[t] = alpha * series[t] + (1 - alpha) * (L[t - 1] + T[t - 1])
        T[t] = beta * (L[t] - L[t - 1]) + (1 - beta) * T[t - 1]
        fitted[t] = L[t - 1] + T[t - 1]

    return L, T, fitted


def sse_objective(params, series):
    alpha, beta = params
    _, _, fitted = holt_fit(series, alpha, beta)
    return sum((series[t] - fitted[t]) ** 2 for t in range(1, len(series)))


def optimize_holt(series):
    if len(series) < 2 or sum(series) == 0:
        return 0.5, 0.5

    best_sse = float("inf")
    best_params = (0.5, 0.5)

    for a0 in OPTIMIZER_STARTS:
        for b0 in OPTIMIZER_STARTS:
            res = minimize(
                sse_objective,
                x0=[a0, b0],
                args=(series,),
                method="L-BFGS-B",
                bounds=[(0.01, 0.99), (0.01, 0.99)],
            )
            if res.success and res.fun < best_sse:
                best_sse = res.fun
                best_params = (res.x[0], res.x[1])

    return best_params


def holt_forecast_h(series, alpha, beta, h):
    L, T, _ = holt_fit(series, alpha, beta)
    return L[-1] + h * T[-1]


# ──────────────────────────────────────────────────────────────
# DATA LOADING VIA POSTGRESQL
# ──────────────────────────────────────────────────────────────

def load_usable_periods(conn):
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("""
            SELECT dap.period_key, dap.academic_year, dap.semester, dap.period_sequence
            FROM silver.dim_academic_period dap
            WHERE dap.academic_year BETWEEN '2022-2023' AND %s
            ORDER BY dap.period_sequence;
        """, (LAST_TRAIN_AY,))
        usable = cur.fetchall()

    if len(usable) != EXPECTED_PERIODS:
        log.warning("Found %d usable periods (expected %d). Using available periods.", len(usable), EXPECTED_PERIODS)

    first_label = f"{usable[0]['academic_year']} {usable[0]['semester']}"
    last_label = f"{usable[-1]['academic_year']} {usable[-1]['semester']}"
    return usable, first_label, last_label


def load_enrollment_data(conn, usable_period_keys):
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("""
            SELECT program_key, period_key, COUNT(DISTINCT student_key) AS headcount
            FROM silver.fact_enrollment
            WHERE period_key = ANY(%s)
            GROUP BY program_key, period_key;
        """, (usable_period_keys,))
        rows = cur.fetchall()

    agg = {}
    for row in rows:
        pk, period, hc = row["program_key"], row["period_key"], row["headcount"]
        agg[(pk, period)] = hc
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("""
            SELECT period_key, COUNT(DISTINCT student_key) AS headcount
            FROM silver.fact_enrollment
            WHERE period_key = ANY(%s)
            GROUP BY period_key;
        """, (usable_period_keys,))
        for row in cur.fetchall():
            agg[(None, row["period_key"])] = row["headcount"]

    series_map = {}
    all_pks = set(k for (k, _) in agg)
    for pk in all_pks:
        s = [float(agg.get((pk, p), 0)) for p in usable_period_keys]
        if len(s) >= 2:
            series_map[pk] = s

    return series_map


def load_program_names(conn):
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("""
            SELECT program_key, program_name, in_scope
            FROM silver.dim_program
            WHERE in_scope = true
              AND COALESCE(UPPER(program_name), '') NOT LIKE '%ECORS%'
              AND COALESCE(UPPER(program_name), '') NOT LIKE '%UNSPECIFIED%';
        """)
        rows = cur.fetchall()

    mapping = {row["program_key"]: row["program_name"] for row in rows}
    mapping[None] = "College-Wide"
    return mapping


def ensure_pred_holt_table(conn):
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS gold.pred_holt_forecast (
                id SERIAL PRIMARY KEY,
                validation_method TEXT,
                program_key INTEGER,
                program_name TEXT,
                forecast_horizon_yrs INTEGER,
                target_year_label TEXT,
                forecast_1st_sem NUMERIC,
                forecast_2nd_sem NUMERIC,
                forecasted_total NUMERIC,
                semester_mape NUMERIC,
                annual_mape NUMERIC,
                annual_mae NUMERIC,
                annual_rmse NUMERIC,
                reliability_status TEXT,
                alpha NUMERIC,
                beta NUMERIC,
                phi NUMERIC,
                run_timestamp TIMESTAMPTZ DEFAULT now()
            );
        """)
    conn.commit()


def run_forecaster():
    log.info("=" * 72)
    log.info("  Holt's Linear Forecaster | Production Annual Forecast")
    log.info("=" * 72)

    conn = get_connection()
    try:
        ensure_pred_holt_table(conn)

        usable_periods, first_label, last_label = load_usable_periods(conn)
        usable_keys = [p["period_key"] for p in usable_periods]
        last_start = int(usable_periods[-1]["academic_year"].split("-")[0])

        program_names = load_program_names(conn)
        series_map = load_enrollment_data(conn, usable_keys)

        run_ts = datetime.now(timezone.utc).isoformat()
        output_rows = []

        sorted_entities = sorted(
            [(pk, series_map[pk]) for pk in program_names if pk in series_map],
            key=lambda x: (x[0] is not None, x[0] or 0),
        )

        for pk, series in sorted_entities:
            name = program_names.get(pk, f"program_key={pk}")
            alpha, beta = optimize_holt(series)

            sem_forecasts = {h: holt_forecast_h(series, alpha, beta, h) for h in range(1, 7)}

            row_forecasts = []
            for (yrs_ahead, h_1st, h_2nd) in ANNUAL_OFFSET_PAIRS:
                f1 = sem_forecasts[h_1st]
                f2 = sem_forecasts[h_2nd]
                target_start = last_start + yrs_ahead
                target_label = f"{target_start}-{target_start + 1}"
                row_forecasts.append({
                    "forecast_horizon_yrs": yrs_ahead,
                    "target_year_label":    target_label,
                    "forecast_1st_sem":     round(float(f1), 4),
                    "forecast_2nd_sem":     round(float(f2), 4),
                    "forecasted_headcount": round(float(f1 + f2), 4),
                })

            for r in row_forecasts:
                output_rows.append({
                    "validation_method":    "Standard Holt + Expanding Window",
                    "program_key":          pk,
                    "program_name":         name,
                    "alpha":                round(float(alpha), 6),
                    "beta":                 round(float(beta), 6),
                    "forecast_horizon_yrs": r["forecast_horizon_yrs"],
                    "target_year_label":    r["target_year_label"],
                    "forecast_1st_sem":     r["forecast_1st_sem"],
                    "forecast_2nd_sem":     r["forecast_2nd_sem"],
                    "forecasted_total":     r["forecasted_headcount"],
                    "semester_mape":        None,
                    "annual_mape":          None,
                    "annual_mae":           None,
                    "annual_rmse":          None,
                    "reliability_status":   None,
                    "phi":                  None,
                    "run_timestamp":        run_ts,
                })

            log.info("  %-38s α=%6.4f β=%6.4f | %s", name, alpha, beta,
                     " ".join(f"{r['forecasted_headcount']:>7.1f}" for r in row_forecasts))

        # Write only the AY 2026-2027 record to gold.pred_holt_forecast
        with conn.cursor() as cur:
            cur.execute("DELETE FROM gold.pred_holt_forecast;")
            insert_sql = """
                INSERT INTO gold.pred_holt_forecast (
                    validation_method, program_key, program_name, alpha, beta,
                    forecast_horizon_yrs, target_year_label, forecast_1st_sem,
                    forecast_2nd_sem, forecasted_total, semester_mape, annual_mape,
                    annual_mae, annual_rmse, reliability_status, phi, run_timestamp
                ) VALUES (
                    %(validation_method)s, %(program_key)s, %(program_name)s, %(alpha)s, %(beta)s, %(forecast_horizon_yrs)s,
                    %(target_year_label)s, %(forecast_1st_sem)s, %(forecast_2nd_sem)s,
                    %(forecasted_total)s, %(semester_mape)s, %(annual_mape)s,
                    %(annual_mae)s, %(annual_rmse)s, %(reliability_status)s, %(phi)s,
                    %(run_timestamp)s
                );
            """
            cur.executemany(insert_sql, output_rows)
        conn.commit()

        log.info("[OK] Wrote %d rows to gold.pred_holt_forecast.", len(output_rows))

    finally:
        conn.close()


if __name__ == "__main__":
    run_forecaster()
