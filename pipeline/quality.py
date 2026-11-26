"""Validate reproduced WEO results without network access or file writes.

Recompute aggregates with Decimal independently of SQL. The orchestrator
is responsible for checking every extracted cell against the raw workbooks.
"""
from __future__ import annotations

import csv
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path


PAESI = {"CAN": "Canada", "GEO": "Georgia", "GBR": "Regno Unito",
         "ESP": "Spagna", "USA": "Stati Uniti"}
INDICATORE = "GGXWDG_NGDP"
EDIZIONI = ("2025-10", "2026-10")
PERIODI = {"2000-2012": range(2000, 2013), "2013-2024": range(2013, 2025)}
# ROUND(..., 9) può differire dalla media esatta di 0,5 miliardesimi.
TOLLERANZA_MEDIE = Decimal("0.000000001")

# Valori fissi degli snapshot con manifest verificato. L'orchestratore rilegge
# tutte le celle Excel: queste ancore aggiungono riferimenti facili da spiegare.
ANCORE = [
    ("CAN", 2023, "107.711", "105.071", "-2.640", "Downward revision"),
    ("GBR", 2023, "100.354", "98.333", "-2.021", "Downward revision"),
    ("GEO", 2024, "36.095", "35.497", "-0.598", "Downward revision"),
    ("USA", 2024, "122.322", "122.334", "0.012", "Upward revision"),
    ("ESP", 2000, "57.841", "57.841", "0", "Computed zero: both source values are present"),
]


def _controlla(condizione: bool, messaggio: str) -> None:
    if not condizione:
        raise ValueError(messaggio)


def _leggi_csv(percorso: Path, colonne: set[str]) -> list[dict]:
    try:
        with percorso.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            intestazione = reader.fieldnames or []
            _controlla(len(intestazione) == len(set(intestazione)),
                       f"{percorso.name}: duplicate column names")
            _controlla(colonne.issubset(intestazione),
                       f"{percorso.name}: missing columns {sorted(colonne - set(intestazione))}")
            righe = []
            for numero, riga in enumerate(reader, start=2):
                _controlla(None not in riga and all(v is not None for v in riga.values()),
                           f"{percorso.name}: inconsistent field count at row {numero}")
                righe.append(riga)
            return righe
    except OSError as errore:
        raise ValueError(f"Cannot read {percorso}: {errore}") from errore


def _intero(testo: str, contesto: str) -> int:
    try:
        return int(testo)
    except (ValueError, TypeError) as errore:
        raise ValueError(f"{contesto}: invalid integer {testo!r}") from errore


def _numero(testo: str, contesto: str) -> Decimal | None:
    # Un campo vuoto è mancante. La stringa "0" è un numero valido.
    if not testo.strip():
        return None
    try:
        valore = Decimal(testo)
    except InvalidOperation as errore:
        raise ValueError(f"{contesto}: invalid number {testo!r}") from errore
    _controlla(valore.is_finite(), f"{contesto}: non-finite value {testo!r}")
    return valore


def _indicizza(righe: list[dict], chiave, attese: set[tuple], nome: str) -> dict:
    risultato = {}
    for riga in righe:
        chiavi = chiave(riga)
        _controlla(chiavi not in risultato, f"{nome}: duplicate key {chiavi}")
        risultato[chiavi] = riga
    mancanti = attese - risultato.keys()
    extra = risultato.keys() - attese
    _controlla(not mancanti and not extra,
               f"{nome}: missing keys {sorted(mancanti)}; unexpected keys {sorted(extra)}")
    return risultato


