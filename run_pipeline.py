"""Point d'entrée CLI : indicateurs + arbre risque + MLP prédiction + exports."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from export_report import build_html
from src.features import features_enqueteurs
from src.indicators import (
    performance_enqueteurs,
    regions_en_alerte,
    resume_national,
    taux_par_region,
)
from src.load import load_collecte, load_config, load_objectifs, source_type
from src.ml_forecast import MODEL_PATH as MLP_PATH
from src.ml_forecast import predict_regions
from src.ml_risk import MODEL_PATH as TREE_PATH
from src.ml_risk import predict_enqueteurs


def run(config_path: str = "config.yaml") -> dict:
    cfg = load_config(config_path)
    collecte = load_collecte(cfg)
    objectifs = load_objectifs(cfg)
    seuil = float(cfg["seuils"]["taux_alerte"])
    jours = int(cfg["seuils"]["jours_inactivite"])

    national = resume_national(collecte, objectifs)
    par_region = taux_par_region(collecte, objectifs, seuil_alerte=seuil)
    alertes = regions_en_alerte(par_region)
    enqueteurs = performance_enqueteurs(collecte, jours_inactivite=jours)

    export_dir = Path("output")
    export_dir.mkdir(parents=True, exist_ok=True)
    par_region.to_csv(export_dir / "taux_par_region.csv", index=False)
    enqueteurs.to_csv(export_dir / "performance_enqueteurs.csv", index=False)

    ml_summary: dict = {
        "arbre": {"modele_present": TREE_PATH.exists()},
        "mlp": {"modele_present": MLP_PATH.exists()},
    }

    if TREE_PATH.exists():
        feat = features_enqueteurs(collecte)
        scored = predict_enqueteurs(feat)
        scored.to_csv(export_dir / "risque_ml_enqueteurs.csv", index=False)
        ml_summary["arbre"].update(
            {
                "n_anormal": int((scored["risque_ml"] == "Anormal").sum()),
                "n_a_surveiller": int((scored["risque_ml"] == "À surveiller").sum()),
                "n_normal": int((scored["risque_ml"] == "Normal").sum()),
                "export": str(export_dir / "risque_ml_enqueteurs.csv"),
            }
        )

    if MLP_PATH.exists():
        forecast = predict_regions(
            collecte, objectifs, seuil_alerte=seuil
        )
        forecast.to_csv(export_dir / "prediction_taux_final.csv", index=False)
        ml_summary["mlp"].update(
            {
                "n_regions_risque": int(forecast["alerte_prediction"].sum()),
                "regions_risque": forecast.loc[
                    forecast["alerte_prediction"], "region"
                ].tolist(),
                "export": str(export_dir / "prediction_taux_final.csv"),
            }
        )

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report = {
        "run_id": run_id,
        "enquete": cfg["enquete"],
        "national": national,
        "n_regions_alerte": int(alertes.shape[0]),
        "regions_alerte": alertes["region"].tolist(),
        "n_enqueteurs_inactifs": int(enqueteurs["inactif"].sum()),
        "ml": ml_summary,
        "seuils": cfg["seuils"],
        "source": source_type(cfg),
    }

    log_dir = Path(cfg["chemins"]["logs"])
    log_dir.mkdir(parents=True, exist_ok=True)
    out = log_dir / f"run_{run_id}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    html_path = build_html(config_path)
    report["exports"] = {
        "log": str(out),
        "taux_par_region": str(export_dir / "taux_par_region.csv"),
        "performance_enqueteurs": str(export_dir / "performance_enqueteurs.csv"),
        "rapport_html": str(html_path),
    }
    if ml_summary["arbre"].get("export"):
        report["exports"]["risque_ml"] = ml_summary["arbre"]["export"]
    if ml_summary["mlp"].get("export"):
        report["exports"]["prediction_mlp"] = ml_summary["mlp"]["export"]
    return report


if __name__ == "__main__":
    result = run()
    print(json.dumps(result, ensure_ascii=False, indent=2))
