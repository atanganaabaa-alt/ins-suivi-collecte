"""
Modèle 2 — MLP : prédire le taux de réalisation FINAL d'une zone
à partir de sa progression déjà observée.

Pourquoi un MLP ici ?
---------------------
L'arbre classe des enquêteurs (risque).
Le MLP, lui, apprend une relation non linéaire :
  "vu la courbe des premiers jours → quel taux à la clôture ?"

On utilise sklearn.neural_network.MLPRegressor
(pas besoin de TensorFlow pour ce prototype).
"""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

MODEL_PATH = Path("models/mlp_taux_final.joblib")

# Taille fixe du vecteur "forme de courbe" (7 points échantillonnés)
CURVE_POINTS = 7
# Features supplémentaires : avancement, dernier taux, pente récente
EXTRA_COLS = ["progress", "taux_courant", "pente"]
FEATURE_DIM = CURVE_POINTS + len(EXTRA_COLS)


def daily_cumulative_rates(
    collecte: pd.DataFrame,
    objectifs: pd.DataFrame,
) -> pd.DataFrame:
    """
    Pour chaque région et chaque jour : taux cumulé = soumis_cumul / objectif.

    Sortie colonnes : region, date, soumis_jour, soumis_cumul, taux_cumul, objectif
    """
    obj = objectifs.set_index("region")["objectif_questionnaires"].to_dict()
    daily = (
        collecte.groupby(["region", "date"], as_index=False)["questionnaires_soumis"]
        .sum()
        .rename(columns={"questionnaires_soumis": "soumis_jour"})
        .sort_values(["region", "date"])
    )
    rows = []
    for region, g in daily.groupby("region"):
        g = g.copy()
        # Remplir les jours manquants à 0 pour une courbe continue
        idx = pd.date_range(g["date"].min(), g["date"].max(), freq="D")
        g = g.set_index("date").reindex(idx).fillna({"soumis_jour": 0})
        g.index.name = "date"
        g = g.reset_index()
        g["region"] = region
        g["soumis_cumul"] = g["soumis_jour"].cumsum()
        objectif = float(obj.get(region, 1) or 1)
        g["objectif"] = objectif
        g["taux_cumul"] = g["soumis_cumul"] / objectif
        rows.append(g)
    return pd.concat(rows, ignore_index=True)


def _resample_curve(taux: np.ndarray, n_points: int = CURVE_POINTS) -> np.ndarray:
    """Réduit/étire une série de taux en exactement n_points (interpolation)."""
    if len(taux) == 0:
        return np.zeros(n_points)
    if len(taux) == 1:
        return np.full(n_points, float(taux[0]))
    x_old = np.linspace(0, 1, len(taux))
    x_new = np.linspace(0, 1, n_points)
    return np.interp(x_new, x_old, taux)


def vectorize_prefix(taux_prefix: np.ndarray, total_days: int) -> np.ndarray:
    """
    Transforme le début d'une courbe en vecteur de features fixe.

    - 7 points de forme
    - progress = nb jours observés / durée totale prévue
    - taux_courant = dernier taux du préfixe
    - pente = (dernier - premier) / max(len-1, 1)
    """
    curve = _resample_curve(taux_prefix, CURVE_POINTS)
    n = len(taux_prefix)
    progress = n / max(total_days, 1)
    taux_courant = float(taux_prefix[-1]) if n else 0.0
    pente = float(taux_prefix[-1] - taux_prefix[0]) / max(n - 1, 1) if n else 0.0
    return np.concatenate([curve, [progress, taux_courant, pente]])


