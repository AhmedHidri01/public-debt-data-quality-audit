-- Fase 1: verifichiamo la presenza, senza calcolare differenze fra i valori.
-- sample_series è il CSV derivato caricato da Python in DuckDB.
CREATE OR REPLACE TEMP VIEW availability_country_year AS
WITH countries AS (
    SELECT DISTINCT country_iso3, country_name FROM sample_series
), grid AS (
    -- La griglia mantiene anche gli anni in cui una fonte non ha un valore.
    SELECT country_iso3, country_name, CAST(y AS INTEGER) AS year
    FROM countries CROSS JOIN range(2000, 2025) AS years(y)
), paired AS (
    SELECT g.*,
           w.value_pct_gdp AS wdi_value_pct_gdp,
           m.value_pct_gdp AS weo_value_pct_gdp,
           w.source_status_raw AS wdi_source_status_raw,
           m.weo_cutoff_status,
           m.latest_actual_raw AS weo_latest_actual_raw
    FROM grid g
    LEFT JOIN sample_series w
      ON w.country_iso3 = g.country_iso3 AND w.year = g.year AND w.source = 'WDI'
    LEFT JOIN sample_series m
      ON m.country_iso3 = g.country_iso3 AND m.year = g.year AND m.source = 'WEO'
)
SELECT *,
       wdi_value_pct_gdp IS NOT NULL AS wdi_available,
       weo_value_pct_gdp IS NOT NULL AS weo_available,
       wdi_value_pct_gdp IS NOT NULL AND weo_value_pct_gdp IS NOT NULL AS both_available,
       CASE
         WHEN wdi_value_pct_gdp IS NOT NULL AND weo_value_pct_gdp IS NOT NULL THEN 'both'
         WHEN wdi_value_pct_gdp IS NOT NULL THEN 'wdi_only'
         WHEN weo_value_pct_gdp IS NOT NULL THEN 'weo_only'
         ELSE 'neither'
       END AS availability
FROM paired;

-- FILTER conta soltanto le righe che rispettano la condizione indicata.
SELECT country_iso3, country_name,
       COUNT(*) AS expected_years,
       COUNT(*) FILTER (WHERE wdi_available) AS wdi_years,
       COUNT(*) FILTER (WHERE weo_available) AS weo_years,
       COUNT(*) FILTER (WHERE both_available) AS shared_years_count,
       string_agg(CAST(year AS VARCHAR), ';' ORDER BY year)
           FILTER (WHERE both_available) AS shared_years,
       string_agg(CAST(year AS VARCHAR), ';' ORDER BY year)
           FILTER (WHERE NOT wdi_available) AS wdi_missing_years,
       string_agg(CAST(year AS VARCHAR), ';' ORDER BY year)
           FILTER (WHERE NOT weo_available) AS weo_missing_years
FROM availability_country_year
GROUP BY country_iso3, country_name
ORDER BY country_name;
