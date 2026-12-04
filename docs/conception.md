# Conception de StudyMate AI

Ce document décrit le logiciel tel qu'il existe sur la branche de refonte. Les diagrammes Mermaid sont lisibles directement sur GitHub. Ils se concentrent sur les éléments utiles à expliquer, sans représenter chaque fonction d'affichage.

## 1. Problématique

Un étudiant dispose souvent de nombreux cours PDF, mais ne sait pas toujours quelles notions retravailler. Relire un document ne suffit pas à vérifier que l'on est capable d'en restituer le contenu. Les outils de quiz génériques ne conservent pas nécessairement les difficultés par chapitre ni les échéances de révision.

**Question du projet :** comment transformer des supports de cours en un carnet personnel de révision, capable de proposer des exercices ciblés et de conserver des repères de progression ?

La solution combine extraction de texte, recherche lexicale, génération de questions, correction déterministe et recommandations par règles. Un laboratoire ML distinct explore la prédiction d'une réponse correcte sur des profils simulés.

## 2. Cas d'utilisation

Diagramme de cas d'utilisation simplifié (notation graphique Mermaid). L'acteur principal est un étudiant ; Gemini/Ollama est un système externe facultatif. Il n'existe ni authentification, ni rôle professeur, ni gestion multi-utilisateur dans cette version.

```mermaid
flowchart LR
    E["Étudiant"]
    M["Gemini / Ollama"]
    subgraph SM["StudyMate"]
        I(["Importer et consulter un cours"])
        N(["Annoter un chapitre"])
        T(["Interroger le cours"])
        G(["Générer un quiz ou une synthèse"])
        Q(["Passer un quiz et consulter sa correction"])
        F(["Réviser les fiches et les erreurs"])
        P(["Consulter le planning et la carte"])
        S(["Consulter les résultats"])
        L(["Lancer une expérience ML"])
    end
    E --- I
    E --- N
    E --- T
    E --- G
    E --- Q
    E --- F
    E --- P
    E --- S
    E --- L
    T --- M
    G --- M
```

## 3. Architecture logicielle

```mermaid
flowchart TD
    U["Étudiant"] --> A["app : Streamlit, pages et navigation"]
    A --> S["src/services : règles métier"]
    A --> R["src/repository : accès SQLite"]
    S --> R
    R --> DB[("SQLite")]
    S --> L["Gemini / Ollama / Mock"]
    S --> K["TF-IDF et cosinus"]
    A --> ML["src/ml : laboratoire expérimental"]
    S --> D["Fichiers locaux de cours"]
```

Streamlit exécute de nouveau le script lors des interactions. L'état temporaire (position du quiz, historique du tuteur, synthèse) est conservé dans session_state. Les données durables sont écrites en SQLite et les fichiers importés sont stockés localement. Les vues peuvent appeler directement les repositories pour les opérations simples. Il ne s'agit pas d'une architecture web distribuée.

## 4. Diagramme de classes simplifié

```mermaid
classDiagram
    class Database {
        +connect()
        +initialize()
    }
    class DocumentRepository {
        +list_documents()
        +get_sections(document_id)
        +get_topics(document_id)
        +save_processed_document()
    }
    class QuizRepository {
        +save_quiz()
        +get_quiz_questions(quiz_id)
    }
    class AttemptRepository {
        +save_attempt()
        +list_attempts()
    }
    class NotebookRepository {
        +list_mistakes()
        +get_note(section_id)
        +save_note(section_id, content)
    }
    class QuizService {
        +generate_and_save_quiz()
        +submit_attempt()
    }
    class RetrievalService {
        +search(query, sections, top_k)
    }
    class BaseLLMProvider {
        <<abstract>>
        +generate_quiz()
        +answer_question()
        +generate_summary()
    }
    class StructuredLLMProvider {
        <<abstract>>
    }
    class GeminiLLMProvider
    class OllamaLLMProvider
    class MockLLMProvider
    class AnalyticsService {
        +get_topic_stats()
        +get_overview()
    }
    class RecommendationService {
        +compute_priority()
        +recommend_next_revisions()
    }
    class FlashcardRepository {
        +get_reviews()
        +save_rating()
    }
    DocumentRepository --> Database
    QuizRepository --> Database
    AttemptRepository --> Database
    NotebookRepository --> Database
    FlashcardRepository --> Database
    AnalyticsService --> Database
    QuizService --> DocumentRepository
    QuizService --> QuizRepository
    QuizService --> AttemptRepository
    QuizService --> RetrievalService
    QuizService --> BaseLLMProvider
    BaseLLMProvider <|-- StructuredLLMProvider
    StructuredLLMProvider <|-- GeminiLLMProvider
    StructuredLLMProvider <|-- OllamaLLMProvider
    BaseLLMProvider <|-- MockLLMProvider
    RecommendationService --> AnalyticsService
```

