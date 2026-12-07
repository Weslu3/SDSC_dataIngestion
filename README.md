# SDSC Enrollment Analytics & Data Ingestion System

The operational front-end and orchestrator for the **SDSC Prescriptive Enrollment Growth Management System** (Capstone Project). 

This application provides an end-to-end Action Feedback Loop: allowing administrators to ingest annual registrar enrollment data, trigger the analytics pipeline (ETL → Descriptive → Predictive → Prescriptive), update test/ingestion warehouse tables, and embed the Power BI reporting dashboard in a unified interface.

---

## Architecture & Pipeline Stages

```
   ┌───────────────────────────────────────────────────────────┐
   │                  1. File Upload (.xlsx)                   │
   └─────────────────────────────┬─────────────────────────────┘
                                 │
                                 ▼
   ┌───────────────────────────────────────────────────────────┐
   │ 2. ETL Cleaning & Standardization (PSGC / Geocoding)     │
   └─────────────────────────────┬─────────────────────────────┘
                                 │
                                 ▼
   ┌───────────────────────────────────────────────────────────┐
   │ 3. Dimensional Warehouse Loading (Silver Schema)          │
   └─────────────────────────────┬─────────────────────────────┘
                                 │
                                 ▼
   ┌───────────────────────────────────────────────────────────┐
   │ 4. Descriptive Analytics (Categorical / Geo / YoY Trends) │
   └─────────────────────────────┬─────────────────────────────┘
                                 │
                                 ▼
   ┌───────────────────────────────────────────────────────────┐
   │ 5. Descriptive Analytics (Spearman & Chi-Square/Cramer's V)│
   └─────────────────────────────┬─────────────────────────────┘
                                 │
                                 ▼
   ┌───────────────────────────────────────────────────────────┐
   │ 6 & 7. Predictive Modeling (Holt & OLS Expanding Window)  │
   └─────────────────────────────┬─────────────────────────────┘
                                 │
                                 ▼
   ┌───────────────────────────────────────────────────────────┐
   │ 8 & 9. Prescriptive Analytics (TOPSIS & Integer Prog.)    │
   └─────────────────────────────┬─────────────────────────────┘
                                 │
                                 ▼
   ┌───────────────────────────────────────────────────────────┐
   │ 10. Live Supabase Warehouse & Power BI Dashboard Sync    │
   └───────────────────────────────────────────────────────────┘
```

---

## Repository Structure

```
SDSC_dataIngestion/
├── app.py                     # Streamlit web application & UI entry point
├── pipeline_stages.py         # Pipeline orchestrator & stage definitions
├── check_wiring.py            # Sanity check utility for script dependencies
├── requirements.txt           # Python dependencies
├── .env.example               # Example environment variables template
├── secrets.toml.example       # Example Streamlit secrets template
│
├── .streamlit/
│   └── config.toml            # Streamlit server & telemetry configurations
│
├── scripts/                   # Standalone analytical & validation engines
│   ├── db_utils.py            # Centralized database connection & query utilities
│   │
│   ├── 00_etl_utils/          # Pre-processing, geocoding & spatial calculations
│   │   ├── datacleaning.py    # PSGC geocoding, address disambiguation & PII hashing
│   │   ├── load_warehouse.py  # Medallion warehouse loader (Bronze & Silver & Fact)
│   │   ├── compute_distance_from_campus.py
│   │   ├── geocode_barangays.py
│   │   ├── retry_failed_geocodes.py
│   │   └── generate_dummy_data.py
│   │
│   ├── 01_descriptive/        # Descriptive analytics & historical distributions
│   │   ├── desc_categorical_distribution.sql
│   │   ├── desc_yoy_enrollment_trend.sql
│   │   └── run_descriptive_analysis.py
│   │
│   ├── 02_diagnostic/         # Archived diagnostic scripts; active analyses run under 01_descriptive
│   │   ├── run_spearman_correlation.py
│   │   └── run_chisquare_cramersv.py
│   │
│   ├── 03_predictive/         # Time series & regression forecasting engines
│   │   ├── run_holt_forecast.py
│   │   ├── run_holt_publish.py
│   │   ├── run_holt_loocv_validation.py
│   │   ├── run_holt_expanding_validation.py
│   │   ├── run_holt_tuning.py
│   │   ├── run_ols_forecast.py
│   │   ├── run_ols_loocv_validation.py
│   │   ├── run_ols_spec_b.py
│   │   ├── run_ols_expanding_window.py
│   │   ├── run_ols_leave_one_year_out.py
│   │   └── run_ols_tuning.py
│   │
│   └── 04_prescriptive/       # Decision modeling, optimization & capacity planning
│       ├── 01_presc_barangay_input.sql
│       ├── 02_presc_facility_capacity.sql
│       ├── 03_presc_program_capacity_input.sql
│       ├── 04_presc_data_quality_register.sql
│       ├── run_prescriptive_marts.py
│       ├── run_topsis_barangay_ranking.py
│       ├── run_topsis_course_demand.py
│       └── run_ip_solver.py
│
└── data/                      # Dataset reference & test files
    ├── dummy_registrar_enrollment_2026_2027.xlsx
    ├── dummy_registrar_enrollment_2026_2027.csv
    ├── enrollment_yield_distance_dataset.csv
    ├── city_vs_program_contingency.csv
    ├── spearman_correlation_summary.csv
    └── topsis_barangay_ranking.csv
```

