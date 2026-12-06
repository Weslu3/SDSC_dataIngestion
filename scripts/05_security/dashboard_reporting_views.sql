-- Run as a database administrator after verifying the source column names.
-- These views expose aggregate-only dashboard results; do not grant the
-- dashboard account access to the underlying silver tables.

CREATE SCHEMA IF NOT EXISTS gold;

CREATE OR REPLACE VIEW gold.dashboard_historical_actuals AS
SELECT academic_period.academic_year,
       COALESCE(program.program_name, 'College-Wide') AS program_name,
       trend.headcount
FROM gold.desc_yoy_enrollment_trend trend
JOIN silver.dim_academic_period academic_period
  ON trend.period_key = academic_period.period_key
LEFT JOIN silver.dim_program program
  ON trend.program_key = program.program_key
WHERE academic_period.semester ILIKE '%1st%';

CREATE OR REPLACE VIEW gold.dashboard_enrollment_trend AS
SELECT academic_period.academic_year,
       academic_period.semester,
       trend.headcount,
       trend.prior_year_headcount,
       trend.yoy_growth_pct,
       trend.new_student_count,
       trend.old_student_count
FROM gold.desc_yoy_enrollment_trend trend
JOIN silver.dim_academic_period academic_period
  ON trend.period_key = academic_period.period_key
WHERE trend.program_key IS NULL;

CREATE OR REPLACE VIEW gold.dashboard_gender_distribution AS
WITH category_counts AS (
    SELECT gender AS category, COUNT(*) AS student_count
    FROM silver.dim_student
    WHERE gender IS NOT NULL AND gender <> 'Unknown'
    GROUP BY gender
)
SELECT category,
       student_count,
       ROUND(student_count::numeric / NULLIF(SUM(student_count) OVER (), 0) * 100, 1) AS share_pct
FROM category_counts
WHERE student_count >= 5;

CREATE OR REPLACE VIEW gold.dashboard_year_level_distribution AS
WITH categorized AS (
    SELECT CASE
               WHEN year_level IN ('I', '1ST YEAR') THEN '1st Year'
               WHEN year_level IN ('II', '2ND YEAR') THEN '2nd Year'
               WHEN year_level IN ('III', '3RD YEAR') THEN '3rd Year'
               WHEN year_level IN ('IV', '4TH YEAR') THEN '4th Year'
               ELSE 'Graduating / Other'
           END AS category
    FROM silver.fact_enrollment
),
category_counts AS (
    SELECT category, COUNT(*) AS student_count
    FROM categorized
    GROUP BY category
)
SELECT category,
       student_count,
       ROUND(student_count::numeric / NULLIF(SUM(student_count) OVER (), 0) * 100, 1) AS share_pct
FROM category_counts
WHERE student_count >= 5;

CREATE OR REPLACE VIEW gold.dashboard_survey_factor_averages AS
SELECT factor.item,
       ROUND(AVG(factor.score)::numeric, 2) AS mean_rating
FROM silver.fact_survey_response response
CROSS JOIN LATERAL (
    VALUES
        ('Campus Cleanliness', response.campus_cleanliness::numeric),
        ('Campus Safety', response.campus_safety::numeric),
        ('Canteen', response.campus_canteen::numeric),
        ('Teaching Quality', response.teaching_quality::numeric),
        ('Student Interaction', response.student_interaction::numeric),
        ('Facilities', response.campus_facilities::numeric),
        ('Staff Professionalism', response.staff_professionalism::numeric)
) AS factor(item, score)
WHERE factor.score IS NOT NULL
GROUP BY factor.item
HAVING COUNT(*) >= 5;

CREATE SCHEMA IF NOT EXISTS dashboard;

CREATE OR REPLACE VIEW dashboard.pbi_presc_faculty AS
SELECT program_name, computed_ratio, ratio_limit, within_limit, teacher_gap,
       target_year_label
FROM gold.presc_constraint_check_faculty;

CREATE OR REPLACE VIEW dashboard.pbi_presc_rooms AS
SELECT target_year_label, holt_utilization_pct, total_classroom_seats,
       holt_projected_college_wide_1st_sem
FROM gold.presc_constraint_check_rooms;

CREATE OR REPLACE VIEW dashboard.pbi_presc_topsis_barangay AS
SELECT barangay_name, city, closeness_coefficient, rank
FROM gold.presc_topsis_barangay_rank;

CREATE OR REPLACE VIEW dashboard.pbi_presc_topsis_course AS
SELECT course, closeness_coefficient, rank
FROM gold.presc_topsis_course_demand_rank;

CREATE OR REPLACE VIEW dashboard.pbi_presc_recommendations AS
SELECT recommendation_type, entity_key, recommendation_summary,
       confidence_flag, priority_rank, target_year_label
FROM gold.prescriptive_recommendations;

CREATE OR REPLACE VIEW dashboard.pbi_pred_holt_forecast AS
SELECT *
FROM gold.pred_holt_forecast;

CREATE OR REPLACE VIEW public.pbi_presc_faculty AS
SELECT * FROM dashboard.pbi_presc_faculty;

CREATE OR REPLACE VIEW public.pbi_presc_rooms AS
SELECT * FROM dashboard.pbi_presc_rooms;

CREATE OR REPLACE VIEW public.pbi_presc_topsis_barangay AS
SELECT * FROM dashboard.pbi_presc_topsis_barangay;

CREATE OR REPLACE VIEW public.pbi_presc_topsis_course AS
SELECT * FROM dashboard.pbi_presc_topsis_course;

CREATE OR REPLACE VIEW public.pbi_presc_recommendations AS
SELECT * FROM dashboard.pbi_presc_recommendations;

CREATE OR REPLACE VIEW public.pbi_pred_holt_forecast AS
SELECT * FROM dashboard.pbi_pred_holt_forecast;
