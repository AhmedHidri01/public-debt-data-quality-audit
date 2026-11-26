# Public Debt Data Comparability & Quality Audit

How much of an apparent change in public debt reflects a revision to a published series? This project audits the data before drawing an economic conclusion. It first measures overlap between World Bank and IMF series, then compares the same IMF debt indicator across two editions. That distinction matters when using debt-to-GDP ratios to assess fiscal trends or compare countries.

## Findings

| Check | Reference result |
|---|---:|
| World Bank WDI and IMF WEO both available, eight countries | 197 / 200 country-years |
| October 2025 and October 2026 WEO both available, five countries | 124 / 125 country-years |
| Nonzero WEO revisions | 71 (37 upward, 34 downward) |
| WEO revisions exactly zero | 53 |
| WEO revisions unavailable | 1 (United States, 2000) |

Canada in 2023 had the largest single absolute revision in the five-country sample. The published ratio moved from 107.711% to 105.071% of GDP, a revision of **−2.640 percentage points**. The United Kingdom had the largest mean absolute revision in 2013–2024 at **1.268 pp**, up from **0.142 pp** in 2000–2012. Period averages include zero revisions and exclude missing pairs.

## Sources and method

- **World Bank WDI `GC.DOD.TOTL.GD.ZS`** measures central-government debt as a share of GDP. The underlying provider is IMF Government Finance Statistics. The coverage sample contains Australia, Canada, Georgia, Singapore, Spain, Switzerland, the United Kingdom and the United States. [World Bank indicator metadata](https://databank.worldbank.org/metadataglossary/world-development-indicators/series/GC.DOD.TOTL.GD.ZS)
- **IMF WEO `GGXWDG_NGDP`** measures general-government gross debt as a share of GDP. The revision sample covers Canada, Georgia, Spain, the United Kingdom and the United States for 2000–2024. October 2025 and October 2026 identify editions, while `year` identifies the reference year. [IMF WEO database](https://data.imf.org/en/datasets/IMF.RES:WEO)

Python reads the JSON and Excel snapshots and verifies provenance. DuckDB creates a complete coverage grid and joins the WEO observations on country, reference year and indicator. Each revision is **October 2026 minus October 2025**, in percentage points. SQL calculates signed and absolute means separately for 2000–2012 and 2013–2024. Python checks the results before committing the outputs to the local data directory.

### Methodological limits

WDI and WEO have different government boundaries. Their shared coverage supports an availability audit. A comparison of levels would require additional evidence about institutional scope, valuation, included instruments and accounting calendars. The WEO workbook's instrument metadata uses inconsistent labels across these editions. All available observations in the five-country comparison are within the declared latest-actual cutoff for their edition. Revisions can reflect updated government debt estimates, revised GDP or methodological changes. The project does not attribute individual revisions to statistical errors. The samples are selected for coverage and are not representative of the world. [IMF WEO FAQ](https://data.imf.org/en/Datasets/WEO/Frequently-Asked-Questions)

## Reproduce locally

Use **Python 3.11 or later**. The reference test used Python 3.12.14 with the pinned DuckDB and openpyxl versions in `requirements.txt`. From the repository root, run the following on macOS or Linux.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p inputs
```

Save the **five official inputs** to `inputs/` under the exact filenames in [Data sources and reuse](docs/DATA_SOURCES.md). Save API responses as raw JSON. The two IMF workbook hashes are pinned in [`sources.json`](sources.json). If you already have the reference files, copy those files into `inputs/` to reproduce the historical run.

```bash
python -m pipeline prepare --from-dir inputs
python -m pipeline run
```

`prepare` copies the five inputs into `data/raw/` byte for byte and records SHA-256 fingerprints. `run` works offline and writes `data/processed/` after validation. Both commands protect existing output directories. To rerun with the same inputs, move `data/processed/` aside, then run the second command again. When registering a new snapshot, retain the previous `data/raw/` separately.

The reference WDI files were acquired on November 18, 2026, and the indicator response reported `lastupdated=2026-11-11`. The World Bank API is live. A new WDI response may change the coverage results, even when the WEO outputs match exactly. The manifest and quality report record whether the five input bytes match the reference. A replaced or modified WEO workbook with a different hash is rejected.

## Quality controls

- Verify source hashes, country and indicator codes, workbook metadata, and unique keys across countries, years and editions.
- Check all 125 expected country-years, retain the United States 2000 row with `NULL` values, and reconcile 124 calculated pairs against both workbooks. The 53 zero revisions remain numerical observations.
- Cross-check ten period groups and all 20 means in Python using `Decimal`. Validate five reference revisions at the published precision.
- Reopen the three Tableau CSVs and reconcile their keys, counts, signs, and means. Detailed validation files and the overall `quality_report.json` remain in the local `data/processed/` directory.

The two analytical tables and all three Tableau CSVs matched the earlier validated outputs byte for byte in a clean-directory run. [Verification report](docs/VERIFICATION.md)

## Tableau workbook

**Interactive dashboard:** [View on Tableau Public](https://public.tableau.com/app/profile/ahmed.hidri/viz/PublicDebtRevisionsMonitorIMFWEO20252026/Dashboard1)

![Public Debt Revisions Monitor — Tableau Dashboard](docs/images/dashboard.png)

The project author built the six worksheets and dashboard by hand in Tableau Public Desktop. The repository copy preserves the dashboard and uses local CSV connections. Generate the CSVs with the steps above, then open [`tableau/Public_Debt_Revisions_Dashboard.twb`](tableau/Public_Debt_Revisions_Dashboard.twb) in Tableau Desktop. If prompted to locate the files, select `revisioni_weo_paese_anno.csv` and `revisioni_weo_paese_periodo.csv` from **`data/processed/tableau/`**. The eight-country coverage CSV is a separate source for coverage analysis. Each workbook sheet uses the source appropriate to its level of detail.

For local use, the workbook was authored in Tableau 2026.3.2. Use a compatible version and preserve the supplied field names. Tableau Desktop Free Edition supports local live data. If using Tableau Desktop Public Edition and an extract is required, reconnect each source to its CSV and create a local extract. The data must be present to render the workbook. [Tableau edition comparison](https://help.tableau.com/current/pro/desktop/en-us/desktop_comparison.htm) · [Create local extracts](https://help.tableau.com/current/pro/desktop/en-us/extracting_data.htm)

The workbook's relative paths and field mappings were checked against the generated CSVs. Native rendering remains to be confirmed on the target Tableau edition. [Verification report](docs/VERIFICATION.md)

## Repository layout

```text
README.md
requirements.txt
sources.json
pipeline/
  __main__.py          # prepare and run commands
  inputs.py           # local input registration and provenance
  coverage.py         # WDI and WEO availability audit
  revisions.py        # WEO extraction and edition comparison
  quality.py          # independent data and result checks
  tableau_export.py   # validated Tableau CSV schemas
  sql/               # coverage, revision and period queries
tableau/              # dashboard workbook
docs/                 # source terms, verification and portfolio wording
```

The project records source links and hashes and shares compact findings. Source files, generated tables and packaged Tableau extracts stay local. Source data remain subject to the providers’ terms. [Data sources and reuse](docs/DATA_SOURCES.md) · [Portfolio wording](docs/PORTFOLIO.md)

## License

The original project code and accompanying documentation are released under the [MIT License](LICENSE). This license does **not** grant additional rights to third-party IMF or World Bank datasets or their source materials; those remain governed by the respective providers' terms. See [Data sources and reuse](docs/DATA_SOURCES.md).
