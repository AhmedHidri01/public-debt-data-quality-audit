"""Export the three Tableau sources using the validated Phase 4 schemas."""

import csv
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

YEARS = range(2000, 2025)
COUNTRIES_WEO = {"CAN", "ESP", "GBR", "GEO", "USA"}
COUNTRIES_COVERAGE = COUNTRIES_WEO | {"AUS", "CHE", "SGP"}
INDICATOR = "GGXWDG_NGDP"
DETAIL = "revisioni_weo_paese_anno.csv"
PERIOD = "revisioni_weo_paese_periodo.csv"
COVERAGE = "copertura_wdi_weo_paese_anno.csv"
AVAILABILITY_WEO = {"both": "Entrambe", "only_2025": "Solo ottobre 2025",
                    "only_2026": "Solo ottobre 2026", "neither": "Nessuna"}
AVAILABILITY_COVERAGE = {"both": "Entrambe", "wdi_only": "Solo WDI",
                         "weo_only": "Solo WEO", "neither": "Nessuna"}
DIRECTIONS = {"upward": "Positiva", "downward": "Negativa",
              "unchanged": "Zero", "not_computable": "Mancante"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream, strict=True))
    require(rows and all(None not in row and None not in row.values() for row in rows), f"CSV irregolare: {path}")
    return rows


def write_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def decimal(value):
    return None if value == "" else Decimal(value)


def decimal_text(value):
    number = decimal(value)
    if number is None:
        return ""
    require(number.is_finite(), f"Valore non finito: {value}")
    if not number:
        return "0"
    return format(number.normalize(), "f")


def period_for(year):
    return "2000-2012" if int(year) <= 2012 else "2013-2024"


def dimensions(row):
    return {"paese_iso3": row["country_iso3"], "paese": row["country_name"]}


def make_detail(rows):
    return [{**dimensions(r), "anno_riferimento": r["year"], "periodo": period_for(r["year"]),
             "indicatore_weo": r["indicator"], "weo_ott2025_pct_pil": decimal_text(r["value_2025"]),
             "weo_ott2026_pct_pil": decimal_text(r["value_2026"]), "revisione_pp": decimal_text(r["revision_pp"]),
             "revisione_assoluta_pp": decimal_text(r["absolute_revision_pp"]),
             "direzione_revisione": DIRECTIONS[r["revision_direction"]],
             "disponibilita_edizioni": AVAILABILITY_WEO[r["availability"]]} for r in rows]


def make_period(rows, detail):
    groups = defaultdict(list)
    for row in detail:
        groups[row["paese_iso3"], row["periodo"]].append(row)
    output = []
    for r in rows:
        group = groups[r["country_iso3"], r["periodo"]]
        output.append({**dimensions(r), "periodo": r["periodo"], "indicatore_weo": r["indicator"],
                       "anni_attesi": r["anni_attesi"],
                       "anni_con_weo_ott2025": str(sum(x["weo_ott2025_pct_pil"] != "" for x in group)),
                       "anni_con_weo_ott2026": str(sum(x["weo_ott2026_pct_pil"] != "" for x in group)),
                       "coppie_confrontabili": r["coppie_confrontabili"],
                       "revisioni_pari_a_zero": r["revisioni_zero"], "anni_senza_coppia": r["anni_senza_coppia"],
                       "revisione_media_pp": decimal_text(r["revisione_media_pp"]),
                       "revisione_media_assoluta_pp": decimal_text(r["revisione_media_assoluta_pp"])})
    return output


def make_coverage(rows):
    flags = {"True": "1", "False": "0"}
    return [{**dimensions(r), "anno_riferimento": r["year"],
             "wdi_presente": flags[r["wdi_available"]], "weo_presente": flags[r["weo_available"]],
             "entrambe_presenti": flags[r["both_available"]],
             "disponibilita_fonti": AVAILABILITY_COVERAGE[r["availability"]]} for r in rows]


def grid(rows, countries, label):
    keys = [(r["paese_iso3"], int(r["anno_riferimento"])) for r in rows]
    require(len(keys) == len(set(keys)) and set(keys) == {(c, y) for c in countries for y in YEARS},
            f"Chiavi duplicate, mancanti o inattese in {label}")


