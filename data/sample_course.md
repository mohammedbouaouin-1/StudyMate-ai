# 1. Apprentissage supervisé

L'apprentissage supervisé consiste à entraîner un modèle à partir d'exemples étiquetés, où chaque observation d'entrée est associée à une réponse attendue. On distingue principalement deux familles de tâches : la classification (prédire une catégorie discrète, comme spam ou non spam) et la régression (prédire une valeur numérique continue, comme le prix d'un logement).

Les algorithmes classiques incluent la régression linéaire, la régression logistique, les arbres de décision, les forêts aléatoires et les machines à vecteurs de support (SVM).

# 2. Sur-apprentissage et généralisation

Le sur-apprentissage (overfitting) survient lorsqu'un modèle mémorise trop fidèlement les données d'entraînement, y compris le bruit, au détriment de ses performances sur de nouvelles données. À l'inverse, le sous-apprentissage (underfitting) apparaît lorsque le modèle est trop simple pour capter la structure réelle du problème.

Pour mesurer la capacité de généralisation, on sépare les données en un jeu d'entraînement et un jeu de test, ou l'on utilise une validation croisée (k-fold cross-validation). La régularisation et l'augmentation de la quantité de données permettent de réduire le sur-apprentissage.

# 3. Métriques d'évaluation

Le choix de la métrique dépend du problème traité. En classification, l'exactitude (accuracy) mesure la proportion de bonnes prédictions, mais peut être trompeuse lorsque les classes sont déséquilibrées. On utilise alors la précision, le rappel (recall), le score F1 et l'aire sous la courbe ROC (ROC-AUC).

En régression, on évalue généralement l'erreur quadratique moyenne (MSE), sa racine (RMSE), l'erreur absolue moyenne (MAE) et le coefficient de détermination R².
