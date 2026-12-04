# Préparer la soutenance de StudyMate

Ce guide est une trame de travail à adapter aux consignes du professeur. Il distingue ce que le projet réalise réellement de ce qui reste expérimental. Les durées proposées sont indicatives.

## 1. Présenter le projet en dix minutes

| Temps | Sujet | À montrer |
|---|---|---|
| 1 min | Problématique | Un cours n'indique pas à l'étudiant ce qu'il a oublié. |
| 1 min | Solution | Accueil Carnet solaire et parcours de révision. |
| 2 min | Démonstration | Import, notion, quiz et correction. |
| 1 min | Révision | Ratures, fiches, planning et rendez-vous. |
| 1 min | Conception | Architecture et base de données. |
| 2 min | Algorithmes | RAG, recommandation, SM-2 et protocole ML. |
| 1 min | Évaluation | Tests, résultats RAG et ML, contrôle navigateur. |
| 1 min | Limites et perspectives | OCR, évaluation humaine, isolation des utilisateurs. |

### Introduction possible, à reformuler avec vos mots

StudyMate part d'un problème simple : posséder des supports de cours ne signifie pas savoir quelles notions on maîtrise. Le projet propose un carnet numérique qui permet de travailler directement à partir de ses cours, de conserver ses erreurs et d'organiser les prochaines révisions. Nous avons séparé l'intelligence artificielle générative, les règles pédagogiques et les expériences de machine learning, car ces trois éléments n'ont pas le même rôle.

### Démonstration sans dépendre d'Internet

1. Dans une copie locale du projet, activer l'environnement virtuel et configurer LLM_PROVIDER=mock.
2. Lancer python -m streamlit run app/main.py.
3. Importer le cours d'exemple depuis Mes cours et ouvrir un chapitre.
4. Enregistrer une remarque personnelle dans Dans les marges.
5. Générer un quiz, répondre volontairement à une question de manière incorrecte, puis terminer.
6. Montrer la correction et le carnet d'erreurs. Retenter le quiz et répondre correctement pour observer la transition.
7. Révéler une fiche puis enregistrer une auto-évaluation. Montrer l'échéance dans Planning.
8. Ouvrir Rendez-vous et expliquer la sélection des fiches ; ouvrir le Fil des connaissances.
9. Ouvrir Suivi & ML et lancer l'expérience avec 40 profils et la graine 42.

**Important :** les réponses et questions du mode mock sont des exemples fictifs. Dire clairement que cette démonstration valide le parcours et non la qualité du LLM. Pour une démonstration de génération réelle, préparer séparément une clé Gemini valide ou un serveur Ollama disponible et tester le cours choisi avant la présentation. Ne pas afficher la clé.

## 2. Lire le code dans le bon ordre

Ne pas commencer par lire tous les fichiers ligne par ligne. Suivre d'abord un parcours utilisateur, puis revenir aux algorithmes.

