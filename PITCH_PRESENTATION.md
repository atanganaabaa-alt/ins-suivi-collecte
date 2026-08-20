# Pitch de présentation — projet de stage INS

**À lire / paraphraser devant ton chef de stage**  
**Durée cible :** 8–12 minutes + démo 3–5 minutes  
**Projet :** `ins-suivi-collecte`  
**Titre :** Prototype de pilotage de la collecte d’enquête avec détection de risque et prédiction ML

---

## 1. Accroche (30 secondes)

Bonjour. Pendant mon stage à l’INS, j’ai travaillé sur un problème concret du cœur de métier : **comment piloter une enquête pendant que la collecte est encore en cours**, avant qu’il soit trop tard pour relancer.

Les agents remplacent des questionnaires qui arrivent sur le serveur. Mais aujourd’hui, on sait souvent trop tard quelles régions sont en retard, quels enquêteurs sont inactifs ou à risque, et si une zone va atteindre son objectif à la clôture. Mon projet propose un **prototype Python** qui lit ces données, calcule des indicateurs, applique deux modèles d’apprentissage automatique, et produit un tableau de bord / rapport exploitable pour la direction.

---

## 2. Le problème (1–2 minutes)

Dans une enquête, la qualité du résultat final dépend d’abord de la qualité de la collecte. Or le suivi terrain repose encore souvent sur des Excel dispersés et des bilans manuels. Résultat :

- on découvre les retards **après** la clôture ;
- on ne priorise pas clairement qui relancer ;
- on n’a pas de trace claire de ce qui a été contrôlé et quand.

Ce n’est pas un problème « informatique périphérique ». C’est un problème de **pilotage statistique** : si on n’agit pas à temps, on rate les objectifs régionaux et on fragilise le calendrier national.

---

## 3. Ce que j’ai construit (2 minutes)

J’ai conçu une **chaîne de traitement automatisée**, pas un gros script qui fait tout d’un coup. Chaque étape a une entrée claire, une tâche unique, et une sortie documentée :

1. **Chargement** des données (`load.py`) — depuis un CSV de démo, ou une base qui simule le serveur INS, ou plus tard la vraie base en lecture seule ;
2. **Indicateurs métier** — taux de réalisation national et régional, régions en retard, enquêteurs inactifs ;
3. **Features ML** — transformation de l’historique en variables chiffrées (vitesse, inactivité, irrégularité, écart à la moyenne régionale…) ;
4. **Modèle 1 — arbre de décision** — classe chaque enquêteur : Normal / À surveiller / Anormal ;
5. **Modèle 2 — MLP** — prédit le taux final attendu pour chaque région ;
6. **Exports + journal** — CSV, rapport HTML, log JSON horodaté.

Le principe : **automatiser le contrôle et le pilotage**, pas remplacer le statisticien. On signale, on priorise, on anticipe. On ne « corrige » pas les questionnaires à l’aveugle.

---

## 4. Comment ça se déclenche (important pour le chef)

Ce n’est **pas** du temps réel à la seconde. Les questionnaires vont d’abord sur le serveur. Mon outil **relit** cette source à chaque exécution du pipeline — à la demande, ou plus tard chaque matin / toutes les heures via une planification (cron).

Pourquoi ce choix ? Pour un contexte statistique, c’est **plus simple, plus prévisible, plus facile à sécuriser**, et largement suffisant pour décider de relancer une région. Le vrai temps réel (signal dès chaque fiche) serait une évolution, pas le besoin immédiat du stage.

---

## 5. Les deux modèles ML (2–3 minutes — moment fort)

### Modèle 1 — Arbre de décision (qui relancer ?)

À partir de 7 variables (volume, vitesse, jours sans activité, irrégularité, etc.), l’arbre classe les enquêteurs. L’avantage pour l’INS : **c’est interprétable**. On peut montrer les règles dans `models/arbre_regles.txt`, par exemple :

- si l’enquêteur a soumis récemment → Normal ;
- s’il a beaucoup de jours vides → Anormal ;
- sinon → À surveiller.

Sur la démo : **13 Normal**, **18 À surveiller**, **0 Anormal**.

### Modèle 2 — MLP (où ira le taux final ?)

Le MLP regarde la **courbe de progression** d’une région et prédit le taux à la clôture. Phrase de démo :

> « Aujourd’hui l’Est est à 58 %. Le modèle prédit environ 52 % à la fin → il faut relancer **maintenant**. »

Sur la démo nationale : environ **94,9 %** de taux (1 575 / 1 660), **1 région en retard (Est)**, **17 enquêteurs inactifs** selon les règles simples.

Je suis transparente sur les limites : les données actuelles sont un jeu fictif réaliste ; les labels de l’arbre sont simulés ; le R² du MLP est modéré. Avec un export réel anonymisé de l’INS, on recalibre — le **cadre** est déjà prêt.

---

## 6. Positionnement (si on compare à d’autres modules)

Certains outils orchestent un LLM générique pour un besoin administratif. Mon projet, lui :

- touche au **cœur métier** (qualité / pilotage de collecte) ;
- utilise des **modèles entraînés** sur des indicateurs de collecte ;
- produit une **aide à la décision** pour relancer zones et enquêteurs.

---

## 7. Démo pas à pas — commandes et à quoi elles servent

Ouvre un terminal et suis dans l’ordre.

### Étape 0 — Aller dans le projet

