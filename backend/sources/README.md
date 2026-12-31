# Sources

Figures goodfood did not make up are kept here as they were published, so that a claim of "checked" is one anybody can run. Nothing in this folder ships in the image: the application reads the catalogue in `src/goodfood/library/`, and the tests read these files to work the catalogue's figures out again.

| Folder | What it holds | Read again by |
| --- | --- | --- |
| `ciqual/` | The columns goodfood uses of the ANSES-CIQUAL food composition table 2020 (ANSES, CC BY 4.0), as `ciqual-2020.csv`, and `extract.py`, the script that took them from the workbook. | `tests/test_composition_sources.py` |
| `foodkeeper/` | The FoodKeeper data of the U.S. Department of Agriculture's Food Safety and Inspection Service, version 128, as downloaded. | `tests/test_shelf_life_sources.py` |

Where each file came from, when it was read and how its figures are taken is written at the top of `src/goodfood/library/foods.toml`, and for the composition table in `ciqual/extract.py`.