def make_samples_from_curve(
    taux_full: np.ndarray,
    min_cut: int = 5,
    cuts: list[int] | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """
    À partir d'une courbe complète (taux jour 1…T), crée plusieurs exemples :
    pour plusieurs dates de coupe, X = préfixe, y = taux final.
    """
    T = len(taux_full)
    y_final = float(taux_full[-1])
    if cuts is None:
        cuts = sorted(
            {
                c
                for c in [min_cut, T // 4, T // 3, T // 2, (2 * T) // 3, T - 1]
                if min_cut <= c < T
            }
        )
    X_list, y_list = [], []
    for cut in cuts:
        X_list.append(vectorize_prefix(taux_full[:cut], T))
        y_list.append(y_final)
    return np.asarray(X_list), np.asarray(y_list)


def synthesize_curves(n: int = 300, T: int = 28, seed: int = 42) -> list[np.ndarray]:
    """
    Génère des trajectoires fictives de taux (0→~final) :
    rapides, lentes, qui stagnent, en S, etc.
    """
    rng = np.random.default_rng(seed)
    curves = []
    t = np.linspace(0, 1, T)
    for _ in range(n):
        kind = rng.choice(["fast", "slow", "stall", "s_curve", "late_burst"], p=[0.2, 0.25, 0.2, 0.2, 0.15])
        final = float(np.clip(rng.normal(0.85, 0.18), 0.25, 1.15))
        if kind == "fast":
            base = final * (1 - np.exp(-3.5 * t))
        elif kind == "slow":
            base = final * (t ** rng.uniform(1.3, 2.2))
        elif kind == "stall":
            mid = rng.uniform(0.3, 0.55)
            base = np.where(t < mid, final * 0.55 * (t / mid), final * (0.55 + 0.45 * ((t - mid) / (1 - mid))))
        elif kind == "s_curve":
            base = final / (1 + np.exp(-12 * (t - 0.45)))
        else:  # late_burst
            base = final * (0.25 * t + 0.75 * np.maximum(0, t - 0.6) / 0.4)
        noise = rng.normal(0, 0.01, size=T)
        curve = np.clip(np.maximum.accumulate(base + noise), 0, 1.3)
        curves.append(curve)
    return curves


def build_training_matrix(
    collecte: pd.DataFrame,
    objectifs: pd.DataFrame,
    n_synthetic: int = 300,
) -> tuple[np.ndarray, np.ndarray]:
    """Empile exemples réels (par région) + synthétiques."""
    rates = daily_cumulative_rates(collecte, objectifs)
    X_parts, y_parts = [], []

    for region, g in rates.groupby("region"):
        taux = g.sort_values("date")["taux_cumul"].to_numpy(dtype=float)
        if len(taux) < 8:
            continue
        Xi, yi = make_samples_from_curve(taux)
        X_parts.append(Xi)
        y_parts.append(yi)

    T = int(rates.groupby("region").size().max())
    for curve in synthesize_curves(n=n_synthetic, T=max(T, 28)):
        Xi, yi = make_samples_from_curve(curve)
        X_parts.append(Xi)
        y_parts.append(yi)

    X = np.vstack(X_parts)
    y = np.concatenate(y_parts)
    return X, y


def train_mlp(
    X: np.ndarray,
    y: np.ndarray,
    seed: int = 42,
) -> tuple[Pipeline, dict]:
    """Pipeline : StandardScaler + MLPRegressor."""
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, random_state=seed)
    model = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            (
                "mlp",
                MLPRegressor(
                    hidden_layer_sizes=(32, 16),
                    activation="relu",
                    solver="adam",
                    max_iter=800,
                    random_state=seed,
                    early_stopping=True,
                    validation_fraction=0.15,
                ),
            ),
        ]
    )
    model.fit(X_tr, y_tr)
    pred = model.predict(X_te)
    meta = {
        "mae_test": float(mean_absolute_error(y_te, pred)),
        "r2_test": float(r2_score(y_te, pred)),
        "n_train": int(len(X_tr)),
        "n_test": int(len(X_te)),
        "feature_dim": FEATURE_DIM,
        "curve_points": CURVE_POINTS,
        "architecture": "(32, 16) ReLU + StandardScaler",
    }
    return model, meta


def save_model(model: Pipeline, meta: dict, path: Path = MODEL_PATH) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "meta": meta}, path)
    return path


def load_model(path: Path = MODEL_PATH) -> tuple[Pipeline, dict]:
    payload = joblib.load(path)
    return payload["model"], payload["meta"]


def predict_regions(
    collecte: pd.DataFrame,
    objectifs: pd.DataFrame,
    model_path: Path = MODEL_PATH,
    seuil_alerte: float = 0.70,
) -> pd.DataFrame:
    """
    Pour chaque région : taux actuel + taux final prédit + alerte si prédit < seuil.
    """
    model, _ = load_model(model_path)
    rates = daily_cumulative_rates(collecte, objectifs)
    # Durée de campagne = max jours observés (proxy de la clôture prévue)
    total_days = int(rates.groupby("region").size().max())

    rows = []
    for region, g in rates.groupby("region"):
        g = g.sort_values("date")
        taux = g["taux_cumul"].to_numpy(dtype=float)
        x = vectorize_prefix(taux, total_days).reshape(1, -1)
        pred = float(model.predict(x)[0])
        pred = float(np.clip(pred, 0.0, 1.3))
        actuel = float(taux[-1])
        rows.append(
            {
                "region": region,
                "jours_observes": int(len(taux)),
                "taux_actuel": actuel,
                "taux_final_predit": pred,
                "ecart_pred_vs_actuel": pred - actuel,
                "alerte_prediction": pred < seuil_alerte,
                "statut_pred": (
                    "Risque de manquer l'objectif"
                    if pred < seuil_alerte
                    else "Objectif probablement atteint"
                ),
            }
        )
    return pd.DataFrame(rows).sort_values("taux_final_predit")