def valida_weo(phase2_result: Path, period_csv: Path) -> dict:
    """Validate two WEO CSVs and ten country-period aggregates.

    Accept the directory containing observations and annual revisions, plus
    the period CSV path. Return a JSON-serializable report; raise ValueError
    with the affected file, field and key on a mismatch. Never modify inputs.
    """
    phase2_result, period_csv = Path(phase2_result), Path(period_csv)
    colonne_fonte = {"vintage", "country_iso3", "country_name", "year", "indicator", "unit",
                     "value_pct_gdp", "value_state", "observation_status", "latest_actual_raw"}
    colonne_coppie = {"country_iso3", "country_name", "year", "indicator", "value_2025", "value_2026",
                      "value_state_2025", "value_state_2026", "status_2025", "status_2026",
                      "latest_actual_2025", "latest_actual_2026", "availability", "revision_pp",
                      "absolute_revision_pp", "revision_direction"}
    colonne_periodi = {"country_iso3", "country_name", "indicator", "periodo", "anni_attesi",
                       "coppie_confrontabili", "anni_senza_coppia", "revisioni_zero",
                       "revisione_media_pp", "revisione_media_assoluta_pp"}
    righe_fonte = _leggi_csv(phase2_result / "weo_observations.csv", colonne_fonte)
    righe_coppie = _leggi_csv(phase2_result / "revisions_country_year.csv", colonne_coppie)
    righe_periodi = _leggi_csv(period_csv, colonne_periodi)

    chiavi_coppie = {(p, a, INDICATORE) for p in PAESI for a in range(2000, 2025)}
    chiavi_fonte = {(e, *k) for e in EDIZIONI for k in chiavi_coppie}
    fonti = _indicizza(righe_fonte,
                       lambda r: (r["vintage"], r["country_iso3"], _intero(r["year"], "fonte/year"), r["indicator"]),
                       chiavi_fonte, "weo_observations.csv")
    coppie = _indicizza(righe_coppie,
                        lambda r: (r["country_iso3"], _intero(r["year"], "confronto/year"), r["indicator"]),
                        chiavi_coppie, "revisions_country_year.csv")
    gruppi_attesi = {(p, INDICATORE, periodo) for p in PAESI for periodo in PERIODI}
    periodi = _indicizza(righe_periodi,
                         lambda r: (r["country_iso3"], r["indicator"], r["periodo"]),
                         gruppi_attesi, period_csv.name)

    valori = {}
    for chiave, riga in fonti.items():
        edizione, paese, anno, _ = chiave
        contesto = f"weo_observations.csv {chiave}"
        valore = _numero(riga["value_pct_gdp"], contesto + "/value_pct_gdp")
        mancante = paese == "USA" and anno == 2000
        _controlla((valore is None) == mancante, contesto + ": unexpected missing value, or USA 2000 is populated")
        _controlla(riga["country_name"] == PAESI[paese] and riga["unit"] == "Percent of GDP",
                   contesto + ": unexpected country name or unit")
        _controlla(riga["value_state"] == ("empty_cell" if mancante else "present"),
                   contesto + ": inconsistent cell classification")
        _controlla(riga["observation_status"] == ("missing" if mancante else "actual_per_cutoff"),
                   contesto + ": observation status differs from the snapshot")
        _controlla(riga["latest_actual_raw"] == ("2024" if edizione == "2025-10" else "2025"),
                   contesto + ": cutoff differs from the snapshot")
        valori[chiave] = valore

    differenze = {}
    for chiave, riga in coppie.items():
        paese, anno, indicatore = chiave
        contesto = f"revisions_country_year.csv {chiave}"
        precedente = valori[("2025-10", *chiave)]
        recente = valori[("2026-10", *chiave)]
        presente = precedente is not None and recente is not None
        differenza = recente - precedente if presente else None
        differenze[chiave] = differenza
        attesi = {"value_2025": precedente, "value_2026": recente,
                  "revision_pp": differenza,
                  "absolute_revision_pp": abs(differenza) if presente else None}
        for campo, atteso in attesi.items():
            effettivo = _numero(riga[campo], contesto + "/" + campo)
            _controlla(effettivo == atteso,
                       f"{contesto}/{campo}: expected {atteso}, found {effettivo}")
        _controlla(riga["country_name"] == PAESI[paese], contesto + ": unexpected country name")
        _controlla(riga["availability"] == ("both" if presente else "neither"),
                   contesto + ": incorrect availability: NULL and zero are not equivalent")
        direzione = ("not_computable" if differenza is None else "upward" if differenza > 0
                     else "downward" if differenza < 0 else "unchanged")
        _controlla(riga["revision_direction"] == direzione, contesto + ": inconsistent revision direction")
        for anno_edizione, edizione in ((2025, "2025-10"), (2026, "2026-10")):
            fonte = fonti[(edizione, paese, anno, indicatore)]
            for base, originale in (("value_state", "value_state"), ("status", "observation_status"),
                                    ("latest_actual", "latest_actual_raw")):
                campo = f"{base}_{anno_edizione}"
                _controlla(riga[campo] == fonte[originale], contesto + "/" + campo + ": differs from the source")

    confrontabili = sum(d is not None for d in differenze.values())
    non_zero = sum(d is not None and d != 0 for d in differenze.values())
    zero = sum(d == 0 for d in differenze.values())
    _controlla((confrontabili, non_zero, zero) == (124, 71, 53),
               f"Unexpected snapshot totals: coppie={confrontabili}, nonzero={non_zero}, zero={zero}")

    ancore_verificate = []
    for paese, anno, vecchio, nuovo, delta, nota in ANCORE:
        chiave = (paese, anno, INDICATORE)
        attesi = tuple(Decimal(v) for v in (vecchio, nuovo, delta))
        effettivi = (valori[("2025-10", *chiave)], valori[("2026-10", *chiave)], differenze[chiave])
        _controlla(effettivi == attesi, f"Anchor {chiave}: expected {attesi}, found {effettivi}")
        ancore_verificate.append({"country_iso3": paese, "year": anno,
                                  "value_2025": vecchio, "value_2026": nuovo, "revision_pp": delta, "nota": nota})

    aggregati_verificati = []
    for chiave, riga in sorted(periodi.items()):
        paese, indicatore, periodo = chiave
        contesto = f"{period_csv.name} {chiave}"
        anni = PERIODI[periodo]
        revisioni = [differenze[(paese, anno, indicatore)] for anno in anni]
        numeri = [d for d in revisioni if d is not None]
        conteggi = {"anni_attesi": len(anni), "coppie_confrontabili": len(numeri),
                    "anni_senza_coppia": len(anni) - len(numeri), "revisioni_zero": sum(d == 0 for d in numeri)}
        _controlla(riga["country_name"] == PAESI[paese], contesto + ": unexpected country name")
        for campo, atteso in conteggi.items():
            effettivo = _intero(riga[campo], contesto + "/" + campo)
            _controlla(effettivo == atteso,
                       f"{contesto}/{campo}: expected {atteso}, found {effettivo}")
        with localcontext() as contesto_decimale:
            contesto_decimale.prec = 40
            medie = {"revisione_media_pp": sum(numeri, Decimal(0)) / len(numeri),
                     "revisione_media_assoluta_pp": sum((abs(d) for d in numeri), Decimal(0)) / len(numeri)}
            for campo, atteso in medie.items():
                effettivo = _numero(riga[campo], contesto + "/" + campo)
                _controlla(effettivo is not None and abs(effettivo - atteso) <= TOLLERANZA_MEDIE,
                           f"{contesto}/{campo}: expected approximately {atteso}, found {effettivo}")
        aggregati_verificati.append({"country_iso3": paese, "indicator": indicatore, "periodo": periodo,
                                     **conteggi, **{campo: str(valore) for campo, valore in medie.items()}})

    return {"esito": "ok", "chiavi_osservazioni_verificate": len(fonti),
            "chiavi_confronto_verificate": len(coppie), "coppie_confrontabili": confrontabili,
            "revisioni_non_zero": non_zero, "revisioni_zero": zero,
            "gruppi_periodo_verificati": len(periodi), "tolleranza_medie_pp": str(TOLLERANZA_MEDIE),
            "mancanti": [{"country_iso3": "USA", "year": 2000, "indicator": INDICATORE,
                           "availability": "neither", "nota": "Missing in both editions; the revision remains NULL"}],
            "ancore_verificate": ancore_verificate, "aggregati_verificati": aggregati_verificati}
