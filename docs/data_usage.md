# Déclaration d'usage des données

| Donnée | Origine | Usage |
|---|---|---|
| `master_environmental_dataset.csv` (copie `.xlsx` reçue) | Organisateurs MindShift 3.0 (GDSC ENET'Com) | Seule source des caractéristiques des LLM : énergie, carbone, eau (moyenne et écart-type), temps avant premier token, débit, benchmarks de qualité, infrastructure. |
| Scénario `scenarios/demo_enterprise.json` | Créé par l'équipe (synthétique) | Liste de tâches d'entreprise (types, longueurs, seuils, délais, priorités) pour la démonstration. |
| Tâches aléatoires (`src/scenarios.py::random_tasks`) | Générées (graine fixe) | Tests de passage à l'échelle et de vérification par recherche exhaustive. |

**Aucune donnée externe** (API, autre dataset, modèle pré-entraîné, LLM) n'est utilisée. Aucune clé API n'est
nécessaire. Le dataset n'est pas redistribué dans le dépôt.
