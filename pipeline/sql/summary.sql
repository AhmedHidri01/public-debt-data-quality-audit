-- Le medie usano soltanto revisioni calcolabili, inclusi gli zeri.
SELECT country_iso3, country_name,
       COUNT(*) AS expected_years,
       COUNT(*) FILTER (WHERE availability = 'both') AS paired_years,
       COUNT(*) FILTER (WHERE availability = 'only_2025') AS only_2025_years,
       COUNT(*) FILTER (WHERE availability = 'only_2026') AS only_2026_years,
       COUNT(*) FILTER (WHERE availability = 'neither') AS neither_years,
       COUNT(*) FILTER (WHERE revision_pp <> 0) AS changed_years,
       COUNT(*) FILTER (WHERE revision_pp = 0) AS unchanged_years,
       AVG(revision_pp) AS mean_revision_pp,
       AVG(absolute_revision_pp) AS mean_absolute_revision_pp,
       MAX(absolute_revision_pp) AS max_absolute_revision_pp
FROM revisions
GROUP BY country_iso3, country_name
ORDER BY mean_absolute_revision_pp DESC, country_iso3;
