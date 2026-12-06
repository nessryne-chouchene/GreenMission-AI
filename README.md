# 🌿 GreenMission AI — Intelligent LLM Resource Optimizer

> **MindShift 3.0 (GDSC ENET'Com, 5–6 décembre 2026)** — Défi « Vers une intelligence durable »
> Un gestionnaire des ressources environnementales des LLM : il décide **quel LLM exécute quelle tâche**,
> sous **budget environnemental**, **exigences de qualité** et **délais**, avec une méthode **exacte** (MILP),
> **sans Machine Learning**, 100 % locale, à partir du dataset officiel `master_environmental_dataset.csv`.

---

## 1. Problématique

Une entreprise exécute chaque jour des dizaines de tâches IA (extraction, traduction, résumé, rédaction,
programmation, analyse complexe). Par simplicité, elles sont souvent toutes envoyées au modèle le plus puissant,
alors que beaucoup pourraient être traitées par des LLM bien plus sobres **avec une qualité suffisante**.
À l'inverse, choisir « le moins cher » tâche par tâche ignore les contraintes **collectives** : une file
d'attente partagée, des délais cumulés, un budget global.

**Question :** comment répartir un ensemble de tâches entre les LLM disponibles pour **minimiser l'impact
environnemental estimé** (énergie, carbone ou eau) tout en garantissant la **qualité** requise, les **délais**,
les **priorités** et les **budgets** — et comment **s'adapter** quand une tâche urgente arrive ?

## 2. Innovation

| Brique | Ce qu'elle apporte |
|---|---|
| **Optimisation globale multi-tâches** | Un MILP exact affecte toutes les tâches simultanément (pas tâche par tâche) en tenant compte de la file partagée, des délais cumulés et des budgets. |
| **Optimisation robuste** | Les estimations du dataset ont un écart-type : le mode robuste vérifie les budgets sur `moyenne + k·σ` (k réglable). |
| **Réoptimisation dynamique** | Les décisions exécutées sont figées, la consommation est déduite, les tâches reportées restent en file ; seules les tâches restantes sont réoptimisées. |
| **Explicabilité** | Chaque affectation est justifiée, y compris par un **contrefactuel** : « le LLM le plus sobre n'est pas retenu car il ferait dépasser tel délai ». |

## 3. Architecture

```text
GreenMission-AI/
├── app.py                      # point d'entrée Streamlit (navigation 4 pages)
├── pages/
│   ├── 1_Dashboard.py          # Dashboard & LLM Explorer
│   ├── 2_Workflow_Optimizer.py # édition des tâches, budgets, optimisation
│   ├── 3_Dynamic_Simulation.py # tâches terminées, nouvelle tâche, budget, réoptimisation
│   └── 4_Benchmark_Sustainability.py # comparaison des stratégies, export CSV
├── src/
│   ├── data_loader.py          # lecture CSV/XLSX, réparations, sélection du snapshot, catalogue
│   ├── mathematical_models.py  # interpolation, temps, robustesse, proxys de qualité
│   ├── optimizer.py            # MILP lexicographique (SciPy/HiGHS), évaluation, diagnostics
│   ├── baselines.py            # Always Powerful, Greedy
│   ├── simulation.py           # session dynamique, diff de plans
│   ├── evaluation.py           # expériences, recherche exhaustive, figures
│   ├── scenarios.py, state.py, charts.py, ui.py
├── scenarios/demo_enterprise.json   # scénario de démonstration (tâches synthétiques)
├── tests/                      # 39 tests pytest (modèles, optimiseur, exactitude, UI)
├── results/                    # résultats expérimentaux réellement obtenus (CSV + PNG)
├── docs/                       # méthodologie, script de démo, présentation, déclaration d'usage
├── data/                       # emplacement du dataset officiel (non versionné)
├── requirements.txt · LICENSE · .gitignore
```

Flux : `dataset officiel → data_loader (nettoyage, snapshot unique) → catalogue (LLM × longueurs)
→ mathematical_models (estimations) → optimizer (MILP) / baselines → evaluation → interface Streamlit`.

## 4. Dataset officiel

* Fichier : `master_environmental_dataset.csv` (59 926 lignes × 109 colonnes, 402 snapshots du 10/09/2025 au 18/11/2026,
  8 fournisseurs). Une version `.xlsx` est aussi acceptée.
* **Snapshot par défaut : 18/11/2026** (le plus récent ; 60 LLM exploitables, longueurs 300 / 1 000 / 1 500 tokens).
  Une seule date est utilisée à la fois — aucun mélange silencieux. Le snapshot est sélectionnable dans la barre latérale.
* `Query Length` = **tokens générés en sortie** (pas la taille du prompt).
* Colonnes utilisées (noms réels) :
  * Environnement : `Mean/Std Combined Energy (Wh)`, `Mean/Std Combined Carbon (gCO2e)`,
    `Mean/Std Combined Water (Site & Source, mL)`.
  * Performance : `First AnswerToken (s)` (inclut la phase de réflexion), `MedianTokens/s`.
  * Qualité : `LiveCodeBench (Coding)`, `GPQA Diamond (Scientific Reasoning)`, `IFBench (Instruction Following)`,
    `AA-LCR (Long Context Reasoning)`, `AIME 2025 (Competition Math)`, `Artificial Analysis Intelligence Index`.
  * Contexte : `Company`, `Size`, `Host`, `Hardware`, `ContextWindow`, `PUE`, `WUE (Site)`, `WUE (Source)`, `CIF`.
* **Qualité des données (constatée, corrigée de façon déterministe et tracée)** — la copie `.xlsx` reçue a été
  altérée par Excel (séparateur de date « . ») :
  * 22 998 dates `SnapshotDate` avec jour/mois inversés → rétablies (on retrouve exactement 402 dates du 10/09/2025 au 18/11/2026) ;
  * des décimales converties en dates (ex. `8.11` s → 11/08/2026) dans `First AnswerToken (s)` (6 992 cellules),
    `MedianTokens/s` (568), `PUE`, `WUE`… → restaurées exactement (`jour.mois`, toutes en 2026 à minuit) ;
  * `--` = valeur manquante ; signe moins Unicode `−` normalisé ;
  * au 18/11/2026, `DeepSeek V3 (DeepSeek)` a deux lignes contradictoires pour la même longueur → **exclu** (pas de choix arbitraire).
  Ces réparations sont sans effet sur un CSV propre. Détails : onglet *Données & qualité* du Dashboard.
* Aucune donnée officielle n'est fabriquée. Les **tâches** du scénario sont synthétiques ; les caractéristiques des LLM
  proviennent exclusivement du dataset.

> **Droits de redistribution.** Les conditions de redistribution du dataset ne sont pas précisées dans le cahier des
> charges : le dataset **n'est pas inclus** dans le dépôt (`data/` est ignoré par Git). Copiez le fichier fourni par
> les organisateurs dans `data/` (voir §6). La licence MIT ne couvre que le code.

## 5. Méthodes mathématiques

**Estimation environnementale.** Valeur exacte du dataset aux longueurs observées ; entre deux points,
interpolation linéaire `E(x) = E1 + (x − x1)/(x2 − x1) · (E2 − E1)` appliquée à l'énergie (Wh), au carbone (gCO2e)
et à l'eau (mL), ainsi qu'à leurs écarts-types. **Pas d'extrapolation** : hors de la plage observée d'un LLM,
celui-ci est inéligible pour la tâche.

**Temps d'exécution.** `T = First AnswerToken + (tokens − 1) / MedianTokens/s`. `First AnswerToken` contient déjà la
réflexion des modèles de raisonnement et le premier token ; le débit s'applique aux tokens restants (pas de double comptage).

**Qualité (proxy).** Un benchmark explicite par type de tâche (points /100) :
Extraction → IFBench · Résumé → AA-LCR · Programmation → LiveCodeBench · Analyse complexe → GPQA Diamond ·
Mathématiques → AIME 2025 · Traduction, Rédaction → Artificial Analysis Intelligence Index (le dataset ne contient pas
de benchmark multilingue). Un score est un **indicateur de capacité, pas une probabilité de réussite**. Benchmark non
mesuré → LLM inéligible pour ce type.

**Incertitude.** Mode *nominal* : moyenne. Mode *robuste* : `moyenne + k·σ` (k réglable, défaut 1). C'est une marge
prudente, **pas un intervalle de confiance garanti**.

**Modèle d'optimisation (MILP, SciPy `milp` / HiGHS).**
* Variables : `x[i,j] ∈ {0,1}` (tâche i → LLM j, créées seulement pour les paires éligibles), `y[i] ∈ {0,1}` report
  d'une tâche reportable.
* Contraintes : `Σj x[i,j] + y[i] = 1` (y absent pour les tâches obligatoires) ; qualité ≥ seuil, longueur couverte,
  disponibilité (éligibilité) ; budgets `Σ e[i,j]·x[i,j] ≤ B − consommé` pour l'énergie / le carbone / l'eau ;
  file séquentielle en ordre **EDF** : pour chaque tâche i, `Σ_{k ≤ i} Σj t[k,j]·x[k,j] − M·y[i] ≤ D[i] − t0` ;
  temps total ≤ maximum. Pour une affectation fixée, l'ordre EDF minimise le retard maximal sur une machine
  (règle de Jackson) : fixer cet ordre ne supprime aucune solution réalisable.
* Objectif **lexicographique** (aucune somme d'unités hétérogènes) :
  1. maximiser le nombre pondéré de tâches exécutées (poids `(n+1)^(p−1)` : une priorité supérieure domine strictement) ;
  2. minimiser l'objectif environnemental choisi (énergie, carbone, eau ou temps) ;
  3. départager par le temps total.
* Toute solution est **ré-évaluée indépendamment** ; une solution violant une contrainte serait rejetée (jamais
  présentée comme optimale). Si le problème est irréalisable, un **diagnostic** est affiché (tâche sans LLM éligible,
  borne inférieure de budget, délai intenable…).

## 6. Installation

Prérequis : Python 3.12 (testé sous Windows 11), aucun GPU, aucune clé API.

```bash
python -m venv .venv
# Windows : .venv\Scripts\activate    —    Linux/macOS : source .venv/bin/activate
pip install -r requirements.txt
```

Placez le dataset officiel dans `data/` :
`data/master_environmental_dataset.csv` (ou `data/master_environmental_dataset.xlsx`).
Le premier chargement d'un `.xlsx` prend ~1,5 min (lecture Excel) ; un cache `data/processed/` est ensuite utilisé (~2 s).

> Windows : si le dossier du projet a un chemin très long (> ~150 caractères), `pyarrow` (dépendance de Streamlit)
> peut échouer avec « Nom de fichier ou extension trop long ». Placez le projet (ou le venv) dans un chemin court.

## 7. Exécution

```bash
streamlit run app.py
```

Pages : **Dashboard & LLM Explorer** · **Workflow Optimizer** · **Dynamic Simulation** · **Benchmark & Sustainability**.
Le scénario de démonstration est chargé par défaut (bouton « Recharger le scénario de démo » dans la barre latérale).

## 8. Reproduction des expériences

```bash
python -m src.evaluation
```

Régénère `results/` : `demo_comparison.csv`, `demo_plan_*.csv`, `robust_sensitivity.csv`, `scalability.csv`
(5, 10, 25 tâches × 5 tirages), `exactness_vs_bruteforce.csv`, `dynamic_diff.csv`, `dynamic_summary.csv`,
`dataset_snapshot.txt` et les figures `fig_*.png` (export PNG via `kaleido`, optionnel : `pip install kaleido`,
nécessite Chrome).

## 9. Tests

```bash
python -m pytest -q
```

**39 tests, tous exécutés et réussis** (dernière exécution : 39 passed en ~19 s) : chargement et réparations du
dataset, snapshot unique, interpolation, calculs environnementaux et temporels, mode robuste, proxys de qualité,
respect des budgets / qualité / délais / priorités, affectation unique, détection d'irréalisabilité, tâches
reportables, absence d'extrapolation, baselines, **comparaison à la recherche exhaustive** (16 instances),
passage à l'échelle 5/10/25 tâches, session dynamique (décisions conservées, ressources déduites, file de report)
et **parcours utilisateur complet des 4 pages** (Streamlit `AppTest`). L'application a aussi été testée manuellement
dans un navigateur.

## 10. Résultats (réellement obtenus — `results/`)

Scénario de démonstration : 10 tâches (6 types), budget énergie 16 Wh, temps max 200 s, objectif énergie,
snapshot 18/11/2026. Valeurs **estimées** (moyennes attendues).

| Stratégie | Valide | Violations | Exécutées | Énergie (Wh) | Carbone (g) | Eau (mL) | Temps (s) |
|---|---|---|---|---|---|---|---|
| Always Powerful (GPT-5 high) | ❌ | 12 (10 délais, budget, temps) | 10/10 | 209.02 | 71.07 | 965.2 | 977.5 |
| Greedy | ❌ | 3 délais | 10/10 | 12.63 | 3.31 | 31.5 | 153.7 |
| **Optimisation globale (nominal)** | ✅ | 0 | 10/10 | **12.64** | **3.56** | **39.0** | 139.8 |
| Optimisation globale (robuste, k=1) | ✅ | 0 | 9/10 (1 reportée) | 10.97 (prudent : 14.88) | 3.22 | 38.1 | 113.7 |

* À **charge identique** (10/10 tâches), l'optimisation globale réduit l'impact estimé de **−94,0 % (énergie)**,
  **−95,0 % (carbone)** et **−96,0 % (eau)** par rapport à *Always Powerful*, tout en respectant toutes les contraintes.
* *Greedy* est 0,09 % moins énergivore mais **viole 3 délais** : il choisit Gemini 2.5 Flash pour le script ETL alors
  que la file cumulée ne le permet pas ; l'optimiseur choisit o3-mini (+0,02 Wh) et tient les délais.
* Le mode robuste exécute 9 tâches : la tâche reportable « Résumé rapport annuel » est reportée pour que l'estimation
  prudente reste sous 16 Wh. Sa consommation inférieure n'est **pas** une économie à charge comparable (le report
  n'est pas une économie définitive).
* Sensibilité à k (`robust_sensitivity.csv`) : 10 tâches exécutées pour k ≤ 0,5, 9 pour k = 1, 8 pour k ≥ 1,5.
* Dynamique (`dynamic_diff.csv`) : après 3 tâches terminées puis l'arrivée de « Analyse incident sécurité »
  (GPQA ≥ 80, délai 110 s, obligatoire), la réoptimisation affecte o3, conserve les 3 décisions exécutées et reporte
  « Résumé rapport annuel » (basse priorité) ; les 6 autres affectations sont inchangées.
* Instances aléatoires (`scalability.csv`, 5 tirages par taille) : optimisation globale **15/15 plans valides**,
  Greedy 12/15 (3 dépassements de budget ou de temps total ; l'optimiseur reporte alors une tâche reportable),
  Always Powerful 0/15 ; quand Greedy est valide, il obtient la même énergie que l'optimum (les contraintes ne sont
  alors pas liantes). Temps de calcul moyen du MILP : 0,06 s (5 tâches), 0,11 s (10), 0,38 s (25 tâches), maximum 0,53 s.
* Exactitude (`exactness_vs_bruteforce.csv`) : sur 24 instances (4–5 tâches, 8 LLM, objectifs énergie et carbone),
  le MILP retrouve **exactement** l'optimum de la recherche exhaustive (20 réalisables + 4 irréalisables détectées).

## 11. Limites

* Les impacts sont des **estimations modélisées** par le dataset (pas des mesures de l'entreprise) ; l'interpolation
  linéaire entre 300, 1 000 et 1 500 tokens suppose une variation régulière, alors que certaines séries du dataset ne
  sont pas monotones.
* La qualité est un **proxy de benchmark** ; il n'existe pas de benchmark de traduction dans le dataset
  (Intelligence Index utilisé). Un seuil ne garantit pas la réussite d'une tâche précise.
* Exécution **séquentielle** (une file) : pas de parallélisme ni de capacité par fournisseur ; latence réseau,
  longueur du prompt et coût du contexte d'entrée non modélisés (le dataset ne les fournit pas).
* Le snapshot par défaut ne contient pas de mesure à 2 000 tokens : ces tâches sont déclarées irréalisables plutôt
  qu'extrapolées.
* Le mode robuste utilise un écart-type interpolé ; `moyenne + k·σ` n'est pas un intervalle de confiance.
* Les tâches de démonstration sont synthétiques.

## 12. Livrables

* Présentation (10 diapositives) : `docs/GreenMission_AI_presentation.pptx` (+ `.pdf`) · Script de démonstration : `docs/demo_script.md`
* Méthodologie détaillée : `docs/methodology.md` · Déclaration d'usage des données : `docs/data_usage.md`

## Licence

Code sous licence **MIT** (voir `LICENSE`). Le dataset officiel reste soumis aux conditions des organisateurs de
MindShift 3.0 et n'est pas couvert par cette licence.
