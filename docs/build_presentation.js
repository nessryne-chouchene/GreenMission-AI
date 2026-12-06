const pptxgen = require("pptxgenjs");
const { applyTheme } = require("C:/Users/LENOVO/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/local-agent-mode-sessions/skills-plugin/be17ddca-c483-4d58-8edc-2c10bd6344d0/5386a07f-9512-4d8a-9ea7-6a44ba90644a/skills/pptx/scripts/apply_theme.js");

const OUT = process.argv[2];
const THEME = {
  name: "GreenMission", headFontFace: "Cambria", bodyFontFace: "Calibri",
  colors: { dk1: "1F2A30", lt1: "FFFFFF", dk2: "1B3A33", lt2: "EAF6EF",
    accent1: "1E8E5A", accent2: "5CC98E", accent3: "E0A030", accent4: "D0533F",
    accent5: "7A8A93", accent6: "2C5F2D", hlink: "1E8E5A", folHlink: "2C5F2D" },
};
const H = THEME.colors;
const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "GreenMission AI";
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "DARK", background: { color: H.dk2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.5, w: 8.8, h: 1.1, fontSize: 44, bold: true, color: C.background1, fontFace: THEME.headFontFace, valign: "bottom" }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 2.7, w: 8.8, h: 1.2, fontSize: 18, color: C.accent2, valign: "top" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT", background: { color: H.lt1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.3, w: 9.0, h: 0.7, fontSize: 28, bold: true, color: C.text2, fontFace: THEME.headFontFace, valign: "middle" }, text: "" } },
    { text: { text: "GreenMission AI · MindShift 3.0 · GDSC ENET'Com · 5–6 déc. 2026", options: { x: 0.5, y: 5.25, w: 5, h: 0.25, fontSize: 9, color: C.accent5 } } },
  ],
  slideNumber: { x: 9.0, y: 5.25, w: 0.5, h: 0.25, fontSize: 9, color: H.accent5 },
});

const T = (s, text, o) => s.addText(text, Object.assign({ isTextBox: true, fontSize: 14, color: C.text1, valign: "top", margin: 0 }, o));
const card = (s, x, y, w, h, fill, name) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill }, line: { color: fill }, objectName: name });
const dot = (s, x, y, label, fill) => { s.addShape(pres.shapes.OVAL, { x, y, w: 0.5, h: 0.5, fill: { color: fill }, line: { color: fill } });
  T(s, label, { x, y, w: 0.5, h: 0.5, align: "center", valign: "middle", bold: true, color: C.background1, fontSize: 16 }); };
const content = (title, section) => { const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section }); s.addText(title, { placeholder: "title" }); return s; };

// 1 Title ---------------------------------------------------------------
pres.addSection({ title: "Contexte" });
let s;
// 2 Problématique --------------------------------------------------------
s = content("Le réflexe du « modèle le plus puissant »", "Contexte");
T(s, "×252", { x: 0.5, y: 1.25, w: 3.6, h: 1.0, fontSize: 60, bold: true, color: C.accent1, fontFace: THEME.headFontFace });
T(s, "écart d'énergie estimée entre le LLM le plus et le moins énergivore pour une même réponse de 1 000 tokens (56 LLM, dataset officiel)", { x: 0.5, y: 2.3, w: 3.6, h: 1.0, fontSize: 13, color: C.text2 });
T(s, "209 Wh", { x: 0.5, y: 3.4, w: 3.6, h: 0.8, fontSize: 40, bold: true, color: C.accent4, fontFace: THEME.headFontFace });
T(s, "pour 10 tâches courantes toutes envoyées à GPT-5 (high) — et 10 délais sur 10 dépassés", { x: 0.5, y: 4.2, w: 3.6, h: 0.7, fontSize: 13, color: C.text2 });
const probs = [["Surdimensionnement", "Des LLM puissants pour extraire, traduire ou résumer."],
  ["Choix isolés", "Choisir le moins cher tâche par tâche ignore la file partagée, les délais cumulés et le budget global."],
  ["Incertitude & imprévus", "Les estimations varient ; des tâches urgentes arrivent en cours de journée."]];
probs.forEach(([h, b], i) => { const y = 1.25 + i * 1.25; card(s, 4.6, y, 4.9, 1.1, H.lt2, "prob" + i);
  dot(s, 4.8, y + 0.3, String(i + 1), H.accent1);
  T(s, h, { x: 5.5, y: y + 0.12, w: 3.8, h: 0.35, bold: true, fontSize: 15, color: C.text2 });
  T(s, b, { x: 5.5, y: y + 0.47, w: 3.8, h: 0.6, fontSize: 12 }); });
