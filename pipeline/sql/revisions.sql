-- input_series è il CSV preparato da Python, letto con DuckDB.
-- Le etichette vintage sono esplicite: DATASET è uguale nelle due edizioni.
CREATE OR REPLACE TEMP VIEW revisions AS
WITH v2025 AS (
    SELECT * FROM input_series WHERE vintage = '2025-10'
), v2026 AS (
    SELECT * FROM input_series WHERE vintage = '2026-10'
), paired AS (
    SELECT
        COALESCE(a.country_iso3, b.country_iso3) AS country_iso3,
        COALESCE(a.country_name, b.country_name) AS country_name,
        COALESCE(a.year, b.year) AS year,
        COALESCE(a.indicator, b.indicator) AS indicator,
        a.value_pct_gdp AS value_2025,
        b.value_pct_gdp AS value_2026,
        a.value_state AS value_state_2025,
        b.value_state AS value_state_2026,
        a.observation_status AS status_2025,
        b.observation_status AS status_2026,
        a.latest_actual_raw AS latest_actual_2025,
        b.latest_actual_raw AS latest_actual_2026
    FROM v2025 a
    FULL OUTER JOIN v2026 b
      ON a.country_iso3 = b.country_iso3
     AND a.year = b.year
     AND a.indicator = b.indicator
), measured AS (
    SELECT *,
        CASE
          WHEN value_2025 IS NOT NULL AND value_2026 IS NOT NULL THEN 'both'
          WHEN value_2025 IS NOT NULL THEN 'only_2025'
          WHEN value_2026 IS NOT NULL THEN 'only_2026'
          ELSE 'neither'
        END AS availability,
        CASE
          WHEN value_2025 IS NOT NULL AND value_2026 IS NOT NULL
          THEN value_2026 - value_2025
          ELSE NULL
        END AS revision_pp
    FROM paired
)
SELECT *,
       ABS(revision_pp) AS absolute_revision_pp,
       CASE WHEN revision_pp IS NULL THEN 'not_computable'
            WHEN revision_pp > 0 THEN 'upward'
            WHEN revision_pp < 0 THEN 'downward'
            ELSE 'unchanged' END AS revision_direction
FROM measured;

SELECT * FROM revisions ORDER BY country_name, year, indicator;