Les classes affichées sont des classes Python réelles. Les méthodes sont abrégées pour la lisibilité. Le diagramme n'est pas une représentation exhaustive des schémas Pydantic et dataclasses.

## 5. Séquence : importer un cours

```mermaid
sequenceDiagram
    actor E as Étudiant
    participant V as courses.py
    participant D as DocumentService
    participant C as ContentService
    participant R as DocumentRepository
    participant B as SQLite
    E->>V: Choisir un fichier et importer
    V->>D: find_duplicate
    alt Fichier déjà présent
        D-->>V: Identifiant existant
        V-->>E: Document déjà importé
    else Nouveau fichier
        V->>D: save_uploaded_bytes puis extract_document
        D-->>V: Texte extrait
        V->>C: build_sections et extract_initial_topics
        C-->>V: Sections et notions
        V->>R: save_processed_document
        R->>B: INSERT document, sections, notions
        B-->>R: Identifiant
        R-->>V: Identifiant
        V-->>E: Confirmation
    end
```

## 6. Séquence : générer puis corriger un quiz

```mermaid
sequenceDiagram
    actor E as Étudiant
    participant V as Vue quiz
    participant S as QuizService
    participant R as Repositories
    participant L as Fournisseur IA
    E->>V: Choisir cours, difficulté, type
    V->>S: generate_and_save_quiz
    S->>R: Lire sections et notions
    R-->>S: Contenu
    S->>S: Sélectionner et limiter le contexte
    S->>L: generate_quiz
    L-->>S: Questions structurées
    S->>S: Valider choix, type, notion, extrait
    S->>R: save_quiz
    R-->>V: Quiz enregistré (via le service)
    E->>V: Répondre à toutes les questions
    V->>S: submit_attempt
    S->>R: Lire les questions
    S->>S: Comparer les réponses et calculer le score
    S->>R: save_attempt
    S-->>V: Résultat et explications
    V-->>E: Correction
```

La correction n'appelle pas le LLM. Les explications sont celles enregistrées lors de la génération.

## 7. Séquence : tuteur RAG

```mermaid
sequenceDiagram
    actor E as Étudiant
    participant V as tutor.py
    participant R as DocumentRepository
    participant T as RetrievalService
    participant L as Fournisseur IA
    E->>V: Question sur un cours
    V->>R: get_sections
    R-->>V: Sections
    V->>T: search(question, sections)
    T-->>V: Passages classés
    alt Aucun passage
        V-->>E: Question non retrouvée
    else Passages disponibles
        V->>V: Limiter le contexte
        V->>L: answer_question
        L-->>V: Réponse et citations
        V->>V: validate_citations
        V-->>E: Réponse et extraits
    end
```

## 8. Modèle relationnel SQLite

```mermaid
erDiagram
    DOCUMENTS ||--o{ SECTIONS : contient
    DOCUMENTS ||--o{ TOPICS : contient
    DOCUMENTS ||--o{ QUIZZES : possede
    SECTIONS o|--o{ TOPICS : associe
    SECTIONS o|--o{ QUIZZES : cible
    SECTIONS o|--o{ QUESTIONS : source
    SECTIONS ||--o| SECTION_NOTES : annotation
    QUIZZES ||--o{ QUESTIONS : contient
    QUIZZES ||--o{ ATTEMPTS : tentatives
    TOPICS o|--o{ QUESTIONS : evalue
    ATTEMPTS ||--o{ ANSWERS : contient
    QUESTIONS ||--o{ ANSWERS : recoit
    QUESTIONS ||--o| FLASHCARD_REVIEWS : planifie
```

| Table | Clé primaire | Clés étrangères |
|---|---|---|
| documents | id | — |
| sections | id | document_id |
| topics | id | document_id, section_id (facultatif) |
| quizzes | id | document_id, section_id (facultatif) |
| questions | id | quiz_id, topic_id et section_id (facultatifs) |
| attempts | id | quiz_id |
| answers | id | attempt_id, question_id |
| flashcard_reviews | question_id | question_id |
| section_notes | section_id | section_id |

La vue SQL topic_stats agrège les réponses par notion. Elle n'est pas une table physique. Les suppressions en cascade effacent les données dépendantes du cours ; les références facultatives à une notion ou section supprimée deviennent NULL lorsque la clé étrangère utilise SET NULL. Le nom d'une notion est unique par document. Le schéma exact se trouve dans src/repository/database.py.

## 9. Contraintes et périmètre

- Import PDF contenant du texte, TXT et Markdown ; pas d'OCR intégré.
- Un seul utilisateur, stockage local, aucune isolation de comptes.
- La recherche TF-IDF ne comprend pas tous les synonymes.
- La vérification des citations n'est pas une vérification de vérité scientifique.
- L'expérience ML est simulée ; les recommandations en production sont fondées sur des règles explicables.
