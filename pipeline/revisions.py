"""Compare WEO October 2025 and 2026 from one verified raw directory.

The five-country, 2000-2024 audit uses DuckDB in memory and reads Excel
without modifying the originals. It requires no historical phase folders.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
import csv
import hashlib
import json
from pathlib import Path
import platform
import re

import duckdb
import openpyxl

ROOT = Path(__file__).resolve().parent
CODE = "GGXWDG_NGDP"
YEARS = range(2000, 2025)
# Selected before computing revisions, from the coverage audit sample:
# January-December calendars and documented sector/valuation metadata.
COUNTRIES = {"CAN": "Canada", "GEO": "Georgia", "GBR": "Regno Unito",
             "ESP": "Spagna", "USA": "Stati Uniti"}

# Official header aliases, applied only to derived metadata.
FIELDS = {
    "indicator": ("INDICATOR.ID", "INDICATOR.ID"),
    "label": ("INDICATOR", "INDICATOR"),
    "definition": ("INDICATOR.Description", "INDICATOR.Description"),
    "unit": ("UNIT", "UNIT"), "scale": ("SCALE", "SCALE"),
    "frequency": ("FREQUENCY", "FREQUENCY"),
    "methodology": ("METHODOLOGY", "METHODOLOGY.ID"),
    "government_composition": ("FISCAL_SECTOR_GENERAL_GOVERNMENT_COMPOSITION",) * 2,
    "debt_valuation": ("FISCAL_SECTOR_VALUATION_OF_DEBT",) * 2,
    "reporting_calendar": ("START_END_MONTHS_OF_REPORTING_YEAR",) * 2,
    "recording_basis": ("VALUATION",) * 2,
    "instrument_coverage": ("FISCAL_SECTOR_INSTRUMENTS_INCLUDED_IN_GROSS_AND_NET_DEBT",) * 2,
    "methodology_notes": ("METHODOLOGY_NOTES",) * 2,
    "historical_source": ("HISTORICAL_DATA_SOURCE",) * 2,
    "latest_actual": ("LATEST_ACTUAL_ANNUAL_DATA",) * 2,
    "publication_date": ("PUBLICATION_DATE",) * 2,
    "update_date": ("UPDATE_DATE",) * 2,
    "country_update_date": ("COUNTRY_UPDATE_DATE",) * 2,
    "dataset_identifier": ("DATASET",) * 2,
}
BASELINE_FIELDS = {"indicator", "label", "definition", "unit", "scale", "frequency",
                   "methodology", "government_composition", "debt_valuation", "reporting_calendar", "recording_basis"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def json_default(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(type(value).__name__)


def save_json(path, content):
    path.write_text(json.dumps(content, indent=2, ensure_ascii=False, default=json_default) + "\n", encoding="utf-8")


def save_csv(path, rows):
    require(bool(rows), "No rows to export: " + str(path))
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def verify_raw(directory):
    manifest = json.loads((directory / "manifest.json").read_text())
    records = {record["file"]: record for record in manifest["files"]}
    require(len(records) == len(manifest["files"]), "Duplicate raw manifest filenames")
    require({"WEOOct2025all.xlsx", "WEOOct2026all.xlsx"}.issubset(records),
            "Both WEO editions must be listed in the raw manifest")
    for record in records.values():
        require(record["status"] == "saved", "Incomplete acquisition")
        body = (directory / record["file"]).read_bytes()
        require(len(body) == record["bytes"] and hashlib.sha256(body).hexdigest() == record["sha256"],
                "Raw file changed: " + record["file"])
    return manifest


def numeric(value):
    if value is None or value in ("", "n/a", "N/A"):
        return None
    require(isinstance(value, (int, float)) and not isinstance(value, bool), "Unexpected number: " + repr(value))
    result = Decimal(str(value))
    require(result.is_finite() and result.as_tuple().exponent >= -9, "Number cannot be represented as DECIMAL(20,9)")
    return result


def observation_status(value, year, latest, vintage_year):
    if value is None:
        return "missing"
    text = str(latest).strip()
    if not re.fullmatch(r"[0-9]{4}|0", text):
        return "unknown_cutoff"
    cutoff = int(text)
    if cutoff != 0 and year <= cutoff:
        return "actual_per_cutoff"
    if year < vintage_year:
        return "historical_staff_estimate"
    # The cutoff alone does not separate estimates and projections; retain that uncertainty.
    return "estimate_or_projection_not_separated"


def extract(path, vintage):
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    iterator = iter(workbook["Countries"].values)
    headers = list(next(iterator))
    require({"COUNTRY.ID", "INDICATOR.ID", "UNIT", "SCALE", "LATEST_ACTUAL_ANNUAL_DATA"}.issubset(headers), "Excel schema changed")
    rows, metadata = [], {}
    for excel_row, cells in enumerate(iterator, start=2):
        source = dict(zip(headers, cells))
        country = source.get("COUNTRY.ID")
        if country not in COUNTRIES or source.get("INDICATOR.ID") != CODE:
            continue
        require(country not in metadata, "Duplicate series in file " + path.name)
        require(source["UNIT"] == "Percent" and source["SCALE"] == "Units" and source["FREQUENCY"] == "Annual", "Unexpected unit, scale or frequency")
        require(str(source["PUBLICATION_DATE"]).startswith(vintage), "Publication date differs from the requested vintage")
        metadata[country] = {str(k): v for k, v in source.items() if not isinstance(k, int)}
        metadata[country].update(raw_excel_row=excel_row, vintage=vintage, raw_file=path.name)
        for year in YEARS:
            year_present = year in source
            value = numeric(source.get(year))
            rows.append(dict(vintage=vintage, country_iso3=country, country_name=COUNTRIES[country],
                             year=year, indicator=CODE, unit="Percent of GDP", value_pct_gdp=value,
                             value_state="present" if value is not None else ("empty_cell" if year_present else "year_column_absent"),
                             observation_status=observation_status(value, year, source["LATEST_ACTUAL_ANNUAL_DATA"], int(vintage[:4])),
                             latest_actual_raw=source["LATEST_ACTUAL_ANNUAL_DATA"],
                             raw_file=path.name, raw_excel_row=excel_row))
    workbook.close()
    require(set(metadata) == set(COUNTRIES), "A selected country/indicator series is entirely absent")
    return rows, metadata


def query(connection, statement):
    result = connection.execute(statement)
    columns = [field[0] for field in result.description]
    return [dict(zip(columns, row)) for row in result.fetchall()]


def compare(raw_directory: Path, destination: Path) -> None:
    raw_directory = Path(raw_directory).resolve()
    OUT = Path(destination).resolve()
    require(OUT != raw_directory and raw_directory not in OUT.parents,
            "The output directory must be outside the raw input directory")
    manifest = verify_raw(raw_directory)
    old, meta_old = extract(raw_directory / "WEOOct2025all.xlsx", "2025-10")
    new, meta_new = extract(raw_directory / "WEOOct2026all.xlsx", "2026-10")
    observations = old + new
    keys = [(r["vintage"], r["country_iso3"], r["year"], r["indicator"]) for r in observations]
    require(len(keys) == len(set(keys)) == 250, "Duplicate source keys or incomplete grid")
    metadata_audit = []
    def normalized(value):
        return " ".join(str(value or "").split())
    for country in COUNTRIES:
        for field, (old_field, new_field) in FIELDS.items():
            a, b = meta_old[country].get(old_field), meta_new[country].get(new_field)
            equal = normalized(a) == normalized(b)
            if field in BASELINE_FIELDS:
                require(equal and a is not None, "Baseline metadata differs or is incomplete: " + country + "/" + field)
            metadata_audit.append(dict(country_iso3=country, field=field,
                                       raw_field_2025=old_field, raw_field_2026=new_field,
                                       value_2025=a, value_2026=b, equal_after_whitespace=equal,
                                       baseline_field=field in BASELINE_FIELDS))
    OUT.mkdir(parents=True, exist_ok=True)
    save_csv(OUT / "weo_observations.csv", observations)
    save_csv(OUT / "metadata_comparison.csv", metadata_audit)
    save_json(OUT / "metadata_original_fields.json", {"2025-10": meta_old, "2026-10": meta_new})
    with duckdb.connect(":memory:") as connection:
        connection.read_csv(str(OUT / "weo_observations.csv"), header=True, na_values="",
                            dtype={"value_pct_gdp": "DECIMAL(20,9)", "year": "INTEGER", "latest_actual_raw": "VARCHAR"}).create_view("input_series")
        revisions = query(connection, (ROOT / "sql" / "revisions.sql").read_text())
        summary = query(connection, (ROOT / "sql" / "summary.sql").read_text())
        top_changes = query(connection, "SELECT country_iso3, country_name, year, indicator, value_2025, value_2026, revision_pp, absolute_revision_pp, status_2025, status_2026 FROM revisions WHERE revision_pp <> 0 ORDER BY absolute_revision_pp DESC, country_iso3, year LIMIT 10")
        statuses = query(connection, "SELECT vintage, observation_status, COUNT(*) AS observations FROM input_series GROUP BY vintage, observation_status ORDER BY vintage, observation_status")
    require(len(revisions) == 125, "Join lost or multiplied rows")
    source_map = {(r["vintage"], r["country_iso3"], r["year"]): r for r in observations}
    for row in revisions:
        a = source_map[("2025-10", row["country_iso3"], row["year"])]["value_pct_gdp"]
        b = source_map[("2026-10", row["country_iso3"], row["year"])]["value_pct_gdp"]
        expected = b - a if a is not None and b is not None else None
        require(row["value_2025"] == a and row["value_2026"] == b and row["revision_pp"] == expected, "SQL values or differences disagree with the Python calculation")
    save_csv(OUT / "revisions_country_year.csv", revisions)
    save_csv(OUT / "country_summary.csv", summary)
    if top_changes:
        save_csv(OUT / "top_changes.csv", top_changes)
    save_csv(OUT / "status_summary.csv", statuses)
    validation = dict(scope="WEO October 2025/2026 vintage comparison", generated_at_utc=datetime.now(timezone.utc).isoformat(),
                      python_version=platform.python_version(), duckdb_version=duckdb.__version__, openpyxl_version=openpyxl.__version__,
                      raw_files_verified=len(manifest["files"]),
                      sample_countries=COUNTRIES, years=[2000, 2024], indicator=CODE,
                      source_rows=len(observations), joined_rows=len(revisions),
                      paired_rows=sum(r["availability"] == "both" for r in revisions),
                      changed_rows=sum(r["revision_pp"] is not None and r["revision_pp"] != 0 for r in revisions),
                      unchanged_rows=sum(r["revision_pp"] == 0 for r in revisions),
                      unavailable_rows=[{k: r[k] for k in ["country_iso3", "year", "availability", "value_state_2025", "value_state_2026"]} for r in revisions if r["availability"] != "both"],
                      status_counts=statuses, baseline_metadata_equal=True,
                      instrument_coverage_detail="unresolved: 2025 field contains valuation codes; 2026 field contains instruments",
                      comparability_scope="descriptive comparison of the same WEO indicator; instrument detail not certified",
                      differences_use_decimal=True, python_sql_value_and_delta_checks=True,
                      dataset_identifiers={"2025-10": sorted({m["DATASET"] for m in meta_old.values()}), "2026-10": sorted({m["DATASET"] for m in meta_new.values()})})
    save_json(OUT / "validation.json", validation)
