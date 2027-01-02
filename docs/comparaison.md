# Comparaison des modèles

PR AUC en validation croisée (3 plis stratifiés), calculée sur le train seulement.
Un modèle au hasard obtiendrait environ 0,117.

| Modèle | standard | robust | minmax | Meilleur réglage |
|--------|---------:|-------:|-------:|------------------|
| logreg | 0.390 | 0.390 | 0.390 | C=1 |
| hgb    | 0.430 | 0.430 | 0.430 | learning_rate=0.05, max_depth=None |
| rf     | 0.417 | 0.417 | 0.417 | max_depth=None, min_samples_leaf=5 |
| knn    | 0.337 | 0.317 | 0.351 | k=100 (standard, minmax), k=50 (robust) |

## Questions

### 1. Effet de la normalisation

Elle ne change rien pour hgb et rf : un arbre compare une valeur à un seuil, et changer d'échelle
garde le même ordre entre les clients. Elle change le plus knn, qui calcule des distances : la colonne
qui a les plus grandes valeurs pèse le plus. La régression logistique compense l'échelle avec ses poids,
seule la régularisation la rend un peu sensible.

### 2. Pourquoi knn est le moins bon avec RobustScaler

`describe()` montre que `pdays` vaut -1 au moins jusqu'au 3e quartile. L'écart entre quartiles est donc
nul et RobustScaler ne réduit pas la colonne. Avec des valeurs jusqu'à plusieurs centaines, `pdays`
domine la distance.

### 3. Meilleur k au bord de la grille

On ne sait pas si le score continue de monter après 100. Il faut ajouter des valeurs plus grandes
(150, 200, 300) et relancer la recherche.

### 4. Pourquoi chercher sur le train seulement

La validation sert à choisir le modèle et le seuil, le test à annoncer le résultat. Les utiliser pour
régler les hyperparamètres donnerait un score trop optimiste.

## Choix du modèle dans MLflow

| Modèle | cout_val |
|--------|---------:|
| hgb    | 28 800 € |
| rf     | 29 655 € |
| logreg | 32 165 € |
| knn    | 32 290 € |

### 1. Modèle retenu

hgb, car c'est le moins cher sur la validation. Il a aussi la meilleure PR AUC en validation croisée.

### 2. Pourquoi choisir sur cout_val et pas cout_test

Le test doit rester jamais utilisé pour décider, sinon le coût annoncé n'est plus une estimation
honnête de ce qui arrivera sur de nouveaux clients.

## Séance 4 — Registre de modèles

### 1. Pourquoi l'API chargera-t-elle `@champion`, et non « version 2 » ?

`@champion` est une étiquette que l'on déplace. Quand un meilleur modèle arrive, on la pose sur la
nouvelle version et l'API le sert sans que son code change. Avec un numéro écrit en dur, il faudrait
modifier, relire et redéployer le code à chaque nouveau modèle. Le numéro peut aussi différer d'un
ordinateur à l'autre.

### 2. Pourquoi le challenger doit-il être un autre type de modèle ?

C'est la solution de secours. Deux versions du même algorithme font à peu près les mêmes erreurs et
échouent ensemble. Un autre type de modèle apporte une vraie alternative si le champion se comporte
mal en production, et une comparaison utile.

## Séance 4 — Dérive et réentraînement

### Détecter la dérive

On compare la distribution de `age`, `balance` et `campaign` entre l'historique (les 30 000 premiers
clients) et le dernier lot arrivé, avec le PSI. Il y a dérive dès qu'une seule colonne dépasse 0,2.

| Lot | age | balance | campaign | Verdict |
|-----|----:|--------:|---------:|---------|
| lot_1 | 0.083 | 0.066 | 0.077 | pas de dérive |
| lot_2 | 0.116 | 0.031 | 0.056 | pas de dérive |
| lot_3 | 0.346 | 0.353 | 0.281 | dérive |

### 1. Pourquoi avoir exclu `month` ?

Le fichier est rangé par date : chaque lot couvre une autre période que l'historique, donc la
répartition des mois diffère toujours fortement (PSI très élevé). Cela reflète le calendrier des
campagnes, pas un changement des clients. Garder `month` déclencherait une alerte à chaque lot.

### 2. Le contrat refuse-t-il lot_3 ?

Avec les règles de notre contrat, lot_3 est accepté : ses valeurs restent dans les bornes et les
listes. La dérive n'est pas une erreur de données. Chaque ligne est plausible, c'est la
répartition des clients qui a changé. Un contrat contrôle la forme des données, le PSI surveille leur
distribution.

### Réentraîner et promouvoir

On compare deux modèles hgb : l'ancien, appris sur l'historique seul, et le nouveau, appris sur
l'historique, lot_1, lot_2 et une moitié de lot_3. Les deux sont jugés sur l'autre moitié de lot_3, avec
le même seuil de 0,10. Le nouveau devient `@champion` seulement s'il coûte moins cher, sinon
`@challenger`. Ici : 44 450 € pour l'ancien contre 17 625 € pour le nouveau.

### 3. Pourquoi ne pas juger sur tout lot_3 ?

Le nouveau modèle en a appris la moitié. Le juger sur des clients déjà vus serait une fuite : son coût
serait trop optimiste et la comparaison avec l'ancien ne serait plus équitable.

### 6. Mêmes hyperparamètres que le champion du TP 3 ?

Non. `build_pipeline("hgb")` utilise les valeurs par défaut (`learning_rate=0.1`), alors que la
recherche du TP 3 avait retenu `learning_rate=0.05` (`max_depth=None` dans les deux cas). Relancer la
recherche à chaque réentraînement coûte du temps et rend les modèles moins comparables. On peut garder
les meilleurs réglages connus et ne refaire la recherche que de temps en temps, ou quand le coût se
dégrade malgré le réentraînement.

## Séance 5 — API

### 1. Pourquoi charger le modèle dans `lifespan` et pas dans `predict` ?

Charger un modèle lit un fichier et reconstruit l'objet, ce qui est lent. Dans `lifespan`, on le fait
une fois au démarrage. Dans `predict`, on le ferait à chaque requête. En plus, un modèle absent ou
illisible empêche le service de démarrer, au lieu d'échouer au premier appel.

### 2. Pourquoi préférer une erreur 422 pour `"job": "pilote"` ?

Le pipeline ignorerait la catégorie inconnue et renverrait une probabilité qui a l'air normale, mais
calculée sur une donnée fausse. Le conseiller prendrait une décision sans le savoir. L'erreur signale
le problème tout de suite, à celui qui peut le corriger.

### 3. Pourquoi `test_api.py` tourne-t-il dans la CI sans le registre MLflow ?

La fixture entraîne un petit modèle sur l'échantillon commité, l'enregistre dans un dossier
temporaire au même format, et fait pointer `api.DOSSIER` dessus.
