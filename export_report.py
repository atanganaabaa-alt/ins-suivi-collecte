"""Génère un rapport HTML de suivi (sans Streamlit) pour démo hors-ligne."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from src.features import features_enqueteurs
from src.indicators import (
    evolution_quotidienne,
    performance_enqueteurs,
    resume_national,
    taux_par_region,
)
from src.load import load_collecte, load_config, load_objectifs
from src.ml_forecast import MODEL_PATH as MLP_PATH
from src.ml_forecast import predict_regions
from src.ml_risk import MODEL_PATH as TREE_PATH
from src.ml_risk import predict_enqueteurs


def _pct(x: float) -> str:
    return f"{x:.1%}"


def _cls_risque(label: str) -> str:
    if label == "Anormal":
        return "anormal"
    if label == "À surveiller":
        return "surveiller"
    return "ok"


def build_html(config_path: str = "config.yaml") -> Path:
    cfg = load_config(config_path)
    collecte = load_collecte(cfg)
    objectifs = load_objectifs(cfg)
    seuil = float(cfg["seuils"]["taux_alerte"])
    jours = int(cfg["seuils"]["jours_inactivite"])

    national = resume_national(collecte, objectifs)
    par_region = taux_par_region(collecte, objectifs, seuil_alerte=seuil)
    evo = evolution_quotidienne(collecte)
    enq = performance_enqueteurs(collecte, jours_inactivite=jours)
    alertes = par_region[par_region["alerte"]]
    inactifs = enq[enq["inactif"]]

    # Couche ML — arbre (enquêteurs) + MLP (taux final zones)
    ml_block = ""
    if TREE_PATH.exists():
        feat = features_enqueteurs(collecte)
        scored = predict_enqueteurs(feat)
        n_anormal = int((scored["risque_ml"] == "Anormal").sum())
        n_surv = int((scored["risque_ml"] == "À surveiller").sum())
        rows_ml = ""
        for _, r in scored.head(25).iterrows():
            rows_ml += (
                f"<tr class='{_cls_risque(r['risque_ml'])}'>"
                f"<td>{r['region']}</td>"
                f"<td>{r['enqueteur_id']}</td>"
                f"<td>{int(r['soumis_total'])}</td>"
                f"<td>{r['moyenne_par_jour_actif']:.1f}</td>"
                f"<td>{int(r['jours_depuis_activite'])}</td>"
                f"<td><strong>{r['risque_ml']}</strong></td></tr>"
            )
        ml_block = f"""
  <h2>Score ML — priorité de relance (arbre de décision)</h2>
  <p><strong>{n_anormal}</strong> anormal · <strong>{n_surv}</strong> à surveiller ·
     modèle : <code>{TREE_PATH}</code></p>
  <table>
    <thead><tr>
      <th>Région</th><th>Enquêteur</th><th>Soumis</th>
      <th>Vitesse (fiches/j)</th><th>Inactivité (j)</th><th>Risque ML</th>
    </tr></thead>
    <tbody>{rows_ml}</tbody>
  </table>
"""
    else:
        ml_block = """
  <h2>Score ML (arbre)</h2>
  <p class="box">Modèle absent — lance
     <code>python train_risk_model.py</code></p>
"""

    mlp_block = ""
    if MLP_PATH.exists():
        forecast = predict_regions(collecte, objectifs, seuil_alerte=seuil)
        n_risk = int(forecast["alerte_prediction"].sum())
        rows_f = ""
        for _, r in forecast.iterrows():
            cls = "anormal" if r["alerte_prediction"] else "ok"
            rows_f += (
                f"<tr class='{cls}'>"
                f"<td>{r['region']}</td>"
                f"<td>{_pct(r['taux_actuel'])}</td>"
                f"<td><strong>{_pct(r['taux_final_predit'])}</strong></td>"
                f"<td>{_pct(r['ecart_pred_vs_actuel'])}</td>"
                f"<td>{r['statut_pred']}</td></tr>"
            )
        mlp_block = f"""
  <h2>Prédiction MLP — taux final attendu par région</h2>
  <p><strong>{n_risk}</strong> région(s) avec taux final prédit &lt; {_pct(seuil)} ·
     modèle : <code>{MLP_PATH}</code></p>
  <table>
    <thead><tr>
      <th>Région</th><th>Taux actuel</th><th>Taux final prédit</th>
      <th>Écart (préd − actuel)</th><th>Lecture</th>
    </tr></thead>
    <tbody>{rows_f}</tbody>
  </table>
"""
    else:
        mlp_block = """
  <h2>Prédiction MLP</h2>
  <p class="box">Modèle absent — lance
     <code>python train_forecast_model.py</code></p>
