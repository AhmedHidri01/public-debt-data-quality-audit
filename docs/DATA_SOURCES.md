# Data sources and reuse

This repository contains code, documentation and compact verified results. The original datasets, generated tables, CSV exports and packaged Tableau files stay local to keep the repository lightweight and make provenance explicit. The IMF statistical-data provisions govern any future distribution of WEO data. Any license chosen for the project code applies separately from the providers' terms.

## Official inputs

Download the inputs **manually** from the official links below and preserve the exact filenames. `sources.json` records the URLs, source metadata and hashes. The README covers local setup and execution. [Input manifest](../sources.json) · [README](../README.md)

| Exact filename | Official download |
|---|---|
| `WEOOct2025all.xlsx` | [IMF WEO, October 2025](https://data.imf.org/-/media/iData/External-Storage/Documents/5661B7CB2FCC4A56866765D4281AEF01/en/WEOOct2025all.xlsx) |
| `WEOOct2026all.xlsx` | [IMF WEO, October 2026](https://data.imf.org/-/media/iData/External-Storage/Documents/0FA3DC49A04D446E9D69DBEB29979E1C/en/WEOOct2026all.xlsx) |
| `wdi_observations.json` | [World Bank WDI: GC.DOD.TOTL.GD.ZS, 2000–2024](https://api.worldbank.org/v2/country/all/indicator/GC.DOD.TOTL.GD.ZS?format=json&date=2000:2024&source=2&per_page=20000) |
| `wdi_countries.json` | [World Bank country metadata](https://api.worldbank.org/v2/country?format=json&per_page=400) |
| `wdi_sample_fiscal_metadata.json` | [World Bank fiscal accounting metadata for the sample](https://api.worldbank.org/v2/sources/2/country/CAN;CHE;ESP;GBR;USA;GEO;SGP;AUS/metatypes/GovernmentAccountingconcept/metadata?format=json) |

The WEO indicator is `GGXWDG_NGDP`: general government gross debt, percent of GDP. WDI `GC.DOD.TOTL.GD.ZS` concerns central government debt. The institutional scopes differ, so simultaneous availability does not establish comparability or identify statistical errors.

WDI is a live source: downloading the same URL later can produce different bytes and revised values. Exact reproduction of the November 18, 2026 results requires the saved historical snapshot. A matching hash verifies the archived WEO files' identity; it does not certify statistical accuracy. If an official release is replaced, retain the original expected hash and document the new acquisition rather than claiming an exact match.

## IMF conditions

The IMF terms, checked November 26, 2026, cover WEO and GFS in their statistical-data provisions. These allow distribution and derivative works with attribution, accurate reproduction, disclosure of material transformations and communication of the terms to recipients. Restrictions on automated bulk downloading still apply. Potential commercial reuse requires contacting the IMF. [IMF Copyright and Usage](https://www.imf.org/en/About/copyright-and-terms) · [WEO disclaimer](https://www.imf.org/en/Publications/WEO/weo-database/Disclaimer)

Suggested attribution: **Source: International Monetary Fund, World Economic Outlook Database, October 2025 and October 2026 editions.** Link to the [official dataset](https://data.imf.org/en/datasets/IMF.RES:WEO). State that selection, reshaping and revision calculations are this project's work and imply no IMF endorsement.

## World Bank conditions

The indicator metadata labels the series **CC BY 4.0** and identifies **IMF Government Finance Statistics Yearbook and data files** as its source. The World Bank dataset terms require attribution to the World Bank and its providers and preserve exceptions for third-party data. [Indicator metadata](https://databank.worldbank.org/metadataglossary/world-development-indicators/series/GC.DOD.TOTL.GD.ZS) · [World Bank dataset terms](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets)

Suggested attribution: **The World Bank: World Development Indicators, GC.DOD.TOTL.GD.ZS; source: International Monetary Fund, Government Finance Statistics Yearbook and data files; CC BY 4.0.** Include the indicator and terms links and identify transformations.

A [Tableau packaged workbook](https://help.tableau.com/current/pro/desktop/en-us/save_savework_packagedworkbooks.htm) includes copies of local data or extracts. Sharing one therefore redistributes its embedded data. This project keeps such artifacts local and regenerates outputs locally rather than including them in the public repository.
