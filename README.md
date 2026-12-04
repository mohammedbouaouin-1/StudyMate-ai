# StudyMate AI

Assistant de révision qui transforme des supports de cours (PDF, TXT, Markdown) en quiz corrigés, suit la progression par notion et recommande les prochaines révisions.

## Organisation du projet

```text
studymate/
├── app/
│   ├── main.py                         # Point d'entrée Streamlit & navigation
│   ├── styles.py                       # Thème éditorial & composants HTML/CSS
│   └── views/
│       ├── dashboard.py                # Accueil & priorités du jour
│       ├── courses.py                  # Import, sections, notions & fiches de synthèse
│       ├── tutor.py                    # Tuteur IA (RAG TF-IDF local)
│       ├── quiz.py                     # Génération, passation et correction
│       ├── flashcards.py               # Fiches Bristol recto / verso
│       └── analytics.py                # Statistiques, planning SM-2 et benchmark ML
├── src/
│   ├── config.py                       # Variables d'environnement (.env)
│   ├── models/
│   │   └── schemas.py                  # Schémas Pydantic
│   ├── repository/
│   │   ├── database.py                 # Schéma SQLite et connexion
│   │   ├── document_repository.py      # CRUD documents, sections et notions
│   │   ├── quiz_repository.py          # Persistance des quiz et questions
│   │   └── attempt_repository.py       # Persistance des tentatives et réponses
│   ├── services/
│   │   ├── document_service.py         # Extraction PDF / texte (PyMuPDF)
│   │   ├── content_service.py          # Découpage en sections et notions
│   │   ├── retrieval_service.py        # Recherche sémantique TF-IDF + cosinus
│   │   ├── llm_service.py              # Appels LLM (Gemini, Ollama, Mock)
│   │   ├── quiz_service.py             # Génération, validation et correction
│   │   ├── analytics_service.py        # Statistiques et DataFrames Pandas
│   │   ├── recommendation_service.py   # Moteur de recommandation à règles
│   │   └── spaced_repetition.py        # Planification SM-2
│   └── ml/
│       ├── simulator.py                # Simulation de révisions (linéaire vs adaptatif)
│       └── model.py                    # Comparaison Scikit-learn & feature importance
├── notebooks/
│   └── evaluation_ml.ipynb             # Expérimentation et graphiques comparatifs
├── data/
│   └── sample_course.md                # Cours de test prêt à importer
├── tests/                              # Suite de tests pytest
├── requirements.txt
└── .env.example
```

## Installation (Windows / PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Pour utiliser **Google Gemini**, éditez `.env` :

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=votre_cle_api
GEMINI_MODEL=gemini-3.8-flash
```

Pour tester sans clé API, laissez `LLM_PROVIDER=mock`.

## Utilisation

```powershell
# Lancer l'application Streamlit
streamlit run app/main.py

# Lancer les tests
pytest -v

# Vérifier le style du code
ruff check src app tests
```

## Refonte V2

- Interface marron noyer et crème, CSS indépendant dans `app/assets/studymate.css`.
- Tableau de bord avec accès rapides et révisions ciblées.
- Tuteur conversationnel : recherche lexicale TF-IDF, extraits consultables et refus si aucun passage ne correspond.
- Recherche dans la bibliothèque et confirmation avant suppression.
- Quiz ciblés, contrôle du contexte et prévention des soumissions répétées.
- Index SQLite pour les jointures.
- Comparaison ML sur données synthétiques, séparation par étudiant lorsque possible et régression logistique choisie à l'avance.

### Limites

Le mode mock sert à démontrer l'interface et ne fournit pas de véritables réponses IA. Les probabilités ML sont expérimentales et ne constituent pas une validation sur des étudiants réels. Le score TF-IDF mesure la similarité lexicale, pas la véracité d'une réponse. Les tests et le rendu en navigateur doivent être vérifiés avant fusion.

## V2.1 — Révision active

- Quiz question par question : navigation libre, réponses conservées dans la session, correction locale sans appel au modèle IA.
- Flashcards : auto-évaluation après révélation, notes SM-2 (1, 3, 5) et échéances enregistrées dans SQLite.
- Planning : charge hebdomadaire, filtres par cours et période, accès aux révisions et export CSV.
- Le schéma SQLite ajoute la table `flashcard_reviews` au démarrage sans supprimer les tables existantes.

### Comprendre le code

| Module | Rôle |
|---|---|
| `app/views/quiz.py` | Interface et état du quiz |
| `src/services/quiz_service.py` | Génération et correction |
| `src/services/flashcard_review.py` | Calcul pur de l'intervalle SM-2 |
| `src/repository/flashcard_repository.py` | Stockage des échéances |
| `app/views/planning.py` | Vue hebdomadaire et navigation |

### Vérification

```powershell
python -m compileall -q app src tests
python -m pytest -v
````

