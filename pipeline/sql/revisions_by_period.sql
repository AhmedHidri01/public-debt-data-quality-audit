-- La vista revisions contiene una riga per paese, anno e indicatore.
WITH per_periodo AS (
    SELECT *,
           CASE
               WHEN year BETWEEN 2000 AND 2012 THEN '2000-2012'
               WHEN year BETWEEN 2013 AND 2024 THEN '2013-2024'
           END AS periodo
    FROM revisions
    WHERE year BETWEEN 2000 AND 2024
)
SELECT country_iso3, country_name, indicator, periodo,
       COUNT(*) AS anni_attesi,
       COUNT(revision_pp) AS coppie_confrontabili,
       COUNT(*) - COUNT(revision_pp) AS anni_senza_coppia,
       COUNT(*) FILTER (WHERE revision_pp = 0) AS revisioni_zero,
       ROUND(AVG(revision_pp), 9) AS revisione_media_pp,
       ROUND(AVG(absolute_revision_pp), 9) AS revisione_media_assoluta_pp
FROM per_periodo
GROUP BY country_iso3, country_name, indicator, periodo
ORDER BY country_name, periodo;
