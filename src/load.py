"""
Porte d'entrée unique des données.

Peu importe la source (CSV de démo, SQLite local, MySQL/PostgreSQL INS),
les modules suivants reçoivent TOUJOURS le même contrat :
- collecte : date, region, enqueteur_id, questionnaires_soumis [, statut]
- objectifs : region, objectif_questionnaires

Le dashboard ne « reçoit » pas un signal à chaque fiche.
Il relit la source à chaque exécution du pipeline (manuel ou cron).
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pandas as pd
import yaml

try:
    from sqlalchemy import create_engine
except ImportError:  # driver SQL distant optionnel
    create_engine = None


COLLECTE_REQUIRED = {"date", "region", "enqueteur_id", "questionnaires_soumis"}
OBJECTIFS_REQUIRED = {"region", "objectif_questionnaires"}
SOURCES_FICHIER = {"csv"}
SOURCES_SQL = {"sqlite", "mysql", "postgresql", "postgres"}


def load_config(path: str | Path = "config.yaml") -> dict:
    cfg_path = Path(path).resolve()
    with open(cfg_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    cfg["_root"] = str(cfg_path.parent)
    cfg["_config_path"] = str(cfg_path)
    return cfg


def source_type(cfg: dict) -> str:
    raw = cfg.get("source", {})
    if isinstance(raw, str):
        return raw.lower().strip()
    return str(raw.get("type", "csv")).lower().strip()


def _root(cfg: dict) -> Path:
    return Path(cfg.get("_root", ".")).resolve()


def _resolve_path(cfg: dict, relative: str | Path) -> Path:
    path = Path(relative)
    if not path.is_absolute():
        path = _root(cfg) / path
    return path


def _validate_collecte(df: pd.DataFrame) -> pd.DataFrame:
    missing = COLLECTE_REQUIRED - set(df.columns)
    if missing:
        raise ValueError(
            "Colonnes manquantes dans collecte: "
            f"{sorted(missing)}. Colonnes vues: {list(df.columns)}"
        )
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    if df["date"].isna().any():
        n_bad = int(df["date"].isna().sum())
        raise ValueError(f"{n_bad} date(s) invalide(s) dans collecte")
    df["questionnaires_soumis"] = (
        pd.to_numeric(df["questionnaires_soumis"], errors="coerce")
        .fillna(0)
        .astype(int)
    )
    df["region"] = df["region"].astype(str).str.strip()
    df["enqueteur_id"] = df["enqueteur_id"].astype(str).str.strip()
    return df


def _validate_objectifs(df: pd.DataFrame) -> pd.DataFrame:
    missing = OBJECTIFS_REQUIRED - set(df.columns)
    if missing:
        raise ValueError(
            "Colonnes manquantes dans objectifs: "
            f"{sorted(missing)}. Colonnes vues: {list(df.columns)}"
        )
    df = df.copy()
    df["objectif_questionnaires"] = pd.to_numeric(
        df["objectif_questionnaires"], errors="coerce"
    )
    if df["objectif_questionnaires"].isna().any():
        raise ValueError("Objectifs non numériques détectés")
    df["region"] = df["region"].astype(str).str.strip()
    return df


def _sql_collecte(cfg: dict) -> str:
    custom = (cfg.get("database") or {}).get("sql_collecte")
    if custom:
        return str(custom)
    table = (cfg.get("database") or {}).get("table_collecte", "collecte")
    return f"SELECT * FROM {table}"


def _sql_objectifs(cfg: dict) -> str:
    custom = (cfg.get("database") or {}).get("sql_objectifs")
    if custom:
        return str(custom)
    table = (cfg.get("database") or {}).get("table_objectifs", "objectifs")
    return f"SELECT * FROM {table}"


def _sqlite_path(cfg: dict) -> Path:
    rel = cfg.get("chemins", {}).get("sqlite", "data/server.db")
    return _resolve_path(cfg, rel)


def _read_sql(cfg: dict, sql: str) -> pd.DataFrame:
    kind = source_type(cfg)
    if kind == "sqlite":
        path = _sqlite_path(cfg)
        if not path.exists():
            raise FileNotFoundError(
                f"Base SQLite introuvable: {path}. "
                "Lance d'abord: python init_demo_db.py"
            )
        with sqlite3.connect(path) as conn:
            return pd.read_sql(sql, conn)

    if kind in {"mysql", "postgresql", "postgres"}:
        if create_engine is None:
            raise ValueError(
                "Lecture MySQL/PostgreSQL : installer "
                "`pip install sqlalchemy pymysql` (MySQL) "
                "ou `pip install sqlalchemy psycopg2-binary` (PostgreSQL)."
            )
        db_cfg = cfg.get("database") or {}
        env_name = db_cfg.get("url_env", "INS_DATABASE_URL")
        url = os.environ.get(env_name, "").strip()
        if not url:
            raise ValueError(
                f"Variable d'environnement {env_name} absente. "
                "Exemple MySQL: "
                "mysql+pymysql://user:motdepasse@serveur-ins:3306/nom_base"
            )
        engine = create_engine(url)
        with engine.connect() as conn:
            return pd.read_sql(sql, conn)

    raise ValueError(f"Source SQL inconnue: {kind}")


def load_collecte(cfg: dict) -> pd.DataFrame:
    """Charge la collecte depuis CSV ou base, puis applique le contrat."""
    kind = source_type(cfg)
    if kind in SOURCES_FICHIER:
        path = _resolve_path(cfg, cfg["chemins"]["collecte"])
        df = pd.read_csv(path)
        return _validate_collecte(df)
    if kind in SOURCES_SQL:
        return _validate_collecte(_read_sql(cfg, _sql_collecte(cfg)))
    raise ValueError(
        f"source.type inconnu: {kind!r}. "
        "Valeurs acceptées: csv, sqlite, mysql, postgresql"
    )


def load_objectifs(cfg: dict) -> pd.DataFrame:
    """Charge les objectifs depuis CSV ou base, puis applique le contrat."""
    kind = source_type(cfg)
    if kind in SOURCES_FICHIER:
        path = _resolve_path(cfg, cfg["chemins"]["objectifs"])
        df = pd.read_csv(path)
        return _validate_objectifs(df)
    if kind in SOURCES_SQL:
        return _validate_objectifs(_read_sql(cfg, _sql_objectifs(cfg)))
    raise ValueError(
        f"source.type inconnu: {kind!r}. "
        "Valeurs acceptées: csv, sqlite, mysql, postgresql"
    )