---

## Getting Started

### 1. Clone & Setup Environment
```bash
git clone https://github.com/Weslu3/SDSC_dataIngestion.git
cd SDSC_dataIngestion

# Create and activate virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Credentials
Create a `.env` file in the root directory (or copy `env.example`):
```env
SUPABASE_DB_HOST=aws-1-ap-south-1.pooler.supabase.com
SUPABASE_DB_PORT=5432
SUPABASE_DB_NAME=postgres
SUPABASE_DB_USER=postgres.your_user_id
SUPABASE_DB_PASSWORD=your_password
```

For Streamlit local secrets (optional), copy `secrets.toml.example` to `.streamlit/secrets.toml`.

### Preparing an actual-data ingestion demo safely

The ingestion pipeline is intentionally blocked from connecting to the main
database. For a demo using actual enrollment facts, have the database
administrator review [`scripts/05_security/export_demo_enrollment.sql`](scripts/05_security/export_demo_enrollment.sql)
against the production schema and run it once from an approved read-only
session. Export that query result as CSV; it reads `silver.fact_enrollment`
and its supporting dimensions, and excludes names, student IDs, contact
details, dates of birth, exact addresses, surveys, and predictive/forecast
tables. It emits random per-export student keys and coarse province/region
fields.

Treat the result as pseudonymized personal data, not anonymous data. Keep the
export and demo app restricted to approved viewers, and do not put production
credentials in the ingestion app. Run the query once per demo snapshot; for a
retry, reuse the same CSV because a fresh export generates new student keys.
Convert the approved CSV locally:

```powershell
python scripts\00_etl_utils\prepare_demo_enrollment.py `
  --input C:\approved\demo_enrollment.csv `
  --output data\actual_enrollment_demo.xlsx
