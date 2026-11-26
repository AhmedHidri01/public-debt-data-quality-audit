"""Audit WDI/WEO coverage from a verified local raw snapshot.

The audit reads original bytes without network access or raw-file writes.
It regenerates coverage tables and provenance in the chosen destination.
"""
from __future__ import annotations

import csv
from datetime import date, datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import re

import duckdb
import openpyxl

ROOT = Path(__file__).resolve().parent
YEARS = range(2000, 2025)
WDI_CODE = "GC.DOD.TOTL.GD.ZS"
WEO_CODE = "GGXWDG_NGDP"
# Purposive sample selected AFTER screening for at least 20 shared years,
# geographic variety, federal coverage and fiscal-calendar cases.
# The sample is not globally representative.
SAMPLE = {"AUS": "Australia", "CAN": "Canada", "CHE": "Svizzera",
          "ESP": "Spagna", "GBR": "Regno Unito", "GEO": "Georgia",
          "SGP": "Singapore", "USA": "Stati Uniti"}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def numeric(value):
    """Missing stays None; zero remains a valid number."""
    if value is None or value in ("", "n/a", "N/A"):
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Unexpected numeric format: {value!r}")
    require(math.isfinite(value), "Non-finite value")
    return value


def json_default(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    raise TypeError(type(value).__name__)


def save_csv(path: Path, rows: list[dict], fields=None) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def save_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=json_default) + "\n", encoding="utf-8")


