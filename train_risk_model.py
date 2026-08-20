"""
Script d'entraînement du Modèle 1 (arbre de décision).

Usage :
    python train_risk_model.py

Ce que ça fait (étape par étape) :
1. Charge collecte.csv
2. Calcule les features enquêteur
3. Fabrique un jeu d'entraînement (réel + synthétique) avec labels
4. Entraîne un DecisionTreeClassifier
5. Sauve models/arbre_risque_enqueteur.joblib + models/arbre_regles.txt
"""

from __future__ import annotations

import json
from pathlib import Path

from src.features import features_enqueteurs
from src.load import load_collecte, load_config
from src.ml_risk import make_training_frame, save_model, train_decision_tree


def main(config_path: str = "config.yaml") -> None:
    cfg = load_config(config_path)
    collecte = load_collecte(cfg)
    feat = features_enqueteurs(collecte)
    train_df = make_training_frame(feat)
    clf, meta = train_decision_tree(train_df)

    path = save_model(clf, meta)
    metrics_path = Path("models/metrics_arbre.json")
    # arbre_texte est long : on le garde à part dans arbre_regles.txt
    slim = {k: v for k, v in meta.items() if k != "arbre_texte"}
    metrics_path.write_text(json.dumps(slim, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== Entraînement terminé ===")
    print(f"Modèle : {path}")
    print(f"Règles : models/arbre_regles.txt")
    print(f"Métriques : {metrics_path}")
    print(f"Train={meta['n_train']} | Test={meta['n_test']}")
    rep = meta["classification_report"]
    print(f"Accuracy test : {rep['accuracy']:.3f}")
    print("\n--- Aperçu des règles de l'arbre ---")
    print(meta["arbre_texte"][:1200])


if __name__ == "__main__":
    main()
