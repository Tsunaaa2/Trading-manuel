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
