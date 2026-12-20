# Trading manuel

App web d'une seule page pour trader à la main, pensée pour Tsuna. En ligne : https://tsunaaa2.github.io/Trading-manuel/

- `index.html` : le graphique plein écran (15m, 1h, 4h, 1D, tout l'historique). Barre d'objets façon TradingView à gauche
  (positions Long / Short, fibo avec premium / discount, golden 0,618-0,786 et silver 0,786-0,886, rectangle OB, chemin,
  rayon, swing, ligne, crayon, ovale, repère, flèche, BOS, CHoCH), couleur des marques = unité de temps, réglage
  couleur / opacité / trait. Panneau d'analyse à droite (s'ouvre et se ferme) : reconnaît le setup du build sur chaque
  fibo (OB dans la golden + confirmation 15 min : CHoCH ou pin bar + englobante), étoiles d'après l'historique, et note
  chaque position. « Aide » affiche la structure calculée. « Envoyer à Claude » copie les marques.
- `build.html` : le build (setups actifs et en test, dont l'Asian box). Les setups se règlent avec Claude, pas dans l'app.

Données (bougies Binance 5 min) dans `data/atelier/SYM/` ; calculs dans `outils/` :
`build_atelier.py` (mois 5 min), `build_h1.py` (1h sur tout l'historique), `setup_tsuna.py` → `data/setup.json`
(le setup du build), `structure_tsuna.py` → `data/methode.json`, `strategie.py` → `data/strategie.json` (Asian box).
Graphiques : TradingView Lightweight Charts 4.2.3 (`vendor/`, licence Apache 2.0).
