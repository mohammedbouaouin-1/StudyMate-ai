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

- Interface bleue et claire, CSS indépendant dans `app/assets/studymate.css`.
- Tableau de bord avec accès rapides et révisions ciblées.
- Tuteur conversationnel : recherche lexicale TF-IDF, extraits consultables et refus si aucun passage ne correspond.
- Recherche dans la bibliothèque et confirmation avant suppression.
- Quiz ciblés, contrôle du contexte et prévention des soumissions répétées.
- Index SQLite pour les jointures.
- Comparaison ML sur données synthétiques, séparation par étudiant lorsque possible et régression logistique choisie à l'avance.

### Limites

Le mode mock sert à démontrer l'interface et ne fournit pas de véritables réponses IA. Les probabilités ML sont expérimentales et ne constituent pas une validation sur des étudiants réels. Le score TF-IDF mesure la similarité lexicale, pas la véracité d'une réponse. Les tests et le rendu en navigateur doivent être vérifiés avant fusion.
