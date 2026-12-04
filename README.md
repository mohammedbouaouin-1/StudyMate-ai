# StudyMate AI — Carnet solaire

Un carnet d'apprentissage numérique qui transforme les cours en questions, conserve les erreurs et aide à organiser les prochaines révisions. Projet étudiant en Python, Streamlit et SQLite.

## Démarrer sur Windows

Python 3.12 est la version utilisée par les tests automatiques.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m streamlit run app/main.py
```

Le mode `mock` fonctionne sans clé API pour essayer l'interface. Pour utiliser Gemini, renseignez `LLM_PROVIDER=gemini`, `GEMINI_API_KEY` et un modèle disponible dans `.env`. Ollama est également pris en charge. Ne publiez jamais vos clés API ni vos cours privés.

## Identité visuelle : Carnet solaire

Une palette crème (`#FFF9EF`), papier clair (`#FFFDF8`), miel doux (`#F2D58C`) et encre chaude (`#352D22`). Les titres principaux utilisent DM Serif Display et le texte Manrope, chargés via Google Fonts ; en cas d'indisponibilité, les polices locales Palatino/Georgia et Trebuchet/Segoe UI prennent le relais. Le chargement des polices peut contacter Google, indépendamment du fournisseur IA. Aucun nouveau paquet Python.

Le menu est regroupé en quatre rubriques. L'accueil utilise des raccourcis en grille de deux colonnes, des indicateurs réguliers et un carnet de travail. Sur mobile, la grille d'indicateurs passe en deux colonnes et les formulaires s'empilent.

## Un tour du carnet

- **À mon bureau** : cours, progression et priorités.
- **Mes cours** : import PDF texte, TXT et Markdown, recherche, annotations et synthèses.
- **Tuteur IA** : recherche TF-IDF dans le cours et réponse à partir des passages retrouvés.
- **Quiz** : génération ciblée, passage question par question et correction locale.
- **Fiches et carnet d'erreurs** : rappel actif, historique des erreurs, échéances SM-2.
- **Rendez-vous et planning** : séances indicatives de 5, 10 ou 20 minutes et vue hebdomadaire.
- **Fil des connaissances** : carte interactive des chapitres et notions.
- **Suivi & ML** : résultats réels et laboratoire expérimental sur profils simulés.

## Organisation

```text
StudyMate-ai/
├── app/
│   ├── main.py                  # Démarrage et page active
│   ├── navigation.py            # Menu et titres
│   ├── course_labels.py         # Noms de cours affichés
│   ├── styles.py                # Composants visuels
│   ├── assets/studymate.css     # Thème crème et jaune doux
│   └── views/                   # Interfaces des fonctionnalités
│       ├── dashboard.py
│       ├── courses.py
│       ├── course_summary.py
│       ├── tutor.py
│       ├── quiz.py
│       ├── quiz_runner.py
│       ├── flashcards.py
│       ├── mistakes.py
│       ├── revision_session.py
│       ├── planning.py
│       ├── knowledge_map.py
│       ├── analytics.py
│       ├── ml_lab.py
│       └── settings.py
├── src/
│   ├── config.py
│   ├── models/                 # Schémas de données
│   ├── repository/             # Requêtes SQLite
│   ├── services/               # Logique métier et IA
│   └── ml/                     # Simulation et modèles
├── scripts/                    # Évaluations reproductibles
├── notebooks/                  # Expérimentation
├── tests/
├── data/sample_course.md
├── docs/
│   ├── architecture.md
│   ├── conception.md
│   ├── algorithmes.md
│   └── soutenance.md
├── requirements.txt
└── .env.example
```

## Comprendre et présenter le projet

- [Architecture et parcours des données](docs/architecture.md)
- [Conception : cas d'utilisation, classes, séquences et modèle relationnel](docs/conception.md)
- [Algorithmes, exemples de calcul et résultats](docs/algorithmes.md)
- [Soutenance : démonstration, lecture du code et questions](docs/soutenance.md)

Validation de référence (commit b017925) : [83 tests réussis et contrôle Ruff](https://github.com/mohammedbouaouin-1/StudyMate-ai/actions/runs/47318592542), [12 pages parcourues dans Chromium et captures](https://github.com/mohammedbouaouin-1/StudyMate-ai/actions/runs/47318592367). Les appels IA réels et l'inspection visuelle manuelle restent à vérifier.

## Vérifier le projet

```powershell
python -m pytest -q
python -m scripts.evaluate_retrieval
python -m scripts.evaluate_ml
```

GitHub Actions exécute les tests et les bancs d'essai. Les tests automatisés de Streamlit ne remplacent pas la vérification visuelle dans un navigateur.

## Limites à connaître

La recherche TF-IDF est lexicale ; un extrait retrouvé ne garantit pas l'exactitude d'une réponse générée. Le mode mock est fictif. Les expériences ML utilisent des étudiants simulés et ne prouvent pas l'efficacité pédagogique sur de vrais étudiants. Le projet stocke les données localement et reste conçu pour un seul utilisateur.