| Fichier ou dossier | Ce qu'il faut savoir expliquer |
|---|---|
| app/main.py | Création des services, configuration, appel de la page active. |
| app/navigation.py | Titres, menu et changements de page. |
| app/styles.py | Composants visuels et chargement du CSS. |
| app/assets/studymate.css | Palette crème et jaune doux, papier, lisibilité et responsive. |
| app/course_labels.py | Libellés uniques pour les cours ayant le même nom. |
| app/views/dashboard.py | Progression et accès rapides. |
| app/views/courses.py | Import, bibliothèque, chapitres et annotations. |
| app/views/course_summary.py | Génération et export de synthèse. |
| app/views/tutor.py | Recherche, réponse IA et affichage des sources. |
| app/views/quiz.py | Choix du cours et paramètres de génération. |
| app/views/quiz_runner.py | État temporaire, réponses et correction. |
| app/views/flashcards.py | Recto-verso, notation du souvenir et échéances. |
| app/views/mistakes.py | Questions ratées et retour au quiz original. |
| app/views/revision_session.py | Séance courte et bilan d'auto-évaluation. |
| app/views/planning.py | Dates et révisions à venir. |
| app/views/knowledge_map.py | Carte cours-chapitres-notions. |
| app/views/analytics.py | Résultats personnels et recommandations. |
| app/views/ml_lab.py | Paramètres et résultats de l'expérience simulée. |
| app/views/settings.py | Fournisseur actif et confidentialité. |
| src/config.py | Variables d'environnement et chemins de stockage. |
| src/models/schemas.py | Types et validation Pydantic. |
| src/repository/database.py | Connexion, tables, clés étrangères et vue SQL. |
| src/repository/document_repository.py | Lecture et écriture des cours. |
| src/repository/quiz_repository.py | Quiz, questions et fiches. |
| src/repository/attempt_repository.py | Tentatives, réponses, historique. |
| src/repository/notebook_repository.py | Annotations et ratures. |
| src/repository/flashcard_repository.py | État de répétition espacée. |
| src/services/document_service.py | Validation, SHA-256 et extraction de texte. |
| src/services/content_service.py | Découpage et notions. |
| src/services/retrieval_service.py | TF-IDF et classement des passages. |
| src/services/context_selection.py | Budget du contexte et sélection des chapitres. |
| src/services/source_validation.py | Contrôle des citations et extraits. |
| src/services/llm_prompts.py | Consignes structurées de génération. |
| src/services/llm_service.py | Fournisseurs Gemini, Ollama et Mock. |
| src/services/quiz_service.py | Validation et correction déterministe. |
| src/services/analytics_service.py | Taux, statuts et difficulté. |
| src/services/recommendation_service.py | Priorités calculées par règles. |
| src/services/flashcard_review.py | Calcul SM-2 par fiche. |
| src/services/spaced_repetition.py | Planning heuristique par notion. |
| src/services/revision_session.py | Tri des fiches pour une séance courte. |
| src/services/knowledge_map.py | Hiérarchie réelle du cours. |
| src/ml/simulator.py | Génération des observations synthétiques. |
| src/ml/model.py | Baseline, régression logistique, forêt, métriques. |
| scripts/ | Bancs d'évaluation et contrôle navigateur. |
| tests/ | Vérifications unitaires et parcours Streamlit. |

## 3. Questions possibles du professeur

**Pourquoi Streamlit plutôt que React ?**  
Le projet est principalement Python et doit rester facile à maintenir. Streamlit permet d'afficher les résultats et de réaliser une interface interactive sans créer un serveur d'API et un frontend distincts. En échange, les possibilités de personnalisation et la gestion d'état sont plus contraintes.

**Pourquoi SQLite ?**  
Le périmètre est mono-utilisateur et local. SQLite offre des transactions, des clés étrangères et des requêtes SQL sans serveur séparé. Une application multi-utilisateur nécessiterait notamment une isolation des comptes et une stratégie de stockage différente.

**Quelle différence entre LLM, RAG et ML ?**  
Le LLM génère du texte et des questions. Le RAG retrouve des passages à fournir au LLM. Le ML supervisé du laboratoire apprend à prédire une réponse binaire sur des exemples simulés. Les recommandations opérationnelles ne dépendent pas de ces probabilités.

**Avez-vous entraîné Gemini ?**  
Non. Le fournisseur est appelé via son API avec un prompt et un contexte. Le seul entraînement réalisé dans le projet concerne les modèles scikit-learn du laboratoire.

**Pourquoi TF-IDF plutôt que des embeddings ?**  
TF-IDF est local, léger, interprétable et ne nécessite pas de modèle de représentation supplémentaire. Son défaut est une recherche principalement lexicale, moins robuste aux synonymes et aux formulations éloignées.

**Pourquoi ajuster TF-IDF uniquement sur les passages ?**  
Pour conserver un vocabulaire et des poids fondés sur le corpus, puis représenter la question dans cet espace. Ajouter la question au corpus modifierait les fréquences documentaires à chaque requête.

**Le RAG supprime-t-il les hallucinations ?**  
Non. Le contexte et le contrôle des références limitent certains risques, mais une citation existante n'établit pas la validité de l'explication.

**Pourquoi une correction sans appel IA ?**  
Les réponses attendues sont stockées dans le quiz. Une comparaison locale des choix donne une correction reproductible, rapide et sans coût d'API. La qualité de la réponse attendue dépend néanmoins de la génération initiale.