def verify(staging, phase3, coverage_phase3):
    annual, periods, coverage = [read_rows(staging / name) for name in (DETAIL, PERIOD, COVERAGE)]
    grid(annual, COUNTRIES_WEO, DETAIL)
    grid(coverage, COUNTRIES_COVERAGE, COVERAGE)
    groups = defaultdict(list)
    combinations = {(True, True): "Entrambe", (True, False): "Solo ottobre 2025",
                    (False, True): "Solo ottobre 2026", (False, False): "Nessuna"}
    for row in annual:
        a, b, delta, magnitude = (decimal(row[k]) for k in ("weo_ott2025_pct_pil", "weo_ott2026_pct_pil", "revisione_pp", "revisione_assoluta_pp"))
        expected = b - a if a is not None and b is not None else None
        direction = "Mancante" if expected is None else "Positiva" if expected > 0 else "Negativa" if expected < 0 else "Zero"
        key = (row["paese_iso3"], row["anno_riferimento"])
        require(delta == expected and magnitude == (abs(expected) if expected is not None else None), f"Revisione incoerente {key}")
        require(row["direzione_revisione"] == direction and row["disponibilita_edizioni"] == combinations[a is not None, b is not None], f"Categorie incoerenti {key}")
        require(row["periodo"] == period_for(row["anno_riferimento"]) and row["indicatore_weo"] == INDICATOR, f"Periodo o indicatore inatteso {key}")
        groups[row["paese_iso3"], row["periodo"]].append(row)

    directions = Counter(r["direzione_revisione"] for r in annual)
    missing = [(r["paese_iso3"], r["anno_riferimento"]) for r in annual if r["revisione_pp"] == ""]
    require(missing == [("USA", "2000")], f"Combinazioni senza revisione inattese: {missing}")
    require(all(r["revisione_pp"] == "0" for r in annual if r["direzione_revisione"] == "Zero"), "Una revisione zero non è codificata come 0")
    keys = [(r["paese_iso3"], r["periodo"]) for r in periods]
    require(len(keys) == len(set(keys)) and set(keys) == set(groups), "Chiavi paese-periodo diverse dal dettaglio")
    for row in periods:
        key = row["paese_iso3"], row["periodo"]
        group = groups[key]
        deltas = [Decimal(r["revisione_pp"]) for r in group if r["revisione_pp"] != ""]
        counts = (len(group), sum(r["weo_ott2025_pct_pil"] != "" for r in group),
                  sum(r["weo_ott2026_pct_pil"] != "" for r in group), len(deltas),
                  sum(d == 0 for d in deltas), len(group) - len(deltas))
        fields = ("anni_attesi", "anni_con_weo_ott2025", "anni_con_weo_ott2026", "coppie_confrontabili", "revisioni_pari_a_zero", "anni_senza_coppia")
        require(tuple(int(row[f]) for f in fields) == counts, f"Conteggi incoerenti per {key}")
        for field, mean in [("revisione_media_pp", sum(deltas) / len(deltas)),
                            ("revisione_media_assoluta_pp", sum(map(abs, deltas)) / len(deltas))]:
            require(abs(Decimal(row[field]) - mean) <= Decimal("0.0000000005"), f"Media incoerente per {key}: {field}")

    actual = (len(annual), len(annual) - len(missing), directions["Positiva"] + directions["Negativa"], directions["Zero"], len(periods))
    expected = tuple(phase3[k] for k in ("chiavi_confronto_verificate", "coppie_confrontabili", "revisioni_non_zero", "revisioni_zero", "gruppi_periodo_verificati"))
    require(actual == expected == (125, 124, 71, 53, 10), f"Conteggi WEO divergenti: export {actual}, Fase 3 {expected}")

    cover_labels = {("1", "1"): "Entrambe", ("1", "0"): "Solo WDI", ("0", "1"): "Solo WEO", ("0", "0"): "Nessuna"}
    for row in coverage:
        label = cover_labels[row["wdi_presente"], row["weo_presente"]]
        require(row["disponibilita_fonti"] == label and row["entrambe_presenti"] == ("1" if label == "Entrambe" else "0"), f"Copertura incoerente: {row}")
    cover_counts = Counter(r["disponibilita_fonti"] for r in coverage)
    require((len(coverage), cover_counts["Entrambe"]) == (coverage_phase3["expected_country_years"], coverage_phase3["paired_country_years"]), "Coverage totals differ from the coverage audit")
    missing_counts = {record["source"]: record["missing"] for record in coverage_phase3["missing_values_by_source"]}
    require(sum(r["wdi_presente"] == "0" for r in coverage) == missing_counts["WDI"] and
            sum(r["weo_presente"] == "0" for r in coverage) == missing_counts["WEO"], "Missing coverage counts differ from the coverage audit")
    usa = next(r for r in annual if (r["paese_iso3"], r["anno_riferimento"]) == ("USA", "2000"))
    require(all(usa[f] == "" for f in ("weo_ott2025_pct_pil", "weo_ott2026_pct_pil", "revisione_pp", "revisione_assoluta_pp")), "USA 2000 deve avere quattro misure vuote")
    return {
        "dettaglio_weo": {"righe": actual[0], "revisioni_calcolabili": actual[1], "revisioni_diverse_da_zero": actual[2],
                          "revisioni_pari_a_zero": actual[3], "direzioni": dict(directions), "senza_coppia": [{"paese_iso3": "USA", "anno_riferimento": 2000}]},
        "riepilogo_weo": {"gruppi_paese_periodo": actual[4], "medie_verificate": 2 * len(periods)},
        "copertura_wdi_weo": {"righe": len(coverage), "wdi_presente": sum(int(r["wdi_presente"]) for r in coverage),
                              "weo_presente": sum(int(r["weo_presente"]) for r in coverage), "disponibilita": dict(cover_counts)},
    }


def export(coverage_dir: Path, revision_dir: Path, periods_csv: Path, destination: Path, revision_checks, coverage_checks):
    detail = make_detail(read_rows(revision_dir / "revisions_country_year.csv"))
    periods = make_period(read_rows(periods_csv), detail)
    coverage = make_coverage(read_rows(coverage_dir / "availability_country_year.csv"))
    destination.mkdir()
    for name, rows in ((DETAIL, detail), (PERIOD, periods), (COVERAGE, coverage)):
        write_rows(destination / name, rows)
        require(read_rows(destination / name) == rows, f"CSV round trip changed values in {name}")
    return verify(destination, revision_checks, coverage_checks)
