"""
Entraînement du Modèle 2 (MLP) — prédiction du taux final par zone.

Usage :
    python train_forecast_model.py

Étapes :
1. Construit les courbes de taux cumulé par région (données réelles)
2. Ajoute des trajectoires synthétiques (fast / slow / stall…)
3. Pour chaque courbe, crée des exemples (préfixe → taux final)
4. Entraîne StandardScaler + MLPRegressor(32, 16)
5. Sauve models/mlp_taux_final.joblib
"""

from __future__ import annotations

import json
from pathlib import Path

from src.load import load_collecte, load_config, load_objectifs
from src.ml_forecast import build_training_matrix, save_model, train_mlp


def main(config_path: str = "config.yaml") -> None:
    cfg = load_config(config_path)
    collecte = load_collecte(cfg)
    objectifs = load_objectifs(cfg)

    X, y = build_training_matrix(collecte, objectifs)
    model, meta = train_mlp(X, y)
    path = save_model(model, meta)

    metrics_path = Path("models/metrics_mlp.json")
    metrics_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== Entraînement MLP terminé ===")
    print(f"Modèle : {path}")
    print(f"Métriques : {metrics_path}")
    print(f"Train={meta['n_train']} | Test={meta['n_test']}")
    print(f"MAE test : {meta['mae_test']:.4f}  (erreur abs. moyenne sur le taux)")
    print(f"R² test  : {meta['r2_test']:.3f}")
    print(f"Architecture : {meta['architecture']}")


if __name__ == "__main__":
    main()
