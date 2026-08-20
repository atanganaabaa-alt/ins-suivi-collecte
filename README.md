# Suivi de collecte + score ML — prototype INS Cameroun

Pipeline Python pour **piloter la collecte d’une enquête** :
taux de réalisation, régions en retard, enquêteurs inactifs,
et **score de risque ML** (arbre de décision : Normal / À surveiller / Anormal).

> Voir [PROPOSITION.md](PROPOSITION.md).

## Démarrage rapide

```bash
cd ~/Projects/ins-suivi-collecte
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r requirements.txt   # scikit-learn, joblib (+ streamlit optionnel)

# 1) Entraîner les modèles ML (une fois, ou après changement de données)
python train_risk_model.py        # arbre : Normal / À surveiller / Anormal
python train_forecast_model.py    # MLP : taux final prédit par région

# 2) Lancer la chaîne complète
python run_pipeline.py
# → output/rapport_suivi.html
# → output/risque_ml_enqueteurs.csv
# → output/prediction_taux_final.csv
```

## Ce que fait chaque fichier (à maîtriser)

| Fichier | Rôle |
|---------|------|
| `src/load.py` | Porte unique : CSV **ou** base SQL, puis contrôle des colonnes |
| `init_demo_db.py` | Crée `data/server.db` (mini-serveur de démo) |
| `src/indicators.py` | Indicateurs métier (taux, retard, inactivité) — **règles** |
| `src/features.py` | Variables ML enquêteur |
| `src/ml_risk.py` | **Arbre** de décision (risque enquêteur) |
| `src/ml_forecast.py` | **MLP** (prédiction taux final zone) |
| `train_risk_model.py` | Entraîne l'arbre → `models/arbre_*.joblib` |
| `train_forecast_model.py` | Entraîne le MLP → `models/mlp_*.joblib` |
| `run_pipeline.py` | Orchestrateur |
| `export_report.py` | Rapport HTML |
| `app.py` | Dashboard Streamlit (optionnel) |
| `config.yaml` | Seuils et chemins |

## Flux de données

```text
collecte.csv + objectifs.csv
        │
        ├─► indicators.py  → taux, alertes règles
        │
        ├─► features.py + ml_risk.py (arbre)
        │         → Normal / À surveiller / Anormal
        │
        └─► ml_forecast.py (MLP)
                  → taux final prédit par région
                        │
                        ▼
                 output/ + logs/ + HTML
```

## Features ML (enquêteur)

| Feature | Sens |
|---------|------|
| `soumis_total` | volume cumulé |
| `jours_actifs` | jours avec ≥ 1 fiche |
| `moyenne_par_jour_actif` | vitesse (fiches/jour) |
| `std_quotidien` | irrégularité du rythme |
| `part_jours_zero` | part de jours sans soumission |
| `jours_depuis_activite` | inactivité récente |
| `ecart_vs_moyenne_region` | écart aux collègues de la région |

## Contrats des fichiers d'entrée

### `collecte.csv`

| Colonne | Type | Sens |
|---------|------|------|
| `date` | date ISO | jour de soumission |
| `region` | texte | région |
| `enqueteur_id` | texte | id enquêteur |
| `questionnaires_soumis` | entier | nb soumis ce jour |
| `statut` | texte | optionnel |

### `objectifs.csv`

| Colonne | Type | Sens |
|---------|------|------|
| `region` | texte | même libellé |
| `objectif_questionnaires` | entier | cible |

## D'où viennent les données (CSV vs serveur)

Le dashboard **ne se met pas à jour tout seul à chaque questionnaire**.
Les fiches vont d'abord sur le serveur INS ; `load.py` **relit** cette source
à chaque lancement du pipeline (à la main, ou toutes les heures via cron).

Dans `config.yaml` → `source.type` :

| Valeur | Comportement |
|--------|----------------|
| `csv` | Fichiers locaux (démo actuelle) |
| `sqlite` | Mini-serveur local `data/server.db` |
| `mysql` / `postgresql` | Lecture seule de la base INS |

**Simuler le serveur INS (sans accès réel) :**

```bash
python init_demo_db.py          # copie les CSV dans SQLite
# puis dans config.yaml :  source.type: sqlite
python run_pipeline.py          # plus besoin de recharger un CSV à la main
```

**Brancher la vraie base INS** (quand tu as un accès lecture) :

1. Demander host, base, utilisateur lecture seule, noms des tables/colonnes
2. `export INS_DATABASE_URL='mysql+pymysql://user:pass@serveur:3306/base'`
3. Dans `config.yaml` : `source.type: mysql` (et adapter `database.sql_*` si les colonnes n'ont pas les mêmes noms)
4. `python run_pipeline.py`

Le **contrat** ne change pas : `date`, `region`, `enqueteur_id`, `questionnaires_soumis`.
Si l'INS utilise d'autres noms, on les renomme dans la requête SQL (`AS date`, etc.).


## Stack

Python, pandas, scikit-learn, joblib, YAML (+ Streamlit optionnel).
