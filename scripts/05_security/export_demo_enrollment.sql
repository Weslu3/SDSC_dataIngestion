-- One-time, read-only export query for a database administrator.
-- Verify the production schema and privacy approval before running.
-- Export this query's result once as CSV; do not turn it into a permanent view.
-- The random student key is stable only within this query execution. Treat the
-- resulting row-level data as pseudonymized, not anonymous.
--
-- Reads actual silver enrollment facts only. It excludes direct identifiers,
-- birth dates, exact addresses, surveys, and predictive/forecast tables.

WITH student_map AS MATERIALIZED (
    SELECT student_key, gen_random_uuid()::text AS demo_student_key
    FROM (
        SELECT DISTINCT student_key
        FROM silver.fact_enrollment
    ) AS fact_students
)
SELECT
    student_map.demo_student_key AS "DEMO_STUDENT_KEY",
    academic_period.academic_year AS "ACADEMIC_YEAR",
    academic_period.semester AS "SEMESTER",
    program.program_name AS "PROGRAM",
    CASE
        WHEN UPPER(BTRIM(enrollment.year_level)) IN ('I', '1', '1ST', '1ST YEAR') THEN '1st Year'
        WHEN UPPER(BTRIM(enrollment.year_level)) IN ('II', '2', '2ND', '2ND YEAR') THEN '2nd Year'
        WHEN UPPER(BTRIM(enrollment.year_level)) IN ('III', '3', '3RD', '3RD YEAR') THEN '3rd Year'
        WHEN UPPER(BTRIM(enrollment.year_level)) IN ('IV', '4', '4TH', '4TH YEAR') THEN '4th Year'
        ELSE 'Other'
    END AS "YEAR_LEVEL",
    CASE
        WHEN enrollment.enrollment_status IS NULL OR BTRIM(enrollment.enrollment_status) = '' THEN 'Unknown'
        WHEN LOWER(BTRIM(enrollment.enrollment_status)) IN ('new', 'new/transferee') THEN
            CASE
                WHEN LOWER(BTRIM(enrollment.enrollment_status)) = 'new' THEN 'New'
                ELSE 'New/Transferee'
            END
        WHEN LOWER(BTRIM(enrollment.enrollment_status)) = 'old' THEN 'Old'
        ELSE 'Other'
    END AS "ENROLLMENT_STATUS",
    NULLIF(BTRIM(geography.province), '') AS "PROVINCE",
    NULLIF(BTRIM(geography.region), '') AS "REGION"
FROM silver.fact_enrollment AS enrollment
JOIN student_map
    ON student_map.student_key = enrollment.student_key
LEFT JOIN silver.dim_academic_period AS academic_period
    ON academic_period.period_key = enrollment.period_key
LEFT JOIN silver.dim_program AS program
    ON program.program_key = enrollment.program_key
LEFT JOIN silver.dim_geography AS geography
    ON geography.geography_key = enrollment.geography_key
ORDER BY academic_period.academic_year, academic_period.semester, program.program_name;
