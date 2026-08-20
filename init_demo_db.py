"""
Crée une mini-base SQLite qui simule le serveur INS.

Les questionnaires « arrivent » dans des tables SQL.
Le pipeline les lit ensuite tout seul (plus besoin de recharger un CSV à la main).

Usage :
    python init_demo_db.py
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent


def main(config_path: str = "config.yaml") -> None:
    cfg = yaml.safe_load((ROOT / config_path).read_text(encoding="utf-8"))
    collecte_csv = ROOT / cfg["chemins"]["collecte"]
    objectifs_csv = ROOT / cfg["chemins"]["objectifs"]
    db_path = ROOT / cfg["chemins"].get("sqlite", "data/server.db")
    db_path.parent.mkdir(parents=True, exist_ok=True)

    collecte = pd.read_csv(collecte_csv, parse_dates=["date"])
    objectifs = pd.read_csv(objectifs_csv)

    if db_path.exists():
        db_path.unlink()

    with sqlite3.connect(db_path) as conn:
        collecte.to_sql("collecte", conn, index=False, if_exists="replace")
        objectifs.to_sql("objectifs", conn, index=False, if_exists="replace")

    print(f"Mini-serveur créé : {db_path}")
    print(f"  table collecte  : {len(collecte)} lignes")
    print(f"  table objectifs : {len(objectifs)} lignes")
    print("Dans config.yaml, mets :  source.type: sqlite")
    print("Puis : python run_pipeline.py")


if __name__ == "__main__":
    main()
