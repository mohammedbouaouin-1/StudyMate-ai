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

L’interface utilise exclusivement les widgets natifs de Streamlit. Les couleurs crème, jaune miel et encre sont définies dans `.streamlit/config.toml`. Aucun CSS personnalisé, HTML injecté ou chargement de police externe.

Le menu comporte six espaces principaux et un accès aux paramètres. Les sous-pages ne sont affichées que dans leur espace. L’accueil présente trois indicateurs et au maximum trois activités prioritaires. Les objectifs d’examen (date et minutes par cours) sont conservés dans SQLite. L'adaptation de la mise en page est gérée par Streamlit.

## Un tour du carnet

- **Accueil** : objectifs d'examen et programme quotidien indicatif.
- **Mes cours** : import PDF texte, TXT et Markdown, recherche, annotations et synthèses.
- **Tuteur IA** : recherche TF-IDF dans le cours et réponse à partir des passages retrouvés.
- **S’entraîner** : quiz, examen blanc chronométré sur les questions disponibles, réponse libre et retour IA facultatif. Les examens blancs sont temporaires et ne modifient pas les statistiques.
- **Fiches et carnet d'erreurs** : rappel actif, historique des erreurs, échéances SM-2.
- **Rendez-vous et planning** : séances indicatives de 5, 10 ou 20 minutes et vue hebdomadaire.
- **Fil des connaissances** : exploration des chapitres et notions avec sections dépliables.
- **Ma progression** : résultats, bilan des sept derniers jours et laboratoire sur profils simulés, accessibles séparément.

## Organisation

```text
StudyMate-ai/
├── app/
│   ├── main.py                  # Démarrage et page active
│   ├── navigation.py            # Menu et titres
│   ├── course_labels.py         # Noms de cours affichés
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
├── .streamlit/config.toml      # Thème natif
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

Validation de référence avant la simplification graphique (commit be8625f) : [84 tests réussis](https://github.com/mohammedbouaouin-1/StudyMate-ai/actions/runs/47341817768) et [12 pages contrôlées](https://github.com/mohammedbouaouin-1/StudyMate-ai/actions/runs/47341817759). Les appels IA réels restent à vérifier.

## Vérifier le projet

```powershell
python -m pytest -q
python -m scripts.evaluate_retrieval
python -m scripts.evaluate_ml
```

GitHub Actions exécute les tests et les bancs d'essai. Les tests automatisés de Streamlit ne remplacent pas la vérification visuelle dans un navigateur.

## Limites à connaître

La recherche TF-IDF est lexicale ; un extrait retrouvé ne garantit pas l'exactitude d'une réponse générée. Le mode mock est fictif. Les expériences ML utilisent des étudiants simulés et ne prouvent pas l'efficacité pédagogique sur de vrais étudiants. Le projet stocke les données localement et reste conçu pour un seul utilisateur.