```bash
cd ~/Projects/ins-suivi-collecte
```

**À quoi ça sert :** se placer dans le dossier du prototype.

### Étape 1 — Activer l’environnement Python

```bash
source .venv/bin/activate
```

**À quoi ça sert :** utiliser les librairies du projet (pandas, scikit-learn, etc.) sans polluer le système.

*(Si le venv n’existe pas encore :)*

```bash
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Étape 2 — (Optionnel) Simuler le serveur INS

```bash
python init_demo_db.py
```

**À quoi ça sert :** crée `data/server.db`, une mini-base comme le serveur. Ensuite, dans `config.yaml`, tu peux mettre `source.type: sqlite` pour montrer que le dashboard lit une base, pas seulement un CSV à la main.

*(Pour la démo rapide, tu peux laisser `source.type: csv` — ça marche déjà.)*

### Étape 3 — Entraîner l’arbre de décision (une fois)

```bash
python train_risk_model.py
```

**À quoi ça sert :**
- calcule les features enquêteur ;
- entraîne l’arbre Normal / À surveiller / Anormal ;
- sauve `models/arbre_risque_enqueteur.joblib` ;
- exporte les règles lisibles dans `models/arbre_regles.txt` ← **montre ce fichier au chef**.

### Étape 4 — Entraîner le MLP (une fois)

```bash
python train_forecast_model.py
```

**À quoi ça sert :**
- construit les courbes de taux par région ;
- entraîne le réseau (32, 16) pour prédire le taux final ;
- sauve `models/mlp_taux_final.joblib`.

### Étape 5 — Lancer toute la chaîne (le cœur de la démo)

```bash
python run_pipeline.py
```

**À quoi ça sert :**
1. charge les données (CSV ou base selon `config.yaml`) ;
2. calcule taux, alertes, inactivité ;
3. applique l’arbre + le MLP ;
4. écrit les exports dans `output/` ;
5. génère `output/rapport_suivi.html` ;
6. laisse une trace dans `logs/run_....json`.

### Étape 6 — Montrer le résultat

```bash
xdg-open output/rapport_suivi.html
```

*(ou double-clic sur le fichier dans le dossier `output/`)*

**À quoi ça sert :** ouvrir le rapport visuel — métriques nationales, régions en retard, score ML, prédictions MLP.

**Fichiers à citer / ouvrir si on te pose des questions :**

| Fichier | Message |
|---------|---------|
| `output/rapport_suivi.html` | « Voici le tableau de bord de pilotage » |
| `output/taux_par_region.csv` | « Voici les taux par région » |
| `output/risque_ml_enqueteurs.csv` | « Voici qui relancer en priorité » |
| `output/prediction_taux_final.csv` | « Voici où on risque de rater l’objectif » |
| `models/arbre_regles.txt` | « Voici les règles apprises, lisibles » |
| `logs/run_....json` | « Chaque exécution est tracée » |
| `CAHIER_DES_CHARGES.md` | « Voici le document de référence du projet » |

### Étape 7 — (Optionnel) Dashboard interactif

```bash
streamlit run app.py
```

**À quoi ça sert :** interface avec filtres date/région. Utile si Streamlit est installé ; sinon le HTML suffit largement pour convaincre.

---

## 8. Ce que je demande / prochaine étape avec l’INS

Pour passer du prototype à un outil vraiment branché :

1. un **export anonymisé** ou un accès **lecture seule** à la base de collecte ;
2. validation des **noms de colonnes / tables** (on adapte dans `config.yaml` sans tout recoder) ;
3. accord sur la **fréquence** de lancement (quotidien le matin, par exemple).

Le code est déjà prêt à lire MySQL/PostgreSQL via `source.type` + `INS_DATABASE_URL`.

---

## 9. Phrase de conclusion (20 secondes)

En résumé : j’ai livré un **prototype opérationnel** de pilotage de collecte — indicateurs métier + arbre de risque + prédiction MLP + rapport traçable — en Python, découpé en étapes claires, défendable pour l’INS, et évolutif vers la vraie base serveur. L’objectif n’est pas de remplacer les équipes terrain : c’est de leur donner **à temps** l’information pour agir.

---

## 10. Questions possibles & réponses courtes

| Question | Réponse |
|----------|---------|
| C’est du temps réel ? | Non, logique planifiée / à la demande — volontaire et adaptée. |
| Les données sont-elles réelles ? | Jeu fictif réaliste pour la démo ; le branchement serveur est prévu. |
| Pourquoi un arbre ? | Interprétable, on montre les règles au jury / à la direction. |
| Pourquoi un MLP ? | Pour anticiper le taux final, pas seulement constater le retard. |
| Ça remplace le SI ? | Non. Lecture seule + exports. Hors scope : CAPI, mobile, corrections auto. |
| Combien de temps pour le relancer ? | Moins d’une minute : `python run_pipeline.py` puis ouvrir le HTML. |

---

## Aide-mémoire chiffres démo (à avoir sous les yeux)

- Soumis : **1 575** / Objectif : **1 660** → **~94,9 %**
- Région en retard : **Est (~58 %)**
- Enquêteurs inactifs (règle ≥ 3 j) : **17**
- Score arbre : **13 Normal · 18 À surveiller · 0 Anormal**
- Prédiction MLP : **Est** en risque de manquer l’objectif (~52 %)

**Bonne présentation — tu as un vrai livrable, pas seulement une idée.**
