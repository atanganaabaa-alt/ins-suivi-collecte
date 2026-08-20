# Cahier des charges — Prototype de pilotage de la collecte d'enquête

**Institution :** Institut National de la Statistique du Cameroun (INS)  
**Type :** Projet de stage (~1 mois)  
**Version du document :** 1.0 — août 2026  
**Dépôt :** `~/Projects/ins-suivi-collecte`

---

## 1. Contexte et problématique

### 1.1 Contexte métier

L'INS mène des enquêtes statistiques (recensements, enquêtes ménages, collectes thématiques). Les agents recenseurs remplissent des formulaires sur le terrain ; les données remontent vers un serveur central.

Pendant la phase de **collecte en cours**, la direction doit piloter :
- l'avancement par région / zone ;
- les retards par rapport aux objectifs fixés ;
- les enquêteurs inactifs ou au comportement suspect ;
- la décision de **relancer** une zone avant la clôture de l'enquête.

### 1.2 Problème identifié

Aujourd'hui, ce suivi repose souvent sur des fichiers Excel dispersés et des contrôles manuels tardifs. Conséquences :

| Symptôme | Impact |
|----------|--------|
| Vision fragmentée de l'avancement | Décisions de relance retardées |
| Découverte des retards après clôture | Objectifs non atteints, replanification coûteuse |
| Pas de priorisation claire des enquêteurs | Effort de supervision mal ciblé |
| Peu de traçabilité des contrôles | Difficulté à justifier les actions prises |

### 1.3 Positionnement du projet

Ce prototype se situe au **cœur du métier statistique** de l'INS (qualité et pilotage de la collecte), et non sur un processus administratif périphérique.

Il combine :
1. **Indicateurs métier** (règles simples, interprétables) ;
2. **Apprentissage automatique** entraîné sur des indicateurs de collecte :
   - un **arbre de décision** pour classer le risque enquêteur ;
   - un **MLP** (réseau de neurones) pour prédire le taux final par région.

---

## 2. Objectifs du projet

### 2.1 Objectif général

Concevoir et livrer un **prototype opérationnel en Python** capable de transformer des exports de collecte en **outil de pilotage décisionnel** : indicateurs, alertes, scores ML, exports et traçabilité.

### 2.2 Objectifs fonctionnels

| # | Objectif | Statut |
|---|----------|--------|
| OF1 | Charger et valider des fichiers de collecte et d'objectifs | ✅ Réalisé |
| OF2 | Calculer taux national et régional de réalisation | ✅ Réalisé |
| OF3 | Signaler les régions en retard (seuil configurable) | ✅ Réalisé |
| OF4 | Détecter les enquêteurs inactifs | ✅ Réalisé |
| OF5 | Classer les enquêteurs : Normal / À surveiller / Anormal (arbre) | ✅ Réalisé |
| OF6 | Prédire le taux final par région (MLP) | ✅ Réalisé |
| OF7 | Produire exports CSV + rapport HTML + journal JSON | ✅ Réalisé |
| OF8 | Dashboard interactif Streamlit | ⚠️ Code prêt, déploiement optionnel |

### 2.3 Objectifs non fonctionnels

| # | Exigence | Choix retenu |
|---|----------|--------------|
| ONF1 | Simplicité de déploiement | Python pur, pas de serveur Laravel obligatoire |
| ONF2 | Reproductibilité | Pipeline planifiable (`run_pipeline.py`) |
| ONF3 | Traçabilité | Log JSON à chaque exécution |
| ONF4 | Interprétabilité ML | Arbre exporté en texte (`models/arbre_regles.txt`) |
| ONF5 | Remplaçabilité des données | Jeu fictif remplaçable par export INS anonymisé |

---

## 3. Périmètre

### 3.1 Dans le périmètre (réalisé)

- Pipeline automatisé de traitement (chaîne en étapes découplées)
- Données d'exemple sur les 10 régions du Cameroun
- Indicateurs de suivi classiques (taux, retard, inactivité)
- Modèle 1 : arbre de décision (classification risque enquêteur)
- Modèle 2 : MLP (prédiction taux final régional)
- Rapport HTML de démonstration
- Documentation (`README`, `PROPOSITION`, ce cahier des charges)

