"""Crée un extrait .hyper par source (Tableau Public refuse les connexions directes aux CSV).

Usage : python tableau/extraits.py   (Hyper API : pip install tableauhyperapi pandas)
"""
from pathlib import Path

import pandas as pd
from tableauhyperapi import (Connection, CreateMode, HyperProcess, Inserter, SqlType, TableDefinition, TableName,
                             Telemetry)

sys_path = Path(__file__).resolve().parent
import sys; sys.path.insert(0, str(sys_path))
from generer_twb import DATA, SOURCES  # noqa: E402

TYPES = {"string": SqlType.text(), "integer": SqlType.big_int(), "real": SqlType.double(), "date": SqlType.date(),
         "boolean": SqlType.bool()}
sortie = sys_path / "extraits"
sortie.mkdir(exist_ok=True)
with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hyper:
    for nom, (fichier, cols, _) in SOURCES.items():
        df = pd.read_csv(Path(DATA) / fichier, dtype={c: str for c, t, _ in cols if t == "string"})
        for c, t, _ in cols:
            if t == "date":
                df[c] = pd.to_datetime(df[c]).dt.date
        table = TableDefinition(TableName("Extract", "Extract"), [TableDefinition.Column(c, TYPES[t]) for c, t, _ in cols])
        with Connection(hyper.endpoint, sortie / f"{nom}.hyper", CreateMode.CREATE_AND_REPLACE) as cx:
            cx.catalog.create_schema("Extract")
            cx.catalog.create_table(table)
            with Inserter(cx, table) as ins:
                ins.add_rows([[None if pd.isna(v) else (int(v) if t == "integer" else v) for v, (_, t, _) in zip(r, cols)]
                              for r in df[[c for c, _, _ in cols]].itertuples(index=False)])
                ins.execute()
        print(nom, len(df))