```

The converter rejects any missing or unexpected columns and creates synthetic
student labels while retaining the approved enrollment attributes. Configure
the app with test-database credentials, then upload the workbook through the
normal ingestion workflow. Files in `data\` are ignored by Git.

### Production dashboard (read-only)

Do not put production credentials in `SUPABASE_DB_*` or `DATABASE_URL`. Those
settings are reserved for the ingestion/test pipeline, and the shared pipeline
connection helper rejects the production project.

For a dashboard-only deployment, have the database administrator:

1. Review and run [`scripts/05_security/dashboard_reporting_views.sql`](scripts/05_security/dashboard_reporting_views.sql)
   in production. It creates aggregate-only views for the dashboard's gender,
   year-level, and survey summaries. This is a database schema change; do not
   run it from the application.
2. Create a separate PostgreSQL login (not `postgres`, a service-role key, or
   the pipeline account) and grant it access only to the dashboard reporting
   objects. Example grants for the current dashboard:

   ```sql
   CREATE ROLE sdsc_dashboard_reader LOGIN PASSWORD 'SET_A_STRONG_UNIQUE_PASSWORD'
       NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOINHERIT;
   ALTER ROLE sdsc_dashboard_reader SET default_transaction_read_only = on;
   GRANT CONNECT ON DATABASE postgres TO sdsc_dashboard_reader;
   REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA gold, silver FROM sdsc_dashboard_reader;
   REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA gold, silver FROM sdsc_dashboard_reader;
   REVOKE CREATE ON SCHEMA gold, silver FROM sdsc_dashboard_reader;
   GRANT USAGE ON SCHEMA gold TO sdsc_dashboard_reader;
   GRANT SELECT ON TABLE
       gold.presc_constraint_check_faculty,
       gold.presc_constraint_check_rooms,
       gold.presc_topsis_barangay_rank,
       gold.presc_topsis_course_demand_rank,
       gold.prescriptive_recommendations,
       gold.pred_ols_forecast,
       gold.desc_yoy_enrollment_trend,
       gold.pred_holt_forecast,
       gold.desc_geospatial_concentration,
       gold.desc_satisfaction_dimension_ranking,
       gold.desc_satisfaction_retention_correlation,
       gold.dashboard_historical_actuals,
       gold.dashboard_enrollment_trend,
       gold.dashboard_gender_distribution,
       gold.dashboard_year_level_distribution,
       gold.dashboard_survey_factor_averages
       TO sdsc_dashboard_reader;
   ```

   Do not grant the dashboard role access to raw enrollment, student, or survey
   response tables or any `silver` objects. The administrator-created reporting
   views read their source data using the view owner's privileges and return
   aggregates only. Verify the role has no inherited membership in a broader
   database role. Confirm it can read the approved objects and cannot write
   before using it.
3. Configure only the separate `DASHBOARD_DB_*` values in local Streamlit
   secrets or the dashboard app's Streamlit Cloud Secrets. The project ref must
   be the approved production project:

   ```toml
   DASHBOARD_DB_PROJECT_REF = "thnrautbuolsiscfvxbc"
   DASHBOARD_DB_HOST = "db.thnrautbuolsiscfvxbc.supabase.co"
   DASHBOARD_DB_PORT = "5432"
   DASHBOARD_DB_NAME = "postgres"
   DASHBOARD_DB_USER = "sdsc_dashboard_reader"
   DASHBOARD_DB_PASSWORD = "the-unique-read-only-role-password"
   ```

   With any `DASHBOARD_DB_*` setting present, the app exposes only the
   Dashboard page, sets each database session read-only, and reports query
   failures instead of showing local CSV data as if it were live production
   data. Keep pipeline credentials out of this deployment.

### 3. Verify Pipeline Wiring
Run the sanity check tool:
```bash
python check_wiring.py
```

### 4. Run the Web Application

For local development with the test database, select `.env.test` before
starting Streamlit:

```powershell
$env:SDSC_ENV_FILE = ".env.test"
streamlit run app.py
```

The app loads `.env` by default. `SDSC_ENV_FILE` explicitly selects another
local environment file and fails clearly if that file does not exist.

```bash
streamlit run app.py
```
Access the application at `http://localhost:8501`.

---

## Deployment (Streamlit Community Cloud)

1. Keep the GitHub repository private and deploy the `final_testdataonly`
   branch through [Streamlit Community Cloud](https://share.streamlit.io).
2. In the app's **Settings > Sharing**, select **Only specific people can view
   this app** and invite only your group members. Do not switch it to **This app
   is public and searchable**. Streamlit documents private app access in its
   [sharing guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app).
3. For a dashboard-only production deployment, have the database administrator
   provision the read-only account and reporting views above. In **App Settings
   > Secrets**, paste only the `DASHBOARD_DB_*` values shown above. Do not add
   production credentials under `SUPABASE_DB_*`.
4. For a separate test/ingestion app, use only its non-production
   `SUPABASE_DB_*` settings:
   ```toml
   POWER_BI_EMBED_URL = "https://app.powerbi.com/view?r=YOUR_EMBED_CODE"
   SUPABASE_DB_HOST = "aws-1-ap-south-1.pooler.supabase.com"
   SUPABASE_DB_PORT = "5432"
   SUPABASE_DB_NAME = "postgres"
   SUPABASE_DB_USER = "postgres.your_user_id"
   SUPABASE_DB_PASSWORD = "your_password"
   ```
5. Deploy the app and confirm its Sharing setting remains private before
   distributing the URL.

---

## Medallion Architecture Mapping
- **Bronze**: Raw ingested enrollment exports (`bronze.enrollment_master`).
- **Silver**: Standardized dimensional entities (`silver.dim_geography`, `silver.dim_student`, `silver.fact_enrollment`).
- **Gold**: Business-level analytical datasets & forecasts (`gold.desc_*`, `gold.pred_ols_forecast`, `gold.presc_topsis_barangay_rank`).
- **Archive**: Legacy validation and tuning scripts are retained only outside the active pipeline.