### 3.2 Hors périmètre (volontairement)

- Connexion directe à la base de production INS
- Temps réel strict (événementiel à la seconde)
- Remplacement du système CAPI / terminaux terrain
- Backend Laravel / API REST dédiée
- Correction automatique des questionnaires
- Cartographie GIS avancée
- Application mobile enquêteur

---

## 4. Acteurs et utilisateurs visés

| Acteur | Usage attendu |
|--------|---------------|
| Direction / chef de projet enquête | Vue globale, régions en retard, prédictions |
| Superviseur régional | Liste priorisée des enquêteurs à relancer |
| Statisticien / analyste INS | Relecture des exports CSV et des logs |
| Stagiaire / jury | Démonstration, explication des modèles ML |

---

## 5. Architecture générale

### 5.1 Principe : chaîne de traitement découplée

Chaque étape reçoit une entrée précise, exécute **une seule tâche**, produit une sortie documentée.

```text
┌─────────────────────────────────────────────────────────────┐
│  DÉCLENCHEUR : exécution planifiée ou manuelle               │
│  (python run_pipeline.py)                                    │
└────────────────────────────┬────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────┐
│  ÉTAPE 1 — Chargement (src/load.py)                          │
│  Entrée : collecte.csv + objectifs.csv                       │
│  Sortie : DataFrames validés                                 │
└────────────────────────────┬────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────┐
│  ÉTAPE 2 — Indicateurs métier (src/indicators.py)            │
│  Taux, alertes région, inactivité enquêteur                  │
└────────────────────────────┬────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────┐
│  ÉTAPE 3 — Features ML (src/features.py)                   │
│  Profils chiffrés par enquêteur / région                     │
└────────────────────────────┬────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────┐
│  ÉTAPE 4a — Arbre de décision (src/ml_risk.py)               │
│  Sortie : Normal / À surveiller / Anormal                    │
└────────────────────────────┬────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────┐
│  ÉTAPE 4b — MLP (src/ml_forecast.py)                         │
│  Sortie : taux final prédit par région                       │
└────────────────────────────┬────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────┐
│  ÉTAPE 5 — Exports + traçabilité                             │
│  CSV, rapport HTML, log JSON (logs/run_*.json)               │
└─────────────────────────────────────────────────────────────┘
```

### 5.2 Structure du dépôt

```text
ins-suivi-collecte/
├── CAHIER_DES_CHARGES.md    ← ce document
├── PROPOSITION.md           ← fiche synthèse pour le maître de stage
├── README.md                ← mode d'emploi technique
├── config.yaml              ← paramètres (seuils, chemins, enquête)
├── data/sample/             ← données d'exemple
│   ├── collecte.csv
│   └── objectifs.csv
├── src/
│   ├── load.py              ← chargement + contrôle colonnes
│   ├── indicators.py        ← indicateurs métier
│   ├── features.py          ← variables ML
│   ├── ml_risk.py           ← arbre de décision
│   └── ml_forecast.py       ← MLP prédiction
├── train_risk_model.py      ← entraînement arbre
├── train_forecast_model.py  ← entraînement MLP
├── run_pipeline.py          ← orchestrateur
├── export_report.py         ← rapport HTML
├── app.py                   ← dashboard Streamlit (optionnel)
├── models/                  ← modèles entraînés + métriques
├── output/                  ← exports générés
└── logs/                    ← journal d'exécution
```

---

## 6. Contrats de données (entrées)

### 6.1 Fichier `collecte.csv`

| Colonne | Type | Obligatoire | Description |
|---------|------|-------------|-------------|
| `date` | date (ISO) | Oui | Jour de soumission |
| `region` | texte | Oui | Région de collecte |
| `enqueteur_id` | texte | Oui | Identifiant enquêteur |
| `questionnaires_soumis` | entier ≥ 0 | Oui | Nombre soumis ce jour |
| `statut` | texte | Non | Info complémentaire |

