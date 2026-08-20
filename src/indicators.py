"""Calcul des indicateurs de suivi de collecte."""

from __future__ import annotations

from datetime import datetime

import pandas as pd


def resume_national(
    collecte: pd.DataFrame,
    objectifs: pd.DataFrame,
    date_ref: datetime | None = None,
) -> dict:
    """Indicateurs globaux à une date de référence (défaut: max date des données)."""
    if date_ref is None:
        date_ref = collecte["date"].max()
    subset = collecte[collecte["date"] <= date_ref]
    soumis = int(subset["questionnaires_soumis"].sum())
    objectif = int(objectifs["objectif_questionnaires"].sum())
    taux = soumis / objectif if objectif else 0.0
    return {
        "date_ref": pd.Timestamp(date_ref).strftime("%Y-%m-%d"),
        "soumis": soumis,
        "objectif": objectif,
        "taux": taux,
        "reste": max(objectif - soumis, 0),
    }


def taux_par_region(
    collecte: pd.DataFrame,
    objectifs: pd.DataFrame,
    date_ref: datetime | None = None,
    seuil_alerte: float = 0.70,
) -> pd.DataFrame:
    """Taux de réalisation par région + drapeau d'alerte."""
    if date_ref is None:
        date_ref = collecte["date"].max()
    subset = collecte[collecte["date"] <= date_ref]
    agg = (
        subset.groupby("region", as_index=False)["questionnaires_soumis"]
        .sum()
        .rename(columns={"questionnaires_soumis": "soumis"})
    )
    out = objectifs.merge(agg, on="region", how="left")
    out["soumis"] = out["soumis"].fillna(0).astype(int)
    out["taux"] = out["soumis"] / out["objectif_questionnaires"]
    out["reste"] = (out["objectif_questionnaires"] - out["soumis"]).clip(lower=0)
    out["alerte"] = out["taux"] < seuil_alerte
    out["statut"] = out["alerte"].map({True: "En retard", False: "Dans les clous"})
    return out.sort_values("taux")


def evolution_quotidienne(
    collecte: pd.DataFrame,
    date_ref: datetime | None = None,
) -> pd.DataFrame:
    """Soumissions quotidiennes et cumul national."""
    if date_ref is None:
        date_ref = collecte["date"].max()
    subset = collecte[collecte["date"] <= date_ref]
    daily = (
        subset.groupby("date", as_index=False)["questionnaires_soumis"]
        .sum()
        .rename(columns={"questionnaires_soumis": "soumis_jour"})
        .sort_values("date")
    )
    daily["soumis_cumul"] = daily["soumis_jour"].cumsum()
    return daily


def performance_enqueteurs(
    collecte: pd.DataFrame,
    date_ref: datetime | None = None,
    jours_inactivite: int = 3,
) -> pd.DataFrame:
    """Bilan par enquêteur + détection d'inactivité récente."""
    if date_ref is None:
        date_ref = collecte["date"].max()
    date_ref = pd.Timestamp(date_ref)
    subset = collecte[collecte["date"] <= date_ref].copy()

    totals = (
        subset.groupby(["region", "enqueteur_id"], as_index=False)
        .agg(
            soumis=("questionnaires_soumis", "sum"),
            jours_actifs=("questionnaires_soumis", lambda s: int((s > 0).sum())),
        )
    )

    actifs = subset[subset["questionnaires_soumis"] > 0]
    last = (
        actifs.groupby("enqueteur_id", as_index=False)["date"]
        .max()
        .rename(columns={"date": "derniere_soumission"})
    )
    out = totals.merge(last, on="enqueteur_id", how="left")
    out["jours_depuis_activite"] = (
        date_ref - out["derniere_soumission"]
    ).dt.days
    out["jours_depuis_activite"] = out["jours_depuis_activite"].fillna(999).astype(int)
    out["inactif"] = out["jours_depuis_activite"] >= jours_inactivite
    out["alerte"] = out["inactif"].map(
        {True: "Inactivité", False: "Actif"}
    )
    return out.sort_values(["inactif", "soumis"], ascending=[False, True])


def regions_en_alerte(taux_region: pd.DataFrame) -> pd.DataFrame:
    return taux_region[taux_region["alerte"]].copy()
