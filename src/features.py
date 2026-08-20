"""
Construction des "features" (variables d'entrée du modèle ML).

Pourquoi cette étape ?
---------------------
Un modèle ML (arbre, MLP…) ne lit pas les CSV bruts ligne par ligne.
Il a besoin d'un tableau où **chaque ligne = une entité à juger**
(ex. un enquêteur) et **chaque colonne = un indicateur chiffré**.

Ici on transforme l'historique de collecte en profils enquêteur / région.
"""

from __future__ import annotations

from datetime import datetime

import pandas as pd


FEATURE_COLS_ENQ = [
    "soumis_total",
    "jours_actifs",
    "moyenne_par_jour_actif",
    "std_quotidien",
    "part_jours_zero",
    "jours_depuis_activite",
    "ecart_vs_moyenne_region",
]


def features_enqueteurs(
    collecte: pd.DataFrame,
    date_ref: datetime | None = None,
) -> pd.DataFrame:
    """
    Une ligne = un enquêteur.

    Features (ce que le modèle verra) :
    - soumis_total              : volume total soumis
    - jours_actifs              : jours avec au moins 1 fiche
    - moyenne_par_jour_actif    : "vitesse" (fiches / jour actif)
    - std_quotidien             : irrégularité du rythme (écart-type)
    - part_jours_zero           : part des jours sans soumission (0–1)
    - jours_depuis_activite     : inactivité récente
    - ecart_vs_moyenne_region   : (soumis - moyenne régionale) / moyenne
                                  → négatif = en dessous des collègues
    """
    if date_ref is None:
        date_ref = collecte["date"].max()
    date_ref = pd.Timestamp(date_ref)
    subset = collecte[collecte["date"] <= date_ref].copy()

    # Grille enquêteur × tous les jours de la période
    # pour mesurer aussi les jours à zéro (pas seulement les jours présents).
    jours = pd.date_range(subset["date"].min(), date_ref, freq="D")
    enqs = subset[["region", "enqueteur_id"]].drop_duplicates()
    grille = (
        enqs.assign(_k=1)
        .merge(pd.DataFrame({"date": jours, "_k": 1}), on="_k")
        .drop(columns="_k")
    )
    daily = (
        subset.groupby(["enqueteur_id", "date"], as_index=False)["questionnaires_soumis"]
        .sum()
    )
    grille = grille.merge(daily, on=["enqueteur_id", "date"], how="left")
    grille["questionnaires_soumis"] = grille["questionnaires_soumis"].fillna(0)

    rows = []
    for (region, eid), g in grille.groupby(["region", "enqueteur_id"]):
        vals = g["questionnaires_soumis"]
        jours_actifs = int((vals > 0).sum())
        soumis = int(vals.sum())
        moyenne = soumis / jours_actifs if jours_actifs else 0.0
        std = float(vals.std(ddof=0))
        part_zero = float((vals == 0).mean())
        if (vals > 0).any():
            last = g.loc[vals > 0, "date"].max()
            inact = int((date_ref - pd.Timestamp(last)).days)
        else:
            inact = 999
        rows.append(
            {
                "region": region,
                "enqueteur_id": eid,
                "soumis_total": soumis,
                "jours_actifs": jours_actifs,
                "moyenne_par_jour_actif": moyenne,
                "std_quotidien": std,
                "part_jours_zero": part_zero,
                "jours_depuis_activite": inact,
            }
        )

    feat = pd.DataFrame(rows)
    # Écart à la moyenne régionale (contexte local, pas juste le volume absolu)
    moy_reg = feat.groupby("region")["soumis_total"].transform("mean")
    feat["ecart_vs_moyenne_region"] = (feat["soumis_total"] - moy_reg) / moy_reg.replace(
        0, 1
    )
    return feat


def features_regions(
    collecte: pd.DataFrame,
    objectifs: pd.DataFrame,
    date_ref: datetime | None = None,
) -> pd.DataFrame:
    """
    Une ligne = une région (pour le scoring zonal).

    Features :
    - taux_actuel
    - reste_relatif (= reste / objectif)
    - vitesse_moyenne_enq
    - part_enqueteurs_inactifs (≥ 3 jours)
    - ecart_taux_vs_national
    """
    if date_ref is None:
        date_ref = collecte["date"].max()
    date_ref = pd.Timestamp(date_ref)
    subset = collecte[collecte["date"] <= date_ref]

    agg = (
        subset.groupby("region", as_index=False)["questionnaires_soumis"]
        .sum()
        .rename(columns={"questionnaires_soumis": "soumis"})
    )
    out = objectifs.merge(agg, on="region", how="left")
    out["soumis"] = out["soumis"].fillna(0).astype(int)
    out["taux_actuel"] = out["soumis"] / out["objectif_questionnaires"]
    out["reste_relatif"] = (
        (out["objectif_questionnaires"] - out["soumis"]).clip(lower=0)
        / out["objectif_questionnaires"]
    )

    enq = features_enqueteurs(collecte, date_ref=date_ref)
    stats = enq.groupby("region", as_index=False).agg(
        vitesse_moyenne_enq=("moyenne_par_jour_actif", "mean"),
        part_enqueteurs_inactifs=(
            "jours_depuis_activite",
            lambda s: float((s >= 3).mean()),
        ),
    )
    out = out.merge(stats, on="region", how="left")
    taux_nat = out["soumis"].sum() / out["objectif_questionnaires"].sum()
    out["ecart_taux_vs_national"] = out["taux_actuel"] - taux_nat
    return out