s.addNotes("Les modèles diffèrent de plus de 250 fois en énergie estimée pour la même réponse. Les entreprises sur-utilisent les gros modèles ; et l'optimisation tâche par tâche ignore les contraintes collectives.");

// 3 Solution -------------------------------------------------------------
pres.addSection({ title: "Solution" });
s = content("Solution : un moteur d'affectation", "Solution");
const steps = [["Catalogue", "Dataset officiel → 60 LLM × longueurs : énergie, carbone, eau (μ, σ), latence, benchmarks"],
  ["Optimisation globale", "MILP exact : quel LLM pour chaque tâche, quelles tâches reporter, sous qualité, délais, budgets"],
  ["Plan expliqué", "Affectations, chronologie, justification contrefactuelle de chaque choix"],
  ["Réoptimisation", "Tâche terminée, urgence, budget modifié : seules les tâches restantes sont recalculées"]];
steps.forEach(([h, b], i) => { const x = 0.5 + i * 2.3; card(s, x, 1.4, 2.1, 2.6, i === 1 ? H.accent1 : H.lt2, "step" + i);
  const dark = i === 1; dot(s, x + 0.15, 1.55, String(i + 1), dark ? H.dk2 : H.accent1);
  T(s, h, { x: x + 0.15, y: 2.15, w: 1.85, h: 0.65, bold: true, fontSize: 15, color: dark ? C.background1 : C.text2 });
  T(s, b, { x: x + 0.15, y: 2.85, w: 1.8, h: 1.1, fontSize: 12, color: dark ? C.background1 : C.text1 });
});
T(s, "Utilisateurs : équipes IA d'entreprise, DSI, responsables RSE. Aucun ML, aucun GPU, aucune clé API — 100 % local.", { x: 0.5, y: 4.3, w: 9, h: 0.6, fontSize: 14, italic: true, color: C.text2 });
s.addNotes("Le cœur du projet n'est pas un dashboard mais un moteur d'optimisation. Il part du dataset, résout un programme linéaire en nombres entiers et produit un plan explicable, réoptimisable.");

// 4 Innovation -----------------------------------------------------------
s = content("Innovation : global, robuste, dynamique", "Solution");
const inn = [["Global", "Toutes les tâches optimisées ensemble : file d'attente, délais cumulés, budgets partagés, priorités strictes.", H.accent1],
  ["Robuste", "Budgets vérifiés sur μ + k·σ (k réglable) : marge face à l'incertitude des estimations.", H.accent6],
  ["Dynamique", "Décisions exécutées figées, consommation déduite, tâches reportées gardées en file, diff ancien / nouveau plan.", H.accent3]];
inn.forEach(([h, b, col], i) => { const x = 0.5 + i * 3.05; card(s, x, 1.35, 2.85, 2.7, H.lt2, "inn" + i);
  s.addShape(pres.shapes.OVAL, { x: x + 0.2, y: 1.55, w: 0.6, h: 0.6, fill: { color: col }, line: { color: col } });
  T(s, h, { x: x + 0.2, y: 2.3, w: 2.45, h: 0.45, bold: true, fontSize: 20, color: C.text2, fontFace: THEME.headFontFace });
  T(s, b, { x: x + 0.2, y: 2.8, w: 2.45, h: 1.2, fontSize: 13 }); });
T(s, "+ Explicabilité : « le LLM le plus sobre n'est pas retenu car il ferait finir la tâche à 65,9 s > délai 60 s ».", { x: 0.5, y: 4.3, w: 9, h: 0.6, fontSize: 14, italic: true, color: C.accent1 });
s.addNotes("Trois briques complémentaires : optimisation globale, robuste, dynamique ; plus une justification contrefactuelle de chaque choix.");

// 5 Dataset --------------------------------------------------------------
s = content("Le dataset officiel alimente chaque calcul", "Solution");
const st = [["59 926", "lignes × 109 colonnes"], ["402", "snapshots quotidiens"], ["60", "LLM exploitables au 18/11/2026"], ["8", "fournisseurs"]];
st.forEach(([n, l], i) => { const x = 0.5 + i * 2.3; card(s, x, 1.25, 2.1, 1.25, H.lt2, "stat" + i);
  T(s, n, { x: x + 0.15, y: 1.35, w: 1.8, h: 0.6, fontSize: 30, bold: true, color: C.accent1, fontFace: THEME.headFontFace });
  T(s, l, { x: x + 0.15, y: 1.95, w: 1.8, h: 0.5, fontSize: 12, color: C.text2 }); });
