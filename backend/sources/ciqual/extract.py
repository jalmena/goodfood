"""Take from the ANSES-CIQUAL table the columns goodfood reads, and write them beside this file as CSV.

The table is "CIQUAL food composition table 2020" by ANSES (Agence nationale de sécurité sanitaire de
l'alimentation, de l'environnement et du travail), published on 7 July 2020 under CC BY 4.0. The copy read
is the one ANSES deposited at Zenodo, https://doi.org/10.5281/zenodo.4770202, file "Table Ciqual
2020_ENG_2020 07 07.xls" (3 632 640 bytes, MD5 01427f2973146252758f54d764f85343), downloaded on
31 December 2026. The workbook itself is not kept in the repository: it is 3.6 MB and anybody can fetch it.

Its documentation says of the values: all are per 100 g of the edible part of the food; a hyphen stands for
a value that is not known and must not be taken as zero; "traces" is a content too low to quantify; and
"Protein" is total nitrogen multiplied by a factor that depends on the food group (Jones factors), while
"Protein, crude, N x 6.25" is the figure a European label carries.

The CSV keeps every food and the values exactly as the table writes them, comma decimals, hyphens and
"traces" included, so nothing is decided here. Reading them is the business of whoever uses the file.

    uv run --no-project --with xlrd python extract.py "Table Ciqual 2020_ENG_2020 07 07.xls"
"""

import csv
import hashlib
import sys
from pathlib import Path

import xlrd

#: The MD5 Zenodo publishes for the workbook. Any other file is another table.
MD5 = "01427f2973146252758f54d764f85343"
#: The columns kept, by their label in the workbook, and what they are called in the CSV.
COLUMNS = {
    "alim_code": "code",
    "alim_nom_eng": "name",
    "alim_grp_nom_eng": "group",
    "alim_ssgrp_nom_eng": "subgroup",
    "Energy, N x Jones' factor, with fibres (kcal/100g)": "energy_kcal",
    "Water (g/100g)": "water",
    "Protein (g/100g)": "protein",
    "Protein, crude, N x 6.25 (g/100g)": "protein_crude",
    "Carbohydrate (g/100g)": "carbohydrate",
    "Fat (g/100g)": "fat",
    "Sugars (g/100g)": "sugars",
    "Fibres (g/100g)": "fibres",
    "Salt (g/100g)": "salt",
}


def main(workbook: Path) -> None:
    found = hashlib.md5(workbook.read_bytes(), usedforsecurity=False).hexdigest()
    if found != MD5:
        raise SystemExit(f"{workbook.name} is not the table this was written for: its MD5 is {found}")
    sheet = xlrd.open_workbook(str(workbook)).sheet_by_name("compo")
    labels = [str(label).strip() for label in sheet.row_values(0)]
    places = [labels.index(label) for label in COLUMNS]
    target = Path(__file__).with_name("ciqual-2020.csv")
    with target.open("w", encoding="utf-8", newline="") as out:
        rows = csv.writer(out, lineterminator="\n")
        rows.writerow(COLUMNS.values())
        for number in range(1, sheet.nrows):
            cells = sheet.row_values(number)
            code = cells[places[0]]
            values = [str(int(code)) if isinstance(code, float) else str(code).strip()]
            values += [str(cells[place]).strip() for place in places[1:]]
            rows.writerow(values)
    print(f"{sheet.nrows - 1} foods written to {target.name}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
