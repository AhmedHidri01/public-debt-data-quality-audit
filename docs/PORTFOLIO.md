# Portfolio wording

## GitHub description

Reproducible Python and DuckDB/SQL audit of WDI–WEO public debt coverage and revisions between IMF WEO editions, with a manually built Tableau dashboard.

## Project summary

Public Debt Data Comparability & Quality Audit examines what can legitimately be compared before interpreting numerical differences. It checks World Bank WDI and IMF WEO definitions and coverage, then compares the same debt indicator across the October 2025 and October 2026 WEO editions. Python reads preserved source snapshots; DuckDB/SQL builds availability and revision summaries. The project author built the Tableau component manually from prepared outputs. The public repository contains code, provenance and compact results; datasets and Tableau extracts are generated and retained locally. See [data sources and reuse](DATA_SOURCES.md).

## Results to explain

- The initial eight-country WDI–WEO sample has both series for **197 of 200 country-year combinations**. Availability does not resolve the central-government versus general-government scope difference.
- The five-country WEO comparison has **124 of 125 pairs** for 2000–2024: **71 nonzero revisions and 53 unchanged pairs**. USA 2000 is absent from both editions.
- The United Kingdom has the largest mean absolute revision among these five countries in 2013–2024: **1.268 percentage points**, versus **0.142** in 2000–2012. These are period averages, not claims about cause.
- Canada's 2023 ratio changes by **−2.640 percentage points**, calculated as October 2026 minus October 2025. A revision alone does not prove an error in either edition.

## CV bullet — English

Developed a reproducible public-debt audit using Python and DuckDB/SQL: documented source definitions and provenance, evaluated coverage and missing values, and compared 124 matched observations across two IMF WEO editions; built the Tableau component manually from prepared outputs.

## CV bullet — Italiano

Sviluppato un audit riproducibile sul debito pubblico con Python e DuckDB/SQL: documentati definizioni e provenienza, verificati copertura e valori mancanti e confrontate 124 osservazioni abbinate tra due edizioni WEO del FMI; realizzata manualmente la componente Tableau dai risultati preparati.

