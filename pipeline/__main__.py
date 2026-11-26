"""Command line for preparing source files and running the audit locally."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from .inputs import RAW, ROOT, check_manifest, prepare, read_json, write_json


def analyse():
    import duckdb

    from .coverage import audit
    from .quality import valida_weo
    from .revisions import compare
    from .tableau_export import export, write_rows

    manifest = check_manifest()
    destination = ROOT / "data" / "processed"
    if destination.exists():
        raise ValueError("data/processed already exists. Move it aside to run again while keeping the previous results.")

    with TemporaryDirectory(dir=destination.parent, prefix=".audit-") as tmp:
        stage = Path(tmp) / "processed"
        stage.mkdir()
        coverage_dir, revision_dir = stage / "coverage", stage / "revisions"
        audit(RAW, coverage_dir)
        compare(RAW, revision_dir)

        periods_csv = revision_dir / "revisions_by_country_period.csv"
        with duckdb.connect(":memory:") as con:
            con.read_csv(str(revision_dir / "revisions_country_year.csv"), header=True, na_values="",
                         dtype={"year": "INTEGER", "revision_pp": "DECIMAL(20,9)",
                                "absolute_revision_pp": "DECIMAL(20,9)"}).create_view("revisions")
            result = con.execute((ROOT / "pipeline/sql/revisions_by_period.sql").read_text(encoding="utf-8"))
            columns = [field[0] for field in result.description]
            write_rows(periods_csv, [dict(zip(columns, row)) for row in result.fetchall()])

        coverage_checks = read_json(coverage_dir / "validation.json")
        if manifest["reference_match"] and (coverage_checks["expected_country_years"], coverage_checks["paired_country_years"]) != (200, 197):
            raise ValueError("Coverage does not match the original WDI snapshot: expected 197 shared observations out of 200.")
        revision_checks = valida_weo(revision_dir, periods_csv)
        tableau_checks = export(coverage_dir, revision_dir, periods_csv, stage / "tableau",
                                revision_checks, coverage_checks)
        write_json(stage / "quality_report.json", {"status": "passed", "reference_input_match": manifest["reference_match"],
                   "wdi_lastupdated": coverage_checks["wdi_lastupdated"], "tableau_exports": tableau_checks})
        stage.rename(destination)

    print(f"Coverage: {coverage_checks['paired_country_years']}/{coverage_checks['expected_country_years']} country-year pairs (WDI {coverage_checks['wdi_lastupdated']}).")
    print(f"WEO: {revision_checks['coppie_confrontabili']}/{revision_checks['chiavi_confronto_verificate']} comparable, "
          f"{revision_checks['revisioni_non_zero']} nonzero, {revision_checks['revisioni_zero']} zero.")
    print("Quality checks passed. See data/processed/quality_report.json and data/processed/tableau/.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    register = commands.add_parser("prepare", help="Register the five source files from a local folder")
    register.add_argument("--from-dir", required=True, type=Path)
    commands.add_parser("run", help="Reproduce the audit and Tableau CSVs offline")
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            manifest = prepare(args.from_dir)
            if manifest["reference_match"]:
                print("Registered five source files. All match the reference snapshot.")
            else:
                print("Registered five source files. One or more WDI responses differ from the reference snapshot.")
        else:
            analyse()
    except (OSError, ValueError) as error:
        parser.exit(1, f"Audit failed: {error}\n")


if __name__ == "__main__":
    main()
