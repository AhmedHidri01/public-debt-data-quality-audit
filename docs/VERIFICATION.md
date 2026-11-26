# Local verification

Verified on November 26, 2026 in a clean copy of the repository candidate on macOS with Python 3.12.14. A fresh virtual environment installed DuckDB 2.0.0, openpyxl 3.1.5 and et-xmlfile 2.0.0. The five historical input files were copied into `inputs/` and registered with the README command. All five matched their reference SHA-256 fingerprints. The analysis ran offline.

| Check run | Outcome |
|---|---|
| Coverage and WEO analysis | 197/200 WDI–WEO shared observations. 124/125 WEO pairs, 71 nonzero revisions, 53 exact zeros and ten country-period groups. |
| Comparison to the validated delivery | The coverage and annual revision tables match the Phase 3 versions byte for byte. All three regenerated Tableau CSVs match the Phase 4 exports byte for byte. |
| Pinned WEO file altered | `prepare` exited with an error and left no raw snapshot. |
| Registered WDI file altered | `run` detected a hash mismatch and left no processed results. |
| Different input bytes from WDI | Adding whitespace to a valid WDI response exercised the nonreference branch. Registration and analysis passed and the result recorded `reference_input_match: false`. |
| Rerun with output already present | The command rejected the destination. All prior result files kept their hashes. |
| Tableau structure | Verified two relative CSV paths against actual generated files. Compared worksheet, dashboard and calculation definitions with the original 2026.3.2 workbook. The copy keeps six worksheets and one dashboard. |
| Git exclusions and historical files | Git ignored local data, packages, extracts, recovery files and the virtual environment. The 142 inventoried files from earlier phases kept their hashes. |

## Before publication

- Open the workbook with the generated CSVs in the Tableau edition intended for review. Verify that the dashboard renders and that its filters respond. The native smoke test stopped at a Tableau interface timeout. The workbook was checked at the XML and data-source level.
- Pick a license for the original project code if public reuse is desired. Provider terms continue to govern the data. Review attribution in the dashboard before sharing a packaged workbook or publishing it to Tableau Public. [Data sources and reuse](DATA_SOURCES.md)

The current WDI endpoints were used as documented source references. The reproduction test used the historical files and the whitespace test exercised a checksum difference. It did not measure changes in a newly downloaded WDI release.