T(s, [
  { text: "Énergie, carbone, eau : Mean / Std Combined (Wh, gCO2e, mL site + source)", options: { bullet: true, breakLine: true } },
  { text: "Temps : First AnswerToken (s) + MedianTokens/s ; Query Length = tokens générés", options: { bullet: true, breakLine: true } },
  { text: "Qualité : LiveCodeBench, GPQA Diamond, IFBench, AA-LCR, AIME 2025, Intelligence Index", options: { bullet: true, breakLine: true } },
  { text: "Un seul snapshot (le plus récent et complet) — aucun mélange de dates", options: { bullet: true } },
], { x: 0.5, y: 2.75, w: 5.4, h: 2.2, fontSize: 13, paraSpaceAfter: 6 });
card(s, 6.2, 2.75, 3.3, 2.2, H.lt2, "repairs");
T(s, "Qualité des données", { x: 6.4, y: 2.85, w: 3.0, h: 0.35, bold: true, fontSize: 14, color: C.accent4 });
T(s, "La copie .xlsx a été altérée par Excel : 22 998 dates jour/mois inversées et des décimales devenues des dates (ex. 6 992 temps de réponse). Réparation exacte, tracée, testée. 1 LLM exclu (doublons contradictoires).", { x: 6.4, y: 3.2, w: 2.95, h: 1.7, fontSize: 12 });
s.addNotes("Le dataset est la seule source des caractéristiques des LLM. Nous avons détecté et réparé de façon exacte la corruption Excel de la copie reçue.");

// 6 Architecture ---------------------------------------------------------
s = content("Architecture : simple, locale, testée", "Solution");
const mods = [["data_loader", "nettoyage, snapshot, catalogue"], ["mathematical_models", "interpolation, temps, μ + kσ, qualité"],
  ["optimizer", "MILP SciPy / HiGHS, diagnostics"], ["baselines · simulation · evaluation", "références, dynamique, expériences"]];
mods.forEach(([h, b], i) => { const y = 1.2 + i * 0.95; card(s, 0.5, y, 4.6, 0.8, i === 2 ? H.accent1 : H.lt2, "mod" + i);
  T(s, h, { x: 0.7, y: y + 0.08, w: 4.2, h: 0.35, bold: true, fontSize: 14, color: i === 2 ? C.background1 : C.text2, fontFace: "Courier New" });
  T(s, b, { x: 0.7, y: y + 0.43, w: 4.2, h: 0.3, fontSize: 12, color: i === 2 ? C.background1 : C.text1 }); });
card(s, 5.5, 1.2, 4.0, 2.7, H.dk2, "ui");
T(s, "Streamlit · 4 pages", { x: 5.7, y: 1.3, w: 3.6, h: 0.4, bold: true, fontSize: 16, color: C.background1 });
T(s, [{ text: "Dashboard & LLM Explorer", options: { bullet: true, breakLine: true } }, { text: "Workflow Optimizer", options: { bullet: true, breakLine: true } },
  { text: "Dynamic Simulation", options: { bullet: true, breakLine: true } }, { text: "Benchmark & Sustainability (export CSV)", options: { bullet: true } }],
  { x: 5.7, y: 1.8, w: 3.6, h: 2.0, fontSize: 13, color: C.background1, paraSpaceAfter: 6 });
T(s, "Python · pandas · NumPy · SciPy (HiGHS) · Streamlit · Plotly · pytest (39 tests)", { x: 5.5, y: 4.1, w: 4.0, h: 0.8, fontSize: 13, color: C.text2, italic: true });
s.addNotes("Une stack minimale. Le solveur HiGHS est inclus dans SciPy : aucune dépendance lourde. 39 tests automatisés, dont le parcours complet de l'interface.");

// 7 Modélisation ---------------------------------------------------------
s = content("Modélisation mathématique", "Solution");
const eqs = [["Interpolation", "E(x) = E₁ + (x − x₁)/(x₂ − x₁) · (E₂ − E₁) — pas d'extrapolation"],
  ["Temps", "T = First AnswerToken + (tokens − 1) / tokens·s⁻¹"],
  ["Robuste", "Ê = μ + k·σ  (marge prudente, pas un intervalle garanti)"],
  ["Variables", "x[i,j] ∈ {0,1} tâche → LLM ;  y[i] ∈ {0,1} report (tâches reportables)"],
  ["Contraintes", "1 LLM par tâche · qualité ≥ seuil · Σ e·x ≤ budget · fin cumulée (ordre EDF) ≤ délai"],
  ["Objectif", "lexicographique : ① tâches pondérées par priorité ② énergie / carbone / eau ③ temps"]];
