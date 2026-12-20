# Trading manuel

Outils pour le trading manuel de Tsuna.

- **Asian box** (`index.html`) : replay bougie par bougie de la session asiatique (box 18h → 00h New York),
  événements après la prise de liquidité, état du marché en 3 mots, scénarios récurrents vérifiés sur la dernière année.
  Page statique, aucune installation. Données dans `data/` (séances 5 min, int16 encodés en base64).
- `outils/build_donnees.py` : reconstruit les fichiers de `data/` depuis les archives mensuelles Binance.
- **Atelier manuel** (`atelier.html`) : replay bougie par bougie (4h, 1h, 15m, 5m), dessins (zone, ligne, tendance,
  étiquettes BOS/CHoCH…), trades avec stop et objectif en R, check-list, journal, statistiques et export pour Claude.
  Données dans `data/atelier/SYMBOLE/AAAA-MM.txt` (bougies 5 min continues, float32 O,H,L,C en base64),
  construites par `outils/build_atelier.py`. Graphiques : TradingView Lightweight Charts 4.2.3 (licence Apache 2.0, `vendor/`).

## Structure libre (`structure.html`)

Graphique navigable sur tout l'historique (15m, 1h, 4h, 1D), barre d'outils façon TradingView (positions Long / Short jugées
sur la suite du graphique, fibo, rectangle, chemin, rayon, swing, ligne, crayon, ovale, repère, flèche ; couleur, opacité, trait et presets par outil). Tu poses tes marques :
points de swing (couleur = unité de temps : 15m bleu, 1h rouge, 4h vert, 1D jaune), BOS / CHoCH, fibo (le 1 puis le 0), OB. « Structure auto »
superpose la structure calculée (pivots 5 bougies, BOS à la clôture). Chaque fibo est évalué : conditions de chaque
setup de « Mes setups » (biais, BOS, OB dans 0,618-0,886, liquidité, efficience de Kaufman), étoiles d'après
l'historique de la méthode auto avec les mêmes conditions, et ce qui s'est passé ensuite (limite 0,786, stop derrière
le 1, objectif le 0). Marques gardées dans le navigateur (`structure1`), export « Copier pour Claude ».

Données : `outils/build_h1.py` (bougies 1h sur tout l'historique) et `outils/structure_tsuna.py` → `data/methode.json`.
