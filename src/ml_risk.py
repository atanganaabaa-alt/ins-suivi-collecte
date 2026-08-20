"""
Modèle 1 — Arbre de décision : classer un enquêteur
Normal / À surveiller / Anormal.

Pourquoi un arbre ?
-------------------
- Interprétable : on peut dessiner les règles ("SI vitesse > X ET inactivité > Y…").
- Idéal pour une soutenance INS : tu montres le raisonnement, pas une boîte noire.
"""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier, export_text

from src.features import FEATURE_COLS_ENQ

LABELS = ["Normal", "À surveiller", "Anormal"]
MODEL_PATH = Path("models/arbre_risque_enqueteur.joblib")


def _label_from_rules(row: pd.Series) -> str:
    """
    Règles "expert" pour fabriquer des labels d'entraînement.

    En stage, si l'INS n'a pas encore d'historique labellisé, on simule
    le jugement d'un superviseur. Le modèle apprend ensuite à généraliser
    ces patterns — et on pourra recalibrer avec de vrais labels plus tard.
    """
    score = 0
    if row["jours_depuis_activite"] >= 5:
        score += 2
    elif row["jours_depuis_activite"] >= 3:
        score += 1
    if row["part_jours_zero"] >= 0.55:
        score += 2
    elif row["part_jours_zero"] >= 0.40:
        score += 1
    if row["moyenne_par_jour_actif"] >= 8:  # trop rapide → suspect
        score += 2
    elif row["moyenne_par_jour_actif"] <= 0.5 and row["jours_actifs"] > 0:
        score += 1
    if row["ecart_vs_moyenne_region"] <= -0.45:
        score += 1
    if row["std_quotidien"] >= 4 and row["moyenne_par_jour_actif"] >= 5:
        score += 1  # rythme très irrégulier + volume élevé

    if score >= 4:
        return "Anormal"
    if score >= 2:
        return "À surveiller"
    return "Normal"


def make_training_frame(
    features: pd.DataFrame,
    n_synthetic: int = 400,
    seed: int = 42,
) -> pd.DataFrame:
    """
    Combine :
    1) les features réelles du fichier de collecte (labellisées par règles),
    2) des profils synthétiques pour bien couvrir les 3 classes.
    """
    rng = np.random.default_rng(seed)
    real = features.copy()
    real["label"] = real.apply(_label_from_rules, axis=1)

    synth_rows = []
    for _ in range(n_synthetic):
        kind = rng.choice(["Normal", "À surveiller", "Anormal"], p=[0.45, 0.35, 0.20])
        if kind == "Normal":
            row = {
                "soumis_total": int(rng.integers(20, 60)),
                "jours_actifs": int(rng.integers(10, 25)),
                "moyenne_par_jour_actif": float(rng.uniform(1.5, 4.0)),
                "std_quotidien": float(rng.uniform(0.5, 2.0)),
                "part_jours_zero": float(rng.uniform(0.05, 0.30)),
                "jours_depuis_activite": int(rng.integers(0, 2)),
                "ecart_vs_moyenne_region": float(rng.uniform(-0.2, 0.3)),
                "label": "Normal",
            }
        elif kind == "À surveiller":
            row = {
                "soumis_total": int(rng.integers(5, 35)),
                "jours_actifs": int(rng.integers(3, 12)),
                "moyenne_par_jour_actif": float(rng.uniform(0.4, 6.5)),
                "std_quotidien": float(rng.uniform(1.5, 3.5)),
                "part_jours_zero": float(rng.uniform(0.35, 0.55)),
                "jours_depuis_activite": int(rng.integers(2, 5)),
                "ecart_vs_moyenne_region": float(rng.uniform(-0.5, -0.1)),
                "label": "À surveiller",
            }
        else:
            row = {
                "soumis_total": int(rng.integers(0, 80)),
                "jours_actifs": int(rng.integers(1, 10)),
                "moyenne_par_jour_actif": float(rng.choice([rng.uniform(0, 0.6), rng.uniform(8, 14)])),
                "std_quotidien": float(rng.uniform(2.5, 6.0)),
                "part_jours_zero": float(rng.uniform(0.50, 0.85)),
                "jours_depuis_activite": int(rng.integers(4, 12)),
                "ecart_vs_moyenne_region": float(rng.uniform(-0.8, -0.3)),
                "label": "Anormal",
            }
        synth_rows.append(row)

    synth = pd.DataFrame(synth_rows)
    cols = FEATURE_COLS_ENQ + ["label"]
    return pd.concat([real[cols], synth[cols]], ignore_index=True)


def train_decision_tree(
    train_df: pd.DataFrame,
    max_depth: int = 4,
    seed: int = 42,
) -> tuple[DecisionTreeClassifier, dict]:
    """Entraîne l'arbre et renvoie le modèle + métriques de test."""
    X = train_df[FEATURE_COLS_ENQ]
    y = train_df["label"]
    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.25, random_state=seed, stratify=y
    )
    clf = DecisionTreeClassifier(
        max_depth=max_depth,
        min_samples_leaf=8,
        random_state=seed,
        class_weight="balanced",
    )
    clf.fit(X_tr, y_tr)
    y_pred = clf.predict(X_te)
    report = classification_report(y_te, y_pred, output_dict=True, zero_division=0)
    tree_txt = export_text(clf, feature_names=FEATURE_COLS_ENQ)
    meta = {
        "classification_report": report,
        "n_train": int(len(X_tr)),
        "n_test": int(len(X_te)),
        "classes": list(clf.classes_),
        "arbre_texte": tree_txt,
        "features": FEATURE_COLS_ENQ,
    }
    return clf, meta


def save_model(clf: DecisionTreeClassifier, meta: dict, path: Path = MODEL_PATH) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": clf, "meta": meta}, path)
    # Sauvegarde aussi l'arbre en texte pour la soutenance
    (path.parent / "arbre_regles.txt").write_text(meta["arbre_texte"], encoding="utf-8")
    return path


def load_model(path: Path = MODEL_PATH) -> tuple[DecisionTreeClassifier, dict]:
    payload = joblib.load(path)
    return payload["model"], payload["meta"]


def predict_enqueteurs(
    features: pd.DataFrame,
    model_path: Path = MODEL_PATH,
) -> pd.DataFrame:
    """Ajoute colonnes risque_ml + proba_* aux features enquêteurs."""
    clf, _ = load_model(model_path)
    X = features[FEATURE_COLS_ENQ]
    pred = clf.predict(X)
    proba = clf.predict_proba(X)
    out = features.copy()
    out["risque_ml"] = pred
    for i, cls in enumerate(clf.classes_):
        out[f"proba_{cls}"] = proba[:, i]
    # Priorité de relance : Anormal d'abord
    ordre = {"Anormal": 0, "À surveiller": 1, "Normal": 2}
    out["priorite"] = out["risque_ml"].map(ordre)
    return out.sort_values(["priorite", "jours_depuis_activite"], ascending=[True, False])