"""

    rows_region = ""
    for _, r in par_region.iterrows():
        cls = "retard" if r["alerte"] else "ok"
        rows_region += (
            f"<tr class='{cls}'><td>{r['region']}</td>"
            f"<td>{int(r['soumis'])}</td>"
            f"<td>{int(r['objectif_questionnaires'])}</td>"
            f"<td>{int(r['reste'])}</td>"
            f"<td>{_pct(r['taux'])}</td>"
            f"<td>{r['statut']}</td></tr>"
        )

    rows_enq = ""
    for _, r in enq.head(30).iterrows():
        cls = "retard" if r["inactif"] else ""
        rows_enq += (
            f"<tr class='{cls}'><td>{r['region']}</td>"
            f"<td>{r['enqueteur_id']}</td>"
            f"<td>{int(r['soumis'])}</td>"
            f"<td>{r['derniere_soumission']}</td>"
            f"<td>{int(r['jours_depuis_activite'])}</td>"
            f"<td>{r['alerte']}</td></tr>"
        )

    alerte_txt = (
        ", ".join(alertes["region"].tolist())
        if not alertes.empty
        else "aucune"
    )

    html = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8"/>
<title>Suivi de collecte | INS</title>
<style>
  :root {{ --ink:#1a2420; --ok:#2f6b4f; --warn:#c45c26; --bg:#f6f8f4; --card:#fff; }}
  body {{ margin:0; font-family:"Segoe UI", system-ui, sans-serif; color:var(--ink); background:var(--bg); }}
  header {{ background:linear-gradient(135deg,#1e3d32,#2f6b4f); color:#fff; padding:2rem 2.5rem; }}
  header h1 {{ margin:0 0 .35rem; font-size:1.85rem; }}
  header p {{ margin:0; opacity:.9; }}
  main {{ padding:1.5rem 2.5rem 3rem; max-width:1100px; margin:0 auto; }}
  .metrics {{ display:grid; grid-template-columns:repeat(4,1fr); gap:1rem; margin:1.25rem 0; }}
  .metric {{ background:var(--card); border:1px solid #d5e0d0; border-radius:10px; padding:1rem 1.1rem; }}
  .metric .label {{ font-size:.8rem; color:#5a6b62; }}
  .metric .value {{ font-size:1.45rem; font-weight:700; margin-top:.25rem; }}
  .box {{ background:#fff4e8; border-left:4px solid var(--warn); padding:.85rem 1rem; margin:1rem 0; }}
  table {{ width:100%; border-collapse:collapse; background:var(--card); margin:1rem 0 2rem; }}
  th, td {{ text-align:left; padding:.55rem .7rem; border-bottom:1px solid #e4ebe3; font-size:.92rem; }}
  th {{ background:#eef3eb; }}
  tr.retard td, tr.anormal td {{ background:#fff7f0; }}
  tr.surveiller td {{ background:#fffbeb; }}
  h2 {{ margin-top:1.75rem; font-size:1.15rem; }}
  footer {{ color:#5a6b62; font-size:.85rem; }}
  code {{ background:#eef3eb; padding:0.1rem 0.35rem; border-radius:4px; }}
  @media (max-width:800px) {{ .metrics {{ grid-template-columns:1fr 1fr; }} main, header {{ padding-left:1rem; padding-right:1rem; }} }}
</style>
</head>
<body>
<header>
  <h1>Suivi de la collecte + score ML</h1>
  <p>{cfg['enquete']['nom']} · {cfg['enquete']['code']} ·
     {cfg['enquete']['date_debut']} → {cfg['enquete']['date_fin_prevue']}</p>
</header>
<main>
  <div class="metrics">
    <div class="metric"><div class="label">Questionnaires soumis</div><div class="value">{national['soumis']}</div></div>
    <div class="metric"><div class="label">Objectif national</div><div class="value">{national['objectif']}</div></div>
    <div class="metric"><div class="label">Taux de réalisation</div><div class="value">{_pct(national['taux'])}</div></div>
    <div class="metric"><div class="label">Reste à collecter</div><div class="value">{national['reste']}</div></div>
  </div>

  <div class="box"><strong>Régions en retard</strong> (taux &lt; {_pct(seuil)}) : {alerte_txt}</div>
  <p><strong>{len(inactifs)}</strong> enquêteur(s) inactif(s) depuis ≥ {jours} jours.
     Date de référence : {national['date_ref']}.</p>

  <h2>Taux par région</h2>
  <table>
    <thead><tr><th>Région</th><th>Soumis</th><th>Objectif</th><th>Reste</th><th>Taux</th><th>Statut</th></tr></thead>
    <tbody>{rows_region}</tbody>
  </table>

  {ml_block}

  {mlp_block}

  <h2>Évolution du cumul</h2>
  <table>
    <thead><tr><th>Date</th><th>Soumis du jour</th><th>Cumul</th></tr></thead>
    <tbody>
      {''.join(f"<tr><td>{r.date.date()}</td><td>{int(r.soumis_jour)}</td><td>{int(r.soumis_cumul)}</td></tr>" for r in evo.itertuples())}
    </tbody>
  </table>

  <h2>Performance enquêteurs — règles simples (30 premiers)</h2>
  <table>
    <thead><tr><th>Région</th><th>Enquêteur</th><th>Soumis</th><th>Dernière soumission</th><th>Jours inactivité</th><th>Alerte</th></tr></thead>
    <tbody>{rows_enq}</tbody>
  </table>

  <footer>
    Généré le {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} —
    Prototype stage INS Cameroun · données d'exemple fictives.
  </footer>
</main>
</body>
</html>
"""

    out_dir = Path("output")
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "rapport_suivi.html"
    path.write_text(html, encoding="utf-8")
    return path


if __name__ == "__main__":
    p = build_html()
    print(f"Rapport HTML : {p.resolve()}")
