# Script de démonstration (≈ 4 min 30)

> Statut : **la vidéo MP4 reste à enregistrer** (aucun enregistrement d'écran n'a été réalisé automatiquement).
> Ce script donne le déroulé exact, les clics et le texte à dire.

## Préparation (avant d'enregistrer)

1. `streamlit run app.py` puis ouvrir http://localhost:8501 en plein écran (navigateur à 1440 × 900 ou plus).
2. Barre latérale → **↺ Recharger le scénario de démo** (état propre).
3. Outil d'enregistrement : Windows `Win + Alt + R` (Xbox Game Bar) ou OBS Studio (sortie MP4, 1080p, 30 i/s).
4. Ouvrir à côté `results/fig_energy.png` au cas où.

## Déroulé

| Temps | Écran / action | Texte à dire |
|---|---|---|
| 0:00 – 0:25 | Page **Dashboard** (KPI en haut) | « Les entreprises envoient souvent toutes leurs tâches IA au LLM le plus puissant. GreenMission AI décide quel LLM utiliser pour chaque tâche, sous budget environnemental, qualité et délais. Tout repose sur le dataset officiel : 60 LLM, 8 fournisseurs, snapshot du 18/11/2026. » |
| 0:25 – 0:50 | Onglet **Environnement**, curseur sur 1 000 tokens ; puis onglet **Performances** (nuage temps/énergie) | « À longueur égale, l'énergie varie de plus de 100× entre modèles. Les valeurs intermédiaires sont interpolées linéairement, jamais extrapolées. Les barres d'erreur sont l'incertitude du dataset. » |
| 0:50 – 1:20 | Page **Workflow Optimizer** : montrer le tableau des 10 tâches (types, tokens, seuils, délais, priorités, obligatoire/reportable) et les budgets (16 Wh, 200 s) | « Voici une journée type : extraction, traduction, résumé, analyse complexe, rédaction, programmation. Chaque tâche a un seuil de qualité mesuré par un benchmark pertinent, un délai et une priorité. » |
| 1:20 – 1:50 | Ouvrir l'expander **Comparer avec les baselines** après avoir cliqué **🚀 Lancer l'optimisation** — commencer par la ligne *Always Powerful* | « Stratégie classique : tout envoyer à GPT-5 (high). Estimation : 209 Wh, 71 g de CO₂e, 965 mL d'eau — et 10 délais sur 10 dépassés. » |
| 1:50 – 2:30 | Revenir en haut du résultat : KPI (12,64 Wh, −94 %) + tableau avec **justifications** + chronologie | « Notre MILP exact affecte toutes les tâches simultanément : 12,6 Wh, soit −94 % d'énergie, −95 % de carbone, −96 % d'eau, à charge identique et avec toutes les contraintes respectées, en 0,1 s. Chaque choix est justifié : ici, le LLM le plus sobre pour le script ETL n'est pas retenu car il ferait dépasser deux délais dans la file. » |
| 2:30 – 2:50 | Page **Benchmark & Sustainability** : graphiques en barres (rouge = invalide) | « Le choix glouton, tâche par tâche, paraît aussi sobre mais viole 3 délais : l'optimisation globale fait la différence quand les contraintes sont collectives. » |
| 2:50 – 3:40 | Page **Dynamic Simulation** : **▶️ Démarrer** → **Marquer comme terminées** (3 premières) → formulaire *Analyse incident sécurité* → **Ajouter et réoptimiser** ; montrer la barre de budget, la chronologie et le tableau des différences | « La journée avance : 3 tâches sont terminées, leurs décisions sont figées et leur consommation déduite. Une analyse d'incident urgente arrive. La réoptimisation l'affecte à o3, ne touche pas aux autres choix et reporte la tâche la moins prioritaire pour tenir budget et délais. Le report n'est pas une économie : la tâche reste en file. » |
| 3:40 – 4:10 | Workflow Optimizer : passer en mode **robuste**, k = 1, relancer ; puis section *Nominal vs robuste* de la page Benchmark | « Les estimations sont incertaines. En mode robuste, le budget est vérifié sur moyenne + k·σ : l'énergie prudente reste sous 16 Wh, au prix d'une tâche reportable différée. » |
| 4:10 – 4:30 | Retour Dashboard | « GreenMission AI : une méthode exacte, explicable, sans ML ni GPU, qui transforme le dataset officiel en décisions plus sobres. Impacts = estimations, qualité = proxy de benchmarks. » |

## Après l'enregistrement

* Exporter en MP4 (≤ 5 min), nommer `docs/GreenMission_AI_demo.mp4` (ou déposer le lien dans le README).
* Vérifier que le son est audible et que les chiffres sont lisibles.