GitHub Actions exécute automatiquement les tests sur Python 3.12. Les tests Streamlit AppTest vérifient la navigation et les erreurs d'exécution, pas le rendu visuel réel. Les sessions de quiz non terminées sont conservées en mémoire seulement. Les données SQLite restent locales et l'application n'est pas conçue pour plusieurs utilisateurs isolés.

## V2.2 — Fiabilité et confidentialité

- Détection des imports identiques par SHA-256 et validation de la signature PDF.
- Vérification des titres de sections cités et des extraits générés, sans garantie de vérité scientifique.
- Page Paramètres : fournisseur IA, état de configuration et confidentialité. Aucun secret n'est affiché.
- Meilleure lisibilité sur mobile et navigation clavier.
- Tests supplémentaires sur les imports, les références et les parcours interactifs.
- Workflow Interface StudyMate : vérification Chromium et captures disponibles dans les artefacts GitHub Actions. Playwright est utilisé uniquement dans la CI.

### Architecture et soutenance

L'interface Streamlit appelle les services Python, qui utilisent les repositories pour accéder à SQLite. TF-IDF est une recherche lexicale et non une preuve de vérité. Gemini et Ollama génèrent les réponses et quiz ; la correction des quiz reste déterministe et locale. Les prédictions ML proviennent d'une simulation, et SM-2 organise les échéances de flashcards. L'application est mono-utilisateur et n'est pas conçue pour un hébergement public multi-utilisateur sans authentification ni isolation des données.

## Identité Carnet Noyer

Palette : noyer `#805236`, café `#633D28`, caramel `#C49A70`, crème `#F7F2EA`, kraft `#EFE5D7` et encre `#33251E`. Les titres utilisent Georgia, sans police externe. Le tableau de bord adapte son message aux cours importés, aux quiz réalisés et aux notions recommandées. Les textes suivent l’image d’un carnet de travail, sans cacher les fonctions derrière des noms ambigus.

## Les ratures utiles et les marges

Le carnet d’erreurs regroupe les questions ratées au moins une fois. Le dernier résultat de chaque question détermine son état : à reprendre ou retrouvée depuis. Retenter le quiz original met à jour cet état sans inventer de score. Une bonne réponse ne prouve pas une maîtrise durable.

Dans Mes cours, l’onglet « Dans les marges » conserve une annotation éditable par section, dans SQLite. Les notes ne sont pas incluses dans les requêtes IA. La suppression du cours supprime ses annotations et son historique associé.

`src/repository/notebook_repository.py` contient les requêtes et le modèle de données ; `app/views/mistakes.py` affiche le carnet. Les tests vérifient les transitions d’état, la persistance et la suppression en cascade.

## Mon rendez-vous avec le cours

La page Rendez-vous propose une séance de 5, 10 ou 20 minutes, à raison d'une minute estimée par fiche. Le service `src/services/revision_session.py` sélectionne les questions existantes : erreurs non résolues (les plus répétées d'abord), échéances dépassées, notions fragiles (réussite < 60 %), puis fiches non évaluées. Si le stock est insuffisant, la séance est plus courte. Aucun nouvel appel IA n'est nécessaire.

Le parcours de rappel actif affiche la question puis la réponse, et enregistre une auto-évaluation SM-2. Cette auto-évaluation n'est pas un score de quiz ; seules les réponses aux quiz originaux modifient l'état du carnet d'erreurs. Les erreurs non résolues et les notions fragiles peuvent donc être proposées même avant l'échéance SM-2. La séance en cours reste en mémoire Streamlit ; les évaluations déjà enregistrées restent en base SQLite.

Les tests de sélection vérifient les priorités, le budget, les doublons et l'absence de fiches. Un test AppTest vérifie le parcours de la séance.

