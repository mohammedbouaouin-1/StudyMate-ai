# Comprendre StudyMate

## Le chemin d'une donnée

1. L'étudiant importe un cours dans `app/views/courses.py`.
2. `DocumentService` extrait le texte ; `ContentService` le découpe en sections et repère les notions.
3. `DocumentRepository` enregistre ces informations dans SQLite.
4. Pour créer un quiz, `QuizService` prépare le contexte et appelle le fournisseur IA. Les questions sont contrôlées avant leur sauvegarde par `QuizRepository`.
5. `quiz_runner.py` recueille les réponses ; `QuizService.submit_attempt` calcule le score localement et `AttemptRepository` le conserve.
6. Les statistiques, le carnet d'erreurs et les recommandations utilisent ces réponses. Les fiches ont leur propre historique SM-2.

## Où modifier le code ?

| Je veux modifier… | Je commence par… |
|---|---|
| Les couleurs | `.streamlit/config.toml` |
| Les titres et le menu | `app/navigation.py` |
| La génération des quiz | `src/services/quiz_service.py` |
| Les consignes envoyées à l'IA | `src/services/llm_prompts.py` |
| La recherche dans les cours | `src/services/retrieval_service.py` |
| Les échéances des fiches | `src/services/flashcard_review.py` |
| Les annotations et erreurs | `src/repository/notebook_repository.py` |
| Les expériences ML | `src/ml/model.py` et `simulator.py` |
| Les tables SQLite | `src/repository/database.py` |

Les vues affichent les données et gèrent les interactions avec les widgets natifs de Streamlit, sans HTML ni CSS personnalisé. Les services portent les calculs et les règles métier. Les repositories contiennent les requêtes SQL. `main.py` crée les objets nécessaires et appelle la vue active. Il n'y a pas de conteneur d'injection, de routeur complexe ni de couche réseau interne.

## Les outils et leurs limites

- Le mode mock est une démonstration, pas une génération IA réelle.
- Les erreurs sont dites retrouvées après une bonne réponse au même quiz ; cela ne prouve pas une maîtrise durable.
- Les notes personnelles sont locales. Une note vide efface l'annotation du chapitre. La suppression du cours efface ses données associées.
- Les séances courtes proposent environ une fiche par minute : durée indicative, sans chronomètre imposé. Les auto-évaluations ne sont pas des notes de quiz.
- Les échéances des fiches utilisent SM-2 ; le planning des notions est une heuristique distincte.
- La carte des connaissances représente les liens cours–chapitre–notion enregistrés, et non des prérequis inférés. Les chapitres sont dépliables ; les statuts textuels indiquent les résultats de quiz, pas une certitude sur la maîtrise.
- Le projet est mono-utilisateur. Ne pas héberger publiquement sans isolation des données et authentification. Gemini reçoit les extraits nécessaires ; les notes privées ne lui sont pas envoyées automatiquement.

## Recherche RAG et qualité des quiz

La recherche découpe les sections en fenêtres d'environ 1000 caractères avec un chevauchement de 120 caractères maximum (pour les mots de longueur ordinaire). TF-IDF est calculé sur ces fenêtres après normalisation des accents et retrait de mots courants. La similarité cosinus classe les passages, et les doublons textuels sont écartés. Les pages affichées sont celles de la section parente. Une recherche lexicale ne reconnaît pas forcément les synonymes et ne prouve pas la pertinence sémantique.

Le contexte des quiz généraux est réparti entre les chapitres sous un budget de caractères, tandis qu'un quiz ciblé sélectionne les passages pertinents. Un cours très long reste nécessairement échantillonné. Les QCM doivent avoir quatre choix distincts, les vrai/faux deux choix attendus ; les notions hors liste sont rejetées plutôt que réattribuées arbitrairement. Un quiz peut contenir moins de questions que demandé si certaines sont rejetées. Les extraits non vérifiables sont retirés, sans prétendre certifier la bonne réponse.

### Évaluation locale de la recherche

```powershell
python -m scripts.evaluate_retrieval
```

Le banc d'essai utilise neuf questions prédéfinies sur un petit corpus fictif de Machine Learning, dont deux hors sujet. Hit@3 mesure la présence d'au moins une section pertinente, Recall@3 la fraction des sections attendues retrouvées, MRR@3 le rang du premier résultat pertinent, et le rejet hors sujet la fraction des questions sans réponse pour lesquelles aucun passage n'est renvoyé. Ces métriques sont calculées sans LLM ; elles ne mesurent ni la qualité des réponses générées, ni une performance généralisable à tous les cours. Une validation humaine sur de vrais documents reste nécessaire.

## Le laboratoire du carnet — protocole Machine Learning

La cible est la réussite de la prochaine réponse (0 ou 1), et non une mesure directe de la maîtrise. Les quatre variables sont calculées avant cette réponse : nombre de réponses passées, taux de réussite précédent, jours depuis la dernière révision, difficulté. Le simulateur conserve une graine déterministe. Sur 40 profils et 20 sessions, il produit 800 observations. GroupShuffleSplit réserve 25 % des étudiants au test ; StratifiedGroupKFold réalise trois plis uniquement sur les autres étudiants. La standardisation de la régression logistique est ajustée dans chaque pli d'entraînement via Pipeline. La régression logistique est retenue a priori ; Random Forest et la règle du taux précédent sont comparées sur les mêmes observations de test.

Le laboratoire affiche Accuracy, F1, ROC-AUC, score de Brier, matrices de confusion, moyenne et écart-type de ROC-AUC en validation croisée, coefficients standardisés de la régression logistique et importance par impureté de Random Forest. La baseline n'est pas entraînée et n'a donc pas de score CV dans cette comparaison. L'écart-type CV n'est pas un intervalle de confiance. Les estimations sur les données réelles sont masquées par défaut et ne déterminent pas le planning. Le modèle n'a pas été calibré ni validé sur des étudiants réels.

La comparaison linéaire/adaptative utilise les mêmes graines et le même budget de sessions dans le simulateur ; les différences dépendent de la règle de progression et d'oubli choisie. Elle n'est pas une expérience clinique ou pédagogique réelle. Les recommandations opérationnelles restent des règles explicables et SM-2.

```powershell
python -m scripts.evaluate_ml
```


## Objectifs et parcours guidé

La table `study_goals` conserve une date d’examen et un budget quotidien par cours. `GoalRepository` assure la lecture et la mise à jour. `daily_plan.py` répartit le temps entre trois notions au maximum, classées par le score de priorité existant. Il s’agit d’une proposition indicative pour un cours choisi, pas d’une optimisation globale des examens. L’examen blanc utilise les questions déjà disponibles et conserve temporairement ses réponses dans la session Streamlit. Le retour IA sur une réponse libre est facultatif, sans notation automatique. Le bilan hebdomadaire utilise les tentatives de quiz enregistrées pendant les sept derniers jours. Les profils simulés restent distincts d’une étude réelle avec consentement et données annotées.