def fetch_query(connection, query: str) -> list[dict]:
    cursor = connection.execute(query)
    columns = [d[0] for d in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def cutoff_status(value, year: int, latest) -> str:
    if value is None:
        return "missing"
    # Do not arbitrarily turn FY2024/25 into 2024 or 2025.
    text = str(latest).strip()
    if not re.fullmatch(r"[0-9]{4}", text) and text != "0":
        return "unresolved_fiscal_or_missing_cutoff"
    cutoff = int(text)
    if cutoff == 0 or year > cutoff:
        return "after_latest_actual_cutoff"
    return "within_latest_actual_cutoff"


def audit(snapshot_directory: Path, destination: Path) -> None:
    snapshot = Path(snapshot_directory).resolve()
    destination = Path(destination).resolve()
    raw_root = (ROOT.parent / "data" / "raw").resolve()
    require(destination != snapshot and snapshot not in destination.parents and
            destination != raw_root and raw_root not in destination.parents,
            "The output directory must be outside the raw input directory")
    manifest_path = snapshot / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    records = {r["file"]: r for r in manifest["files"]}
    require(len(records) == len(manifest["files"]), "Duplicate filenames in the manifest")
    for record in records.values():
        require(record["status"] == "saved", "Incomplete snapshot: " + record["file"])
        body = (snapshot / record["file"]).read_bytes()
        require(hashlib.sha256(body).hexdigest() == record["sha256"], "Hash mismatch: " + record["file"])
        require(len(body) == record["bytes"], "Size mismatch: " + record["file"])

    envelope, wdi_rows = json.loads((snapshot / "wdi_observations.json").read_bytes())
    require(envelope["pages"] == 1 and len(wdi_rows) == int(envelope["total"]), "Incomplete WDI response")
    require(envelope["sourceid"] == "2", "WDI source ID must be 2")
    country_envelope, country_rows = json.loads((snapshot / "wdi_countries.json").read_bytes())
    require(country_envelope["pages"] == 1 and len(country_rows) == int(country_envelope["total"]), "Incomplete country registry")
    # Exclude regional aggregates identified by region.id == NA.
    countries = {r["id"]: r for r in country_rows if r["region"]["id"] != "NA"}
    fiscal_metadata = json.loads((snapshot / "wdi_sample_fiscal_metadata.json").read_bytes())
    require(fiscal_metadata["pages"] == 1, "Incomplete WDI fiscal metadata")
    fiscal_countries = fiscal_metadata["source"][0]["concept"][0]["variable"]
    require({r["id"] for r in fiscal_countries} == set(SAMPLE), "Fiscal metadata refers to a different sample")
    wdi = {}
    for position, row in enumerate(wdi_rows, start=1):
        require(row["indicator"]["id"] == WDI_CODE, "Unexpected WDI indicator")
        key = (row["countryiso3code"], int(row["date"]))
        if key[0] not in countries:
            continue
        require(key[1] in YEARS, "WDI year outside the requested range")
        require(key not in wdi, "Duplicate WDI key")
        wdi[key] = (numeric(row["value"]), row, position)

    # Open the original workbook read-only; never call save().
    workbook = openpyxl.load_workbook(snapshot / "WEOOct2026all.xlsx", read_only=True, data_only=True)
    worksheet = workbook["Countries"]
    iterator = iter(worksheet.values)
    headers = list(next(iterator))
    required = {"COUNTRY.ID", "INDICATOR.ID", "UNIT", "SCALE", "LATEST_ACTUAL_ANNUAL_DATA", *YEARS}
    require(required.issubset(headers), "WEO schema changed")
    weo = {}
    for excel_row, values in enumerate(iterator, start=2):
        row = dict(zip(headers, values))
        if row.get("INDICATOR.ID") != WEO_CODE:
            continue
        country = row["COUNTRY.ID"]
        require(country not in weo, "Duplicate WEO series")
        has_data = any(numeric(row[year]) is not None for year in YEARS)
        # Some economies have an entirely empty placeholder series without units.
        require(not has_data or (row["UNIT"] == "Percent" and row["SCALE"] == "Units"), "Unexpected WEO unit")
        require(row["FREQUENCY"] == "Annual", "Unexpected WEO frequency")
        for year in YEARS:
            numeric(row[year])
        weo[country] = (row, excel_row)
    workbook.close()

    screening = []
    for country, metadata in sorted(countries.items()):
        wb_years = {y for y in YEARS if wdi.get((country, y), (None,))[0] is not None}
        imf_years = {y for y in YEARS if country in weo and numeric(weo[country][0][y]) is not None}
        common = wb_years & imf_years
        screening.append(dict(country_iso3=country, country_name=metadata["name"],
                              wdi_years=len(wb_years), weo_years=len(imf_years), shared_years_count=len(common),
                              eligible_20_years=len(common) >= 20, selected=country in SAMPLE))
    screen_by_country = {r["country_iso3"]: r for r in screening}
    require(all(screen_by_country[c]["eligible_20_years"] for c in SAMPLE), "Insufficient sample coverage: review the country selection")

    destination.mkdir(parents=True, exist_ok=True)
    series = []
    metadata_sample = []
    for country, country_name in SAMPLE.items():
        imf_row, excel_row = weo[country]
        metadata_sample.append({"country_iso3": country, "raw_excel_row": excel_row,
                                **{str(k): v for k, v in imf_row.items() if not isinstance(k, int)}})
        for year in YEARS:
            wb_value, wb_row, wb_position = wdi.get((country, year), (None, {}, None))
            imf_value = numeric(imf_row[year])
            for source, code, value, raw_file, raw_position, source_status, latest, status in [
                ("WDI", WDI_CODE, wb_value, "wdi_observations.json", wb_position, wb_row.get("obs_status"), None, None),
                ("WEO", WEO_CODE, imf_value, "WEOOct2026all.xlsx", excel_row, None,
                 imf_row["LATEST_ACTUAL_ANNUAL_DATA"], cutoff_status(imf_value, year, imf_row["LATEST_ACTUAL_ANNUAL_DATA"]))
            ]:
                series.append(dict(source=source, country_iso3=country, country_name=country_name,
                                   year=year, indicator=code, value_pct_gdp=value, unit="Percent of GDP",
                                   source_status_raw=source_status, latest_actual_raw=latest, weo_cutoff_status=status,
                                   dataset_version=records[raw_file]["dataset_version"], raw_file=raw_file,
                                   raw_position_1based=raw_position))
    keys = [(r["source"], r["country_iso3"], r["year"]) for r in series]
    require(len(keys) == len(set(keys)) == len(SAMPLE) * 25 * 2, "Invalid sample grid")
    save_csv(destination / "series_sample.csv", series)
    save_csv(destination / "screening_all_countries.csv", screening)
    save_json(destination / "weo_sample_metadata.json", metadata_sample)
    save_json(destination / "wdi_sample_metadata.json", {"scope": "country metadata, not annual indicator metadata", "countries": fiscal_countries})

    with duckdb.connect(":memory:") as connection:
        connection.read_csv(str(destination / "series_sample.csv"), header=True, na_values="",
                            dtype={"value_pct_gdp": "DOUBLE", "year": "INTEGER", "latest_actual_raw": "VARCHAR",
                                   "source_status_raw": "VARCHAR", "weo_cutoff_status": "VARCHAR"}).create_view("sample_series")
        summary = fetch_query(connection, (ROOT / "sql" / "availability.sql").read_text(encoding="utf-8"))
        availability = fetch_query(connection, "SELECT * FROM availability_country_year ORDER BY country_name, year")
        null_checks = fetch_query(connection, "SELECT source, count(*) FILTER (WHERE value_pct_gdp IS NULL) AS missing FROM sample_series GROUP BY source ORDER BY source")
    require(len(availability) == len(SAMPLE) * 25, "Join lost or duplicated years")
    paired_count = sum(r["both_available"] for r in availability)
    require(paired_count == sum(screen_by_country[c]["shared_years_count"] for c in SAMPLE), "Python screening and SQL counts disagree")
    require(all(sum(r["source"] == s and r["value_pct_gdp"] is None for r in series) == n["missing"]
                for n in null_checks for s in [n["source"]]), "Missing values changed during CSV/SQL loading")
    save_csv(destination / "availability_country_year.csv", availability)
    save_csv(destination / "coverage_summary.csv", summary)
    matrix = []
    for country, country_name in SAMPLE.items():
        matrix.append(dict(country_iso3=country, country_name=country_name,
                           **{str(r["year"]): r["availability"] for r in availability if r["country_iso3"] == country}))
    save_csv(destination / "availability_matrix.csv", matrix)
    validation = dict(
        scope="WDI/WEO snapshot coverage audit",
        generated_at_utc=datetime.now(timezone.utc).isoformat(),
        snapshot=snapshot.name, manifest_sha256=hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        raw_file_hashes_verified=len(records), raw_bytes_written_by_audit=0,
        python_version=platform.python_version(), duckdb_version=duckdb.__version__, openpyxl_version=openpyxl.__version__,
        wdi_lastupdated=envelope["lastupdated"], weo_vintage="October 2026",
        weo_dataflow_versions=sorted({weo[c][0]["DATASET"] for c in SAMPLE}),
        economies_screened=len(countries), economies_with_wdi=sum(r["wdi_years"] > 0 for r in screening),
        economies_with_overlap=sum(r["shared_years_count"] > 0 for r in screening),
        economies_eligible_20_years=sum(r["eligible_20_years"] for r in screening),
        sample_countries=list(SAMPLE), expected_country_years=len(availability), paired_country_years=paired_count,
        missing_values_by_source=null_checks, duplicate_sample_keys=0,
        python_sql_coverage_counts_match=True, csv_sql_missing_counts_match=True,
        sample_values_rows=len(series), weo_cutoff_status_counts={s: sum(r["source"] == "WEO" and r["weo_cutoff_status"] == s for r in series)
            for s in sorted({r["weo_cutoff_status"] for r in series if r["source"] == "WEO"})},
        methodological_comparability="not certified; check sector, instruments, valuation, period and GDP vintage",
    )
    save_json(destination / "validation.json", validation)