**Volume démo :** ~868 lignes, période 2026-07-01 → 2026-07-28, 10 régions.

### 6.2 Fichier `objectifs.csv`

| Colonne | Type | Obligatoire | Description |
|---------|------|-------------|-------------|
| `region` | texte | Oui | Même libellé que dans `collecte.csv` |
| `objectif_questionnaires` | entier > 0 | Oui | Cible régionale |

**Volume démo :** 10 régions, objectif national = 1 660 questionnaires.

### 6.3 Fichier `config.yaml`

| Section | Paramètre | Valeur démo | Rôle |
|---------|-----------|-------------|------|
| `enquete` | code, nom, dates | ECAM-PROTO | Métadonnées affichées |
| `seuils.taux_alerte` | 0.70 | Alerte si taux < 70 % |
| `seuils.jours_inactivite` | 3 | Alerte si ≥ 3 jours sans soumission |
| `chemins` | collecte, objectifs, logs | chemins relatifs | Localisation des fichiers |

---

## 7. Spécifications fonctionnelles détaillées

### 7.1 Module indicateurs (`src/indicators.py`)

| Indicateur | Formule / règle | Sortie |
|------------|-------------------|--------|
| Taux national | Σ soumis / Σ objectifs | dict (soumis, objectif, taux, reste) |
| Taux par région | soumis_région / objectif_région | DataFrame + statut |
| Région en retard | taux < seuil (70 %) | drapeau `alerte = True` |
| Évolution quotidienne | cumul national jour par jour | courbe temporelle |
| Enquêteur inactif | jours depuis dernière soumission ≥ 3 | drapeau `inactif = True` |

### 7.2 Module features (`src/features.py`)

Transforme l'historique brut en **variables numériques** pour le ML.

**Features enquêteur (7 variables) :**

| Feature | Signification métier |
|---------|---------------------|
| `soumis_total` | Volume cumulé de questionnaires |
| `jours_actifs` | Nombre de jours avec ≥ 1 soumission |
| `moyenne_par_jour_actif` | Vitesse de collecte (fiches/jour actif) |
| `std_quotidien` | Irrégularité du rythme |
| `part_jours_zero` | Proportion de jours sans activité |
| `jours_depuis_activite` | Inactivité récente |
| `ecart_vs_moyenne_region` | Écart au volume moyen des collègues |

### 7.3 Modèle 1 — Arbre de décision (`src/ml_risk.py`)

| Élément | Spécification |
|---------|---------------|
| **Type** | Classification supervisée |
| **Algorithme** | `DecisionTreeClassifier` (scikit-learn) |
| **Classes** | Normal / À surveiller / Anormal |
| **Entrées** | 7 features enquêteur |
| **Sorties** | Classe + probabilités par classe + priorité de relance |
| **Entraînement** | Données réelles labellisées + profils synthétiques |
| **Profondeur max** | 4 (interprétabilité) |
| **Artefacts** | `models/arbre_risque_enqueteur.joblib`, `models/arbre_regles.txt` |

**Exemple de règles apprises (extrait) :**

```text
SI jours_depuis_activite ≤ 1.5        → Normal
SINON SI part_jours_zero > 0.55       → Anormal
SINON SI std_quotidien > 3.49         → Anormal
SINON                                 → À surveiller
```

**Métriques sur jeu de test (démo) :**

| Métrique | Valeur |
|----------|--------|
| Accuracy | 99,1 % |
| Échantillons test | 108 |
| Échantillons train | 323 |

> **Note :** score élevé car labels dérivés de règles + données synthétiques. À recalibrer avec labels réels INS.

### 7.4 Modèle 2 — MLP (`src/ml_forecast.py`)

| Élément | Spécification |
|---------|---------------|
| **Type** | Régression supervisée |
| **Algorithme** | `MLPRegressor` (scikit-learn), pas TensorFlow |
| **Architecture** | StandardScaler → (32, 16) ReLU → sortie linéaire |
| **Entrée** | Vecteur de 10 features : 7 points de courbe + progress + taux courant + pente |
| **Sortie** | Taux de réalisation final prédit (0–1+) par région |
| **Entraînement** | Courbes réelles découpées + trajectoires synthétiques (fast/slow/stall…) |
| **Artefacts** | `models/mlp_taux_final.joblib`, `models/metrics_mlp.json` |

