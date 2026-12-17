# Trading manuel

Outils pour le trading manuel de Tsuna.

- **Asian box** (`index.html`) : replay bougie par bougie de la session asiatique (box 18h → 00h New York),
  événements après la prise de liquidité, état du marché en 3 mots, scénarios récurrents vérifiés sur la dernière année.
  Page statique, aucune installation. Données dans `data/` (séances 5 min, int16 encodés en base64).
- `outils/build_donnees.py` : reconstruit les fichiers de `data/` depuis les archives mensuelles Binance.
