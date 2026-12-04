# Les algorithmes de StudyMate, avec des exemples

Les nombres des exemples pédagogiques ci-dessous sont fictifs, sauf les résultats de tests explicitement référencés.

## 1. De l'import à la question

Le fichier est contrôlé (extension, taille, signature PDF), comparé aux fichiers déjà importés par SHA-256, puis enregistré. PyMuPDF extrait le texte des PDF ; le traitement des sections transforme le texte en blocs et repère les titres et notions. Le fichier original reste sur le disque. SQLite contient le texte exploitable et les relations entre les entités.

SHA-256 sert à repérer un fichier identique même renommé ; ce n'est ni une comparaison du sens des documents ni un antivirus.

## 2. TF-IDF et RAG

Le RAG (Retrieval-Augmented Generation) ajoute des passages du cours à la requête envoyée au modèle de langage. Il comporte deux opérations distinctes : retrouver des extraits puis générer une réponse.

Dans retrieval_service.py :

1. Le texte de chaque section est découpé en fenêtres d'environ 1000 caractères, avec jusqu'à 120 caractères de recouvrement.
2. Les accents et la casse sont normalisés, et des mots courants sont filtrés.
3. TfidfVectorizer apprend le vocabulaire des passages, pas celui de la question. Les titres sont inclus ; unigrammes et bigrammes sont utilisés.
4. La question est transformée avec ce vocabulaire.
5. La similarité cosinus classe les extraits. Les scores nuls et les textes dupliqués sont écartés.
6. Le tuteur limite le contexte et envoie les extraits disponibles au fournisseur IA ; les références retournées sont comparées aux titres réellement transmis.

Avec scikit-learn et la configuration actuelle, le poids TF-IDF avant normalisation est :

- TF = 1 + ln(fréquence du terme), pour un terme présent (sublinear_tf=True).
- IDF = ln((1 + N) / (1 + df)) + 1, où N est le nombre de passages et df le nombre de passages contenant le terme.
- Le poids est TF × IDF, puis chaque vecteur est normalisé en norme L2.

Exemple : avec 3 passages, un terme présent dans un seul passage a un IDF de ln(4/2)+1, soit environ 1,693. Un terme présent dans les trois a un IDF de 1. Le terme rare pèse davantage, toutes choses égales par ailleurs.

Cosinus = produit scalaire des deux vecteurs / produit de leurs normes.

Exemple pédagogique : question (1, 0), passage A (1, 1) et passage B (0, 1). Le cosinus vaut environ 0,707 pour A et 0 pour B. A est classé avant B ; B est écarté.

Le score de similarité n'est pas une probabilité de vérité. Deux textes utilisant les mêmes mots peuvent se contredire. Un synonyme absent du vocabulaire peut ne pas être retrouvé. Un extrait vérifié ne garantit pas la justesse de l'explication générée. Le modèle n'est pas réentraîné avec les cours.

## 3. Génération et correction des quiz

Le quiz peut porter sur tout un cours, un chapitre ou une notion. Le service sélectionne un contexte borné ; un quiz général répartit le budget entre plusieurs chapitres, un quiz ciblé utilise la recherche. Les prompts demandent quatre choix distincts pour un QCM ou Vrai/Faux, une explication et une notion du référentiel. La validation écarte les questions non conformes, les doublons normalisés et les notions hors liste lorsqu'une liste existe. Un extrait absent du contexte est retiré. Il peut rester moins de questions que demandé.

La correction est locale et déterministe :

```python
correct_count = 0
for question in questions:
    student_answer = answers_by_question_id[question.id].strip()
    if student_answer == question.correct_answer.strip():
        correct_count += 1

score = round(correct_count / len(questions) * 100, 2)
```

Ce fragment est une version pédagogique du calcul réel ; le service vérifie aussi que toutes les réponses sont fournies et autorisées, puis conserve la tentative et les détails.

Pour 7 réponses justes sur 10, le score vaut 70 %. Aucune clé API n'est nécessaire pour corriger un quiz déjà enregistré. La réponse de référence provient toutefois de la génération initiale : elle peut contenir une erreur.

## 4. Progression et recommandations

AnalyticsService calcule le taux r = nombre de bonnes réponses / nombre de réponses. Sans observation, la notion est non évaluée. Avec moins de trois réponses, elle est à reprendre si r < 0,5 et en progression sinon. À partir de trois réponses :

- r < 0,60 : à revoir ;
- 0,60 ≤ r < 0,85 : en progression ;
- r ≥ 0,85 : plutôt maîtrisée.

La confiance affichée (faible avant 3 réponses, moyenne avant 8, élevée ensuite) est un indicateur heuristique de quantité d'observations, pas un intervalle de confiance statistique.

RecommendationService calcule pour une notion évaluée :

P = 0,60 × (1 − r) + 0,25 × min(jours / 7, 1) + bonus

Le bonus vaut 0,15 si moins de trois réponses, sinon zéro. Une notion jamais évaluée reçoit la priorité 0,75. Les notions sont triées par priorité décroissante.

Exemple : 2 bonnes réponses sur 5, dernière activité il y a 4 jours. P = 0,60 × 0,60 + 0,25 × 4/7 = 0,5029. Les coefficients sont des choix de conception, pas des coefficients appris par ML.