**Métriques sur jeu de test (démo) :**

| Métrique | Valeur | Interprétation |
|----------|--------|----------------|
| MAE | 0,10 | Erreur absolue moyenne ~10 points de taux |
| R² | 0,39 | Pouvoir prédictif modéré (normal pour un proto) |
| Train / Test | 1 395 / 465 | |

### 7.5 Orchestrateur (`run_pipeline.py`)

Enchaîne automatiquement :
1. chargement ;
2. indicateurs ;
3. scoring arbre (si modèle présent) ;
4. prédiction MLP (si modèle présent) ;
5. exports CSV ;
6. rapport HTML ;
7. journal JSON horodaté.

**Gestion d'erreur :** si un modèle n'est pas entraîné, le pipeline continue avec les indicateurs seuls.

---

## 8. Sorties produites (livrables techniques)

### 8.1 Exports CSV (`output/`)

| Fichier | Contenu |
|---------|---------|
| `taux_par_region.csv` | Taux, reste, statut par région |
| `performance_enqueteurs.csv` | Bilan et inactivité par enquêteur |
| `risque_ml_enqueteurs.csv` | Score ML arbre + probabilités |
| `prediction_taux_final.csv` | Taux actuel vs prédit par région |

### 8.2 Rapport HTML

| Fichier | Contenu |
|---------|---------|
| `output/rapport_suivi.html` | Tableau de bord statique : métriques, alertes, scores ML, prédictions |

### 8.3 Journal d'exécution

| Fichier | Contenu |
|---------|---------|
| `logs/run_YYYYMMDDTHHMMSSZ.json` | Horodatage, indicateurs nationaux, alertes, résumé ML, chemins exports |

### 8.4 Modèles et documentation ML

| Fichier | Contenu |
|---------|---------|
| `models/arbre_risque_enqueteur.joblib` | Modèle arbre sérialisé |
| `models/arbre_regles.txt` | Règles lisibles (soutenance) |
| `models/metrics_arbre.json` | Métriques classification |
| `models/mlp_taux_final.joblib` | Modèle MLP sérialisé |
| `models/metrics_mlp.json` | Métriques régression |

---

## 9. Résultats obtenus sur le jeu de démonstration

*(Exécution de référence : 2026-08-13)*

### 9.1 Indicateurs nationaux

| Indicateur | Valeur |
|------------|--------|
| Questionnaires soumis | 1 575 |
| Objectif national | 1 660 |
| Taux de réalisation | 94,9 % |
| Reste à collecter | 85 |

### 9.2 Alertes règles métier

| Type | Résultat |
|------|----------|
| Régions en retard (< 70 %) | **Est** (58 %) |
| Enquêteurs inactifs (≥ 3 j) | **17** |

### 9.3 Score ML — arbre de décision

| Classe | Nombre d'enquêteurs |
|--------|---------------------|
| Normal | 13 |
| À surveiller | 18 |
| Anormal | 0 |

### 9.4 Prédiction MLP — taux final

| Région | Taux actuel | Taux prédit | Alerte |
|--------|-------------|-------------|--------|
| **Est** | 58,0 % | **52,5 %** | ⚠️ Risque |
| Sud-Ouest | 73,8 % | 72,0 % | OK |
| Nord-Ouest | 73,6 % | 74,9 % | OK |
| Extrême-Nord | 94,5 % | 92,6 % | OK |
| Autres régions | ≥ 99 % | ≥ 93 % | OK |

**Lecture décisionnelle :** l'Est est en retard aujourd'hui *et* le modèle anticipe un échec à l'objectif → **relance prioritaire**.

---

## 10. Stack technique

