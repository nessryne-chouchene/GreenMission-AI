# Méthodologie scientifique

## 1. Cible et métrique de succès

* **Cible :** une *décision* — l'affectation (tâche → LLM ou report) d'un lot de tâches.
* **Métrique de succès :** impact environnemental estimé (énergie / carbone / eau) **d'un plan valide**, à
  **charge comparable** (même nombre de tâches exécutées), comparé à deux références : *Always Powerful* et *Greedy*.
  Un plan est valide s'il respecte qualité, délais, budgets, temps total et caractère obligatoire des tâches.
  Une consommation plus faible obtenue en exécutant moins de tâches n'est **pas** comptée comme une réduction.

## 2. Données

Snapshot unique (défaut : le plus récent dont le nombre de lignes exploitables ≥ 90 % du meilleur des 60 derniers
jours → 18/11/2026). Point exploitable = (LLM, longueur) avec énergie, carbone, eau (moyenne et écart-type),
`First AnswerToken (s)` et `MedianTokens/s` > 0. Les benchmarks sont agrégés par LLM (médiane des lignes du snapshot,
identiques dans la quasi-totalité des cas).

Réparations (copie Excel) : voir README §4 — inversion jour/mois des dates et décimales converties en dates, toutes
réversibles exactement ; comptages exposés dans l'interface et dans `results/dataset_snapshot.txt`.

## 3. Estimations

Pour une tâche de `x` tokens et un LLM observé aux longueurs `x1 < … < xm` :

* `E(x) = E_a + (x − x_a)/(x_b − x_a) · (E_b − E_a)` avec `[x_a, x_b]` l'intervalle contenant `x` ; même formule
  pour σ, le temps avant premier token et le débit ; `NaN` hors de `[x1, xm]`.
* `T(x) = TTFT(x) + (x − 1) / TPS(x)`.
* Robuste : `Ê = E + k·σ`, `k ≥ 0`.

## 4. Programme linéaire en nombres entiers

Ensembles : tâches `I`, LLM `J`, paires éligibles `P ⊆ I × J`, tâches reportables `R ⊆ I`, ordre EDF `π`.

```
min   lex( Σ_{i∈R} w_i y_i ,  Σ_{(i,j)∈P} c_ij x_ij ,  Σ_{(i,j)∈P} t_ij x_ij )
s.c.  Σ_j x_ij + [i∈R] y_i = 1                          ∀ i
      Σ_{(i,j)∈P} e^k_ij x_ij ≤ B^k − C^k                ∀ budget k ∈ {énergie, carbone, eau}
      Σ_{l : π(l) ≤ π(i)} Σ_j t_lj x_lj − M [i∈R] y_i ≤ D_i − t0     ∀ i avec délai
      Σ_{(i,j)∈P} t_ij x_ij ≤ T_max − t0
      x, y ∈ {0,1}
```

`w_i = (|I|+1)^(p_i − 1)` rend la priorité strictement lexicographique ; `c` = critère choisi (énergie, carbone,
eau ou temps) ; `C^k` = déjà consommé, `t0` = temps écoulé (session dynamique). Le lexicographique est résolu en
trois MILP successifs (HiGHS, `mip_rel_gap = 0`), chaque étape fixant la valeur optimale de la précédente.

**Pourquoi EDF ?** Pour des durées fixées, la règle de Jackson (Earliest Due Date) minimise le retard maximal sur
une machine. Donc si une affectation respecte tous les délais dans un ordre quelconque, elle les respecte dans
l'ordre EDF : fixer EDF préserve l'ensemble des affectations réalisables tout en gardant un modèle linéaire compact.

## 5. Vérifications

* Ré-évaluation indépendante de chaque plan (`evaluate_assignment`) ; un plan violant une contrainte serait
  marqué *error* et non *optimal*.
* Recherche exhaustive sur petites instances (`brute_force`) : accord 24/24 (expériences) et 16/16 (tests).
* Diagnostics d'irréalisabilité : tâche obligatoire sans LLM éligible (avec motifs), borne inférieure de budget,
  délai intenable avec les LLM les plus rapides, temps total.

## 6. Explicabilité

Pour chaque tâche exécutée : nombre de LLM éligibles, benchmark et seuil ; si le LLM le plus sobre n'est pas retenu,
on rejoue le plan avec ce LLM (contrefactuel) et on affiche la contrainte qu'il violerait.