## Le fil des connaissances

La carte circulaire (Plotly Sunburst) représente les liens réellement enregistrés : cours → chapitres → notions. Les notions sans chapitre associé restent dans une catégorie distincte. Chaque secteur extérieur a la même valeur ; la taille d'un chapitre représente son nombre de notions, pas un score. Les couleurs réutilisent les statuts calculés par AnalyticsService à partir des réponses aux quiz. Le nombre de réponses et la confiance indicative sont affichés dans le détail. Le filtre reconstruit la carte sans modifier les données. Une action ouvre un quiz ciblé. Aucun lien de causalité ni prérequis n'est inféré.

Le code se trouve dans `src/services/knowledge_map.py` (construction des données) et `app/views/knowledge_map.py` (affichage). Aucun nouveau package n'est requis.

## Recherche RAG et qualité des quiz

La recherche découpe les sections en fenêtres d'environ 1000 caractères avec un chevauchement de 120 caractères maximum (pour les mots de longueur ordinaire). TF-IDF est calculé sur ces fenêtres après normalisation des accents et retrait de mots courants. La similarité cosinus classe les passages, et les doublons textuels sont écartés. Les pages affichées sont celles de la section parente. Une recherche lexicale ne reconnaît pas forcément les synonymes et ne prouve pas la pertinence sémantique.

Le contexte des quiz généraux est réparti entre les chapitres sous un budget de caractères, tandis qu'un quiz ciblé sélectionne les passages pertinents. Un cours très long reste nécessairement échantillonné. Les QCM doivent avoir quatre choix distincts, les vrai/faux deux choix attendus ; les notions hors liste sont rejetées plutôt que réattribuées arbitrairement. Un quiz peut contenir moins de questions que demandé si certaines sont rejetées. Les extraits non vérifiables sont retirés, sans prétendre certifier la bonne réponse.

### Évaluation locale de la recherche

```powershell
python -m scripts.evaluate_retrieval
````

Le banc d'essai utilise neuf questions prédéfinies sur un petit corpus fictif de Machine Learning, dont deux hors sujet. Hit@3 mesure la présence d'au moins une section pertinente, Recall@3 la fraction des sections attendues retrouvées, MRR@3 le rang du premier résultat pertinent, et le rejet hors sujet la fraction des questions sans réponse pour lesquelles aucun passage n'est renvoyé. Ces métriques sont calculées sans LLM ; elles ne mesurent ni la qualité des réponses générées, ni une performance généralisable à tous les cours. Une validation humaine sur de vrais documents reste nécessaire.

## Le laboratoire du carnet — protocole Machine Learning

La cible est la réussite de la prochaine réponse (0 ou 1), et non une mesure directe de la maîtrise. Les quatre variables sont calculées avant cette réponse : nombre de réponses passées, taux de réussite précédent, jours depuis la dernière révision, difficulté. Le simulateur conserve une graine déterministe. Sur 40 profils et 20 sessions, il produit 800 observations. GroupShuffleSplit réserve 25 % des étudiants au test ; StratifiedGroupKFold réalise trois plis uniquement sur les autres étudiants. La standardisation de la régression logistique est ajustée dans chaque pli d'entraînement via Pipeline. La régression logistique est retenue a priori ; Random Forest et la règle du taux précédent sont comparées sur les mêmes observations de test.

Le laboratoire affiche Accuracy, F1, ROC-AUC, score de Brier, matrices de confusion, moyenne et écart-type de ROC-AUC en validation croisée, coefficients standardisés de la régression logistique et importance par impureté de Random Forest. La baseline n'est pas entraînée et n'a donc pas de score CV dans cette comparaison. L'écart-type CV n'est pas un intervalle de confiance. Les estimations sur les données réelles sont masquées par défaut et ne déterminent pas le planning. Le modèle n'a pas été calibré ni validé sur des étudiants réels.

La comparaison linéaire/adaptative utilise les mêmes graines et le même budget de sessions dans le simulateur ; les différences dépendent de la règle de progression et d'oubli choisie. Elle n'est pas une expérience clinique ou pédagogique réelle. Les recommandations opérationnelles restent des règles explicables et SM-2.

```powershell
python -m scripts.evaluate_ml
````