eqs.forEach(([h, b], i) => { const y = 1.2 + i * 0.62;
  T(s, h, { x: 0.5, y, w: 1.7, h: 0.5, bold: true, fontSize: 14, color: C.accent1, valign: "middle" });
  card(s, 2.3, y, 7.2, 0.5, H.lt2, "eq" + i);
  T(s, b, { x: 2.45, y, w: 7.0, h: 0.5, fontSize: 13, valign: "middle", fontFace: "Cambria" }); });
T(s, "EDF : pour une affectation fixée, la règle de Jackson minimise le retard maximal → aucune solution réalisable perdue.", { x: 0.5, y: 4.95, w: 9, h: 0.3, fontSize: 11, italic: true, color: C.text2 });
s.addNotes("Aucune somme d'unités hétérogènes : l'objectif est lexicographique. On maximise d'abord les tâches exécutées pondérées par la priorité, puis on minimise l'impact choisi.");

// 8 Démonstration --------------------------------------------------------
pres.addSection({ title: "Résultats" });
s = content("Démonstration : une journée de 10 tâches", "Résultats");
const rows = [["Tâche", "LLM choisi", "Qualité / seuil", "Fin / délai (s)"],
  ["Extraction factures", "Llama 4 Maverick", "43 / 40", "3 / 15"],
  ["Traduction contrat", "Gemini 2.5 Flash", "27 / 25", "29 / 40"],
  ["Script ETL Python", "o3-mini", "72 / 70", "52 / 60"],
  ["Analyse risques", "Gemini 2.5 Flash", "79 / 78", "81 / 85"],
  ["Rédaction newsletter", "GPT-5 mini (minimal)", "21 / 20", "103 / 150"]];
s.addTable(rows.map((r, i) => r.map(c => ({ text: c, options: { bold: i === 0, color: i === 0 ? H.lt1 : H.dk1, fill: { color: i === 0 ? H.accent1 : (i % 2 ? H.lt2 : H.lt1) } } }))),
  { x: 0.5, y: 1.2, w: 5.6, colW: [1.7, 1.6, 1.15, 1.15], fontSize: 11, fontFace: "Calibri", border: { type: "solid", pt: 0.5, color: "D5DDDA" }, rowH: 0.36 });
T(s, "5 des 10 affectations du plan optimal (budget 16 Wh, 200 s)", { x: 0.5, y: 3.5, w: 5.6, h: 0.3, fontSize: 11, color: C.accent5, italic: true });
card(s, 6.4, 1.2, 3.1, 3.6, H.dk2, "dyn");
T(s, "Événement dynamique", { x: 6.6, y: 1.3, w: 2.8, h: 0.4, bold: true, fontSize: 15, color: C.accent2 });
T(s, [{ text: "3 tâches terminées : décisions figées, 1,77 Wh déduits", options: { bullet: true, breakLine: true } },
  { text: "Urgence : « Analyse incident sécurité » (GPQA ≥ 80, délai 110 s)", options: { bullet: true, breakLine: true } },
  { text: "Réoptimisation : o3 affecté, « Résumé rapport annuel » (basse priorité) reporté, 6 affectations inchangées", options: { bullet: true } }],
  { x: 6.6, y: 1.75, w: 2.75, h: 3.0, fontSize: 12, color: C.background1, paraSpaceAfter: 6 });
T(s, "Démo live : Workflow Optimizer → Dynamic Simulation → Benchmark", { x: 0.5, y: 4.0, w: 5.6, h: 0.6, fontSize: 14, bold: true, color: C.text2 });
s.addNotes("Passage à la démo live. Chaque LLM choisi est le plus sobre compatible, sauf le script ETL : le plus sobre ferait dépasser deux délais.");

// 9 Résultats ------------------------------------------------------------
s = content("Résultats : −94 % d'énergie, plan valide", "Résultats");
s.addChart(pres.charts.BAR, [{ name: "Énergie (Wh)", labels: ["Always Powerful", "Greedy", "Global (nominal)", "Global (robuste k=1)"], values: [209.02, 12.63, 12.64, 10.97] }], {
  x: 0.4, y: 1.15, w: 5.2, h: 3.4, barDir: "col", chartColors: [H.accent4, H.accent3, H.accent1, H.accent2],
  showTitle: true, title: "Énergie estimée, scénario démo (Wh)", titleFontSize: 12, titleColor: H.dk2, titleFontFace: "+mn-lt",
  showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 11, dataLabelColor: H.dk1, dataLabelFontFace: "+mn-lt", dataLabelFormatCode: "0.00",
  catAxisLabelColor: H.accent5, valAxisLabelColor: H.accent5, catAxisLabelFontSize: 10, valAxisLabelFontSize: 10, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
  valGridLine: { color: "E6EAEC", size: 0.5 }, catGridLine: { style: "none" }, showLegend: false, invertedColors: [H.accent4, H.accent3, H.accent1, H.accent2] });
