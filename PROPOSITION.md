# Proposition de stage — Plan B (version boostée ML)

**Lieu :** Institut National de la Statistique du Cameroun (INS)  
**Durée :** ~1 mois (échéance 31 août 2026)  
**Titre proposé :**

> Prototype de pilotage de la collecte d’enquête avec détection de risque
> par apprentissage automatique (arbre de décision)

---

## 1. Problème

Les agents recenseurs envoient des données vers le serveur INS, mais le suivi
reste souvent tardif. On découvre trop tard :

- quelles zones / régions sont en retard ;
- quels enquêteurs ont un comportement à risque (inactivité, rythme anormal) ;
- s’il faut relancer **maintenant**, avant la clôture.

## 2. Objectif

Prototype Python qui :

1. agrège les indicateurs de collecte (taux, retard, inactivité) ;
2. calcule des **features** de risque par enquêteur ;
3. classe chaque enquêteur via un **arbre de décision** :
   `Normal` / `À surveiller` / `Anormal` ;
4. produit un rapport + exports + journal d’exécution ;
5. (suite) prédiction du taux final par zone (MLP) si le temps le permet.

## 3. Positionnement

| | Module type Mailsoft | Ce projet |
|--|----------------------|-----------|
| Domaine | Processus admin | **Cœur métier statistique** (collecte) |
| IA | LLM générique déjà entraîné | **Modèles entraînés** sur indicateurs INS |
| Sortie | Aide à lire du courrier | **Pilotage / relance** de terrain |

## 4. Méthode

- Déclencheur planifié (`python run_pipeline.py`)
- Découplage : chargement → indicateurs → features → ML → export
- Stack 100 % Python (pandas + scikit-learn) — simple à défendre en 1 mois

## 5. Livrables

| Livrable | Description |
|----------|-------------|
| Pipeline + modèle | Code + `models/arbre_risque_enqueteur.joblib` |
| Règles de l’arbre | `models/arbre_regles.txt` (soutenance) |
| Rapport HTML / CSV | Pilotage + liste priorisée |
| Documentation | README + cette fiche |
| Démo | 10–15 min |

## 6. Planning restant

| Période | Contenu |
|---------|---------|
| Fait | Socle suivi + arbre de décision + rapport |
| Semaine suivante | MLP prédiction taux final (si données / temps) |
| Fin de stage | Polish démo, slides, limites & perspectives |

## 7. Hors scope (volontairement)

- Remplacement du CAPI / SI de production  
- Backend Laravel obligatoire  
- Temps réel strict “à la seconde”  
- Correction automatique des questionnaires  

## 8. Intérêt pour l’INS

Outil de **pilotage décisionnel** de la collecte, traçable, interprétable
(arbre lisible), reproductible d’une enquête à l’autre.