La difficulté suggérée dépend aussi du nombre de réponses : avec au moins trois observations, facile si r < 0,55, moyen si r < 0,80, difficile sinon.

## 5. Répétition espacée

Le module flashcard_review.py applique une variante de SM-2 à chaque fiche. L'état contient le nombre de répétitions réussies, l'intervalle précédent, le facteur de facilité EF et la date d'échéance. Le facteur initial vaut 2,5.

L'auto-évaluation propose 1 (à revoir), 3 (difficile) ou 5 (bien retenue). La fonction accepte les notes de 0 à 5.

EF' = max(1,3 ; EF + 0,1 − (5 − q) × (0,08 + (5 − q) × 0,02))

Si q < 3, le compteur de répétitions est remis à zéro et l'intervalle vaut un jour. Sinon, le compteur augmente ; la première répétition vaut un jour, la deuxième six jours, puis l'intervalle est arrondi à partir du produit de l'ancien intervalle et de l'ancien facteur. EF' est conservé avec deux décimales.

Exemple de trois évaluations successives à l'échéance avec q=5 :

| Révision | Répétitions | Intervalle | EF enregistré |
|---|---:|---:|---:|
| Première | 1 | 1 jour | 2,60 |
| Deuxième | 2 | 6 jours | 2,70 |
| Troisième | 3 | 16 jours | 2,80 |

Le planning agrégé par notion (spaced_repetition.py) utilise une règle distincte inspirée de SM-2 ; ne pas confondre les deux. Les dates ne garantissent pas une mémorisation optimale.

## 6. Séance courte et carnet d'erreurs

Le carnet regroupe les questions ayant au moins une réponse incorrecte et regarde la dernière réponse enregistrée. Une nouvelle réponse correcte résout la rature ; une nouvelle erreur la réactive. Le rendez-vous sélectionne d'abord les erreurs non résolues (nombre d'erreurs décroissant), puis les fiches dues, les notions fragiles et les fiches non évaluées. La durée correspond à un budget indicatif d'une minute par fiche. L'auto-évaluation modifie les échéances, pas le score des quiz.

## 7. Machine Learning : prédire la prochaine réponse

Le simulateur crée des étudiants fictifs et des notions avec un niveau initial aléatoire. La probabilité de réussite dépend de la maîtrise simulée, de l'oubli et de la difficulté. À chaque observation, les variables précédant la réponse sont enregistrées avant la mise à jour du profil.

Les quatre variables explicatives sont attempts_count, prev_success_rate, days_since_last et difficulty_code. La cible will_succeed vaut 0 ou 1. La prédiction concerne une réponse, pas la réussite à un examen.

### Régression logistique

Après standardisation, le modèle calcule z = b + somme(w_j × x_j), puis p = 1 / (1 + exp(-z)). La classe prédite est déterminée à partir du seuil de décision usuel. Les coefficients standardisés aident à interpréter le sens des associations, sans prouver de causalité.

### Random Forest

Plusieurs arbres de décision apprennent à partitionner les observations ; leurs probabilités sont moyennées. Le modèle comparatif utilise 100 arbres de profondeur maximale 6. L'importance par réduction d'impureté est indicative.

### Protocole

40 étudiants × 20 sessions = 800 lignes simulées. Le test contient 10 étudiants (200 lignes) distincts des 30 étudiants d'entraînement (600 lignes). La validation croisée à trois plis par groupe utilise uniquement l'entraînement. Le scaler est ajusté dans chaque pli. La baseline prédit la réussite lorsque le taux précédent est au moins 0,5. La régression logistique est choisie avant le test.

### Résultats réellement exécutés

Résultats de [GitHub Actions, commit b017925](https://github.com/mohammedbouaouin-1/StudyMate-ai/actions/runs/47318592542), graine 42 :

| Modèle | Accuracy | F1 | ROC-AUC | Brier | AUC CV moyenne ± écart-type |
|---|---:|---:|---:|---:|---:|
| Baseline | 0,48 | 0,5667 | 0,5358 | 0,3414 | — |
| Régression logistique | 0,65 | 0,7083 | 0,7294 | 0,2108 | 0,6803 ± 0,0117 |
| Random Forest | 0,67 | 0,6857 | 0,7097 | 0,2165 | 0,6604 ± 0,0090 |

Accuracy = bonnes prédictions / total. F1 = moyenne harmonique de précision et rappel. ROC-AUC mesure le classement des deux classes. Brier = moyenne des erreurs quadratiques entre les probabilités et les cibles binaires (plus petit = mieux).

La forêt obtient ici la meilleure accuracy ; la régression logistique obtient le meilleur F1, ROC-AUC et Brier. Il s'agit d'une expérience sur une simulation, pas d'une validation auprès d'étudiants. Les probabilités expérimentales ne pilotent pas le planning.

## 8. Reproduire les vérifications

```powershell
python -m pytest -q
python -m scripts.evaluate_retrieval
python -m scripts.evaluate_ml
```

Le banc RAG de neuf questions obtient Hit@3, Recall@3, MRR@3 et rejet hors sujet à 100 % sur le corpus fictif prévu. Ce jeu très réduit ne permet pas d'estimer la performance sur des documents réels. Les appels Gemini/Ollama doivent être évalués séparément avec des cours et questions de référence.