T(s, "Rouge/orange = plan invalide (délais) · vert = valide. Robuste : 9/10 tâches (1 reportée).", { x: 0.5, y: 4.6, w: 5.1, h: 0.5, fontSize: 10, color: C.accent5, italic: true });
const kp = [["−94 %", "énergie", "−95 % carbone · −96 % eau, 10/10 tâches"], ["0 vs 3", "violations", "Global vs Greedy (délais de la file)"],
  ["15/15", "plans valides", "instances aléatoires (Greedy 12/15)"], ["24/24", "optimum exact", "= recherche exhaustive · ≤ 0,53 s à 25 tâches"]];
kp.forEach(([n, l, d], i) => { const y = 1.15 + i * 0.95; card(s, 5.9, y, 3.6, 0.82, H.lt2, "kpi" + i);
  T(s, n, { x: 6.05, y: y + 0.08, w: 1.35, h: 0.65, fontSize: 24, bold: true, color: C.accent1, valign: "middle", fontFace: THEME.headFontFace });
  T(s, l, { x: 7.45, y: y + 0.1, w: 2.0, h: 0.3, fontSize: 13, bold: true, color: C.text2 });
  T(s, d, { x: 7.45, y: y + 0.4, w: 2.0, h: 0.4, fontSize: 10 }); });
s.addNotes("À charge identique, moins 94 % d'énergie estimée par rapport à la stratégie classique. Le glouton semble aussi sobre mais viole 3 délais. Le MILP retrouve exactement l'optimum de la recherche exhaustive sur 24 instances.");

// 10 Limites -------------------------------------------------------------
pres.addSection({ title: "Conclusion" });
s = content("Limites et perspectives", "Conclusion");
card(s, 0.5, 1.2, 4.35, 3.0, H.lt2, "lim");
T(s, "Limites assumées", { x: 0.7, y: 1.3, w: 4.0, h: 0.4, bold: true, fontSize: 16, color: C.accent4 });
T(s, [{ text: "Impacts = estimations modélisées ; qualité = proxy de benchmarks", options: { bullet: true, breakLine: true } },
  { text: "Interpolation linéaire sur 3 longueurs ; pas de mesure à 2 000 tokens dans le snapshot récent", options: { bullet: true, breakLine: true } },
  { text: "File séquentielle unique ; prompt d'entrée et réseau non modélisés", options: { bullet: true, breakLine: true } },
  { text: "Tâches de démonstration synthétiques", options: { bullet: true } }], { x: 0.7, y: 1.8, w: 4.0, h: 3.0, fontSize: 13, paraSpaceAfter: 6 });
card(s, 5.15, 1.2, 4.35, 3.0, H.lt2, "persp");
T(s, "Perspectives", { x: 5.35, y: 1.3, w: 4.0, h: 0.4, bold: true, fontSize: 16, color: C.accent1 });
T(s, [{ text: "Exécution parallèle et capacités par fournisseur", options: { bullet: true, breakLine: true } },
  { text: "Calibrage des seuils de qualité sur les tâches réelles de l'entreprise", options: { bullet: true, breakLine: true } },
  { text: "Planification temporelle selon l'intensité carbone du réseau", options: { bullet: true, breakLine: true } },
  { text: "Intégration comme routeur devant une passerelle LLM", options: { bullet: true } }], { x: 5.35, y: 1.8, w: 4.0, h: 3.0, fontSize: 13, paraSpaceAfter: 6 });
s.addNotes("Nous présentons les impacts comme des estimations et la qualité comme un proxy. Les perspectives visent un déploiement comme routeur réel.");

// 11 Conclusion ----------------------------------------------------------
s = pres.addSlide({ masterName: "DARK", sectionTitle: "Conclusion" });
s.addText("Utiliser l'IA plus intelligemment", { placeholder: "title" });
s.addText("Une méthode exacte, explicable et sans ML qui transforme le dataset officiel en décisions plus sobres : −94 % d'énergie estimée à charge et qualité requises égales.", { placeholder: "body" });
T(s, "streamlit run app.py  ·  python -m pytest  ·  python -m src.evaluation", { x: 0.6, y: 4.6, w: 8.8, h: 0.4, color: C.background1, fontSize: 13, fontFace: "Courier New" });
s.addNotes("Merci. Place aux questions.");

(async () => { await pres.writeFile({ fileName: OUT }); await applyTheme(OUT, THEME); console.log("written", OUT); })();