**Comment prévenir les doublons ?**  
Les fichiers sont comparés par empreinte SHA-256 de leurs octets. Les questions d'un quiz sont dédupliquées après normalisation de leur texte. Il ne s'agit pas d'une détection sémantique exhaustive.

**Comment justifier les seuils de maîtrise ?**  
Ce sont des repères de conception : 60 % et 85 % à partir de trois observations. Ils ne sont pas des normes pédagogiques validées ; une faible quantité de réponses limite l'interprétation.

**Pourquoi SM-2 ?**  
La répétition espacée fournit une règle explicite d'évolution des intervalles selon l'auto-évaluation. Les fiches ont un état individuel sauvegardé. Le planning par notion utilise une heuristique distincte.

**D'où viennent les données ML ?**  
Du simulateur Python, pas de dossiers d'étudiants. Les hypothèses d'oubli et de progression sont programmées. Une expérience réelle serait nécessaire avant d'attribuer une valeur prédictive aux probabilités sur des étudiants.

**Comment évitez-vous la fuite de données ?**  
Les variables sont enregistrées avant la réponse cible. Les étudiants de test sont séparés de ceux d'entraînement. La validation croisée utilise uniquement l'entraînement et le scaler est ajusté dans le pipeline de chaque pli.

**Pourquoi comparer à une baseline ?**  
Un modèle n'est utile que s'il apporte quelque chose par rapport à une règle simple. La baseline réutilise le taux précédent avec un seuil de 50 %.

**Pourquoi ne pas sélectionner Random Forest, dont l'accuracy est supérieure ?**  
La régression logistique a été choisie avant le test, notamment pour son interprétabilité. Dans l'expérience de référence, Random Forest atteint 67 % d'accuracy contre 65 %, mais la régression logistique obtient un F1, une ROC-AUC et un Brier meilleurs. Il ne faut pas changer de modèle sur le seul test final.

**Que signifie une ROC-AUC de 0,7294 ?**  
Une capacité de discrimination modérée sur les observations simulées ; ce n'est ni une accuracy de 72,94 %, ni une probabilité de réussite d'un étudiant.

**Quelles preuves avez-vous du fonctionnement ?**  
Sur le commit b017925, 83 tests passent, le contrôle Ruff sélectionné passe, et les 12 pages sont parcourues dans Chromium. Le petit banc RAG et le laboratoire ML sont reproductibles. Cela ne certifie ni l'efficacité pédagogique réelle, ni l'absence de défaut visuel.

**Quelles sont les limites principales ?**  
Pas d'OCR, recherche lexicale, qualité des réponses générées non certifiée, expérimentation ML simulée, stockage mono-utilisateur, et état de certaines séances conservé en mémoire. Les appels externes nécessitent une configuration valide.

**Comment améliorer le projet dans un travail futur ?**  
Construire un corpus annoté de vrais cours et évaluer les réponses à l'aide de critères humains ; mesurer le rappel différé auprès de participants volontaires ; ajouter OCR si nécessaire et isoler les comptes pour un déploiement collectif.

## 4. Références internes

- [Conception et diagrammes](conception.md)
- [Algorithmes et résultats](algorithmes.md)
- [Architecture et parcours des données](architecture.md)
- [Tests GitHub Actions](https://github.com/mohammedbouaouin-1/StudyMate-ai/actions/runs/47318592542)
- [Contrôle navigateur et artefacts](https://github.com/mohammedbouaouin-1/StudyMate-ai/actions/runs/47318592367)

## 5. Avant la présentation

- [ ] Récupérer la branche de refonte et vérifier l'environnement Python.
- [ ] Réaliser une démonstration locale de bout en bout.
- [ ] Examiner les captures ordinateur et mobile, ou ouvrir le site sur ces écrans.
- [ ] Tester une génération réelle si elle fait partie de la démonstration.
- [ ] Relire les résultats et expliquer clairement les limites.
- [ ] Savoir retrouver les fichiers qui portent chaque calcul.
- [ ] Adapter la durée et les diagrammes aux consignes du professeur.
- [ ] Ne pas fusionner la branche tant que la version finale n'a pas été acceptée.