| Couche | Technologie | Version / remarque |
|--------|-------------|-------------------|
| Langage | Python | 3.12 |
| Manipulation données | pandas | 2.1+ |
| Configuration | PyYAML | |
| ML classification | scikit-learn DecisionTree | 1.4+ |
| ML régression | scikit-learn MLPRegressor | |
| Sérialisation modèles | joblib | |
| Dashboard (optionnel) | Streamlit | si réseau permet l'install |
| Rapport | HTML généré | sans dépendance lourde |

---

## 11. Mode d'exécution

### 11.1 Installation

```bash
cd ~/Projects/ins-suivi-collecte
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 11.2 Entraînement des modèles (une fois)

```bash
python train_risk_model.py        # arbre
python train_forecast_model.py    # MLP
```

### 11.3 Exécution du pipeline

```bash
python run_pipeline.py
# → output/rapport_suivi.html
```

### 11.4 Planification (production future)

Le pipeline peut être lancé quotidiennement via **cron** ou tâche planifiée Windows/Linux, sans modification du code.

---

## 12. Planning de réalisation

| Phase | Contenu | Statut |
|-------|---------|--------|
| S1 | Cadre, contrats fichiers, chargement, données d'exemple | ✅ |
| S2 | Indicateurs métier + exports + logs | ✅ |
| S3 | Features ML + arbre de décision | ✅ |
| S4 | MLP prédiction + intégration pipeline + rapport HTML | ✅ |
| S5 | Documentation, démo, soutenance | 🔄 En cours |

---

## 13. Limites connues et honnêteté scientifique

| Limite | Explication | Mitigation future |
|--------|-------------|-------------------|
| Données fictives | Pas encore branché sur export INS réel | Remplacer `data/sample/` par CSV anonymisé |
| Labels arbre simulés | Règles expert + synthétique, pas validation terrain | Labels validés par superviseurs INS |
| Accuracy arbre très haute | Patterns trop réguliers en démo | Recalibrer sur vraies données |
| R² MLP modéré (0,39) | Peu d'historique réel, courbes courtes | Plus de campagnes passées pour entraîner |
| Pas de temps réel | Exécution planifiée / manuelle | Connecteur BDD + scheduler INS |
| Streamlit optionnel | Install parfois bloquée par réseau | Rapport HTML suffit pour démo |

---

## 14. Perspectives d'évolution

1. **Brancher les exports réels** de la base de collecte INS (lecture seule, anonymisée).
2. **Recalibrer les modèles** avec labels validés par les superviseurs.
3. **Ajouter des features fines** : temps de remplissage, taux de non-réponse par question.
4. **Comparer MLP vs CNN 1D** sur les séries temporelles (exercice de comparaison ML).
5. **Exposer une API REST** si intégration Laravel souhaitée par l'INS.
6. **Automatiser** via cron sur un serveur de test INS.

---

## 15. Critères d'acceptation (démo stage)

| # | Critère | Validé |
|---|---------|--------|
| C1 | Le pipeline s'exécute sans erreur sur les données d'exemple | ✅ |
| C2 | Les indicateurs nationaux et régionaux sont cohérents | ✅ |
| C3 | L'arbre produit un score par enquêteur avec règles exportées | ✅ |
| C4 | Le MLP prédit un taux final par région | ✅ |
| C5 | Un rapport HTML lisible est généré | ✅ |
| C6 | Chaque exécution laisse une trace JSON | ✅ |
| C7 | La documentation permet de comprendre et relancer le système | ✅ |

---

## 16. Synthèse pour la soutenance (30 secondes)

> « J'ai conçu un prototype Python de pilotage de la collecte d'enquête à l'INS.  
> Il automatise le calcul des taux de réalisation, détecte les retards et l'inactivité,  
> puis applique deux modèles ML entraînés : un arbre de décision pour prioriser les enquêteurs à risque,  
> et un MLP pour anticiper si une région atteindra son objectif.  
> Le tout produit des exports, un rapport HTML et un journal traçable,  
> exécutable quotidiennement sur de simples fichiers CSV. »

---

*Document rédigé pour le projet de stage INS Cameroun — Prototype `ins-suivi-collecte`.*
