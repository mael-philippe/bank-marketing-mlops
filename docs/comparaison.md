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
