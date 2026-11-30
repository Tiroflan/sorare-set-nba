# Ce qu'on sait

Registre tenu par la routine du matin et la passe du lundi (voir METHODE.md). Chaque ligne donne la date, le chiffre et la source. Les z du jour sont dans `python src/verdicts.py`.

## Établi (|z| ≥ 2,5)

- **Les props des bookmakers font mieux que l'historique** : plus proches du réel de 0,42 pt en moyenne, 760 joueurs, z = 3,97 (25/11). On les utilise déjà, rien à changer.
- **Nos projections font mieux que la projection officielle de Sorare** : plus proches du réel de 0,50 pt, 786 joueurs, z = 3,07 (25/11).
- **Les équipes proposées font moins que leur projection** : meilleure équipe de chaque soir, -32 pts en moyenne sur 12 soirs, z = -3,11 (25/11). Repassé à tendance le 30/11 : -22 pts sur 15 soirs, z = -2,46 (`python src/verdicts.py`).
- **Notre total de points d'un match fait moins bien que celui des bookmakers** : +1,3 pt d'erreur en plus que les cotes, 83 matchs, z = 3,39 (30/11, `python src/verdicts.py` ; z = 2,26 la veille). Notre estimation date de la veille, les cotes du coup d'envoi. Action écrite dans le verdict : SHRINK_GAMES plus grand dans team_ratings.py, pour la passe du lundi.
- **Cause du trou des équipes, en deux morceaux** (échéance traitée le 25/11, `python src/diag_equipes.py`, 12 soirs du 12 au 23/11) : sur -32,3 pts par soir, -13,0 viennent des joueurs eux-mêmes (sous leur projection finale) et -19,2 du glissement (forfaits et projections revues à la baisse entre le choix et le match). La part joueurs est stable avant et après la correction du 18/11 (-12,6 puis -13,4) : c'est un biais de sélection, les joueurs choisis font -1,78 pt contre leur projection (238 cas, z = -1,93) quand les autres font +0,72 (2 888 cas, z = 3,86), soit 2,5 pts d'écart par joueur malgré TEAM_SHRINK 0,87. Le glissement s'est creusé depuis le 18/11 (-25,2 contre -13,3 avant), mais LATE_NEWS_OUT (3 %, ajouté le 23/11) n'a qu'un soir mesuré (23/11, glissement 0) : trop tôt pour le juger. Correction proposée à la passe du lundi 30/11 (voir l'échéancier).
- **Mise à jour du 30/11 (échéance, `python src/diag_equipes.py`, 15 soirs, 25 et 29/11 incomplets)** : le trou s'est réduit, -22,3 pts par soir dont joueurs -6,1 et glissement -16,2. Depuis le 18/11 (9 soirs) : joueurs -1,7, glissement -18,1. Biais de sélection depuis le 18/11 : choisis -1,8 pt contre leur projection (185 cas, z = -1,6), autres +0,3 (2 619 cas, z = 1,3) : l'écart demeure mais n'est plus significatif. Glissement des soirs depuis le 23/11 (LATE_NEWS_OUT 3 %) : 0, -5, -5, -2, soit -3 en moyenne sur 4 soirs, contre -44, -60, -6, -41 du 19 au 22/11 : garder 3 %. Le gros du glissement passé vient de ces 4 soirs. TEAM_SHRINK : décision laissée à la passe du lundi avec test hors échantillon.

## Effets appliqués à moitié le 24/11 (échéance du 30/11, 5 nuits du 24 au 29/11, pas de journal le 26)

- **Petit total (ADJ_LOW_TOTAL 0,98)** : sens inversé. Joueurs des matchs à 220 ou moins : +0,11 écart-type contre -0,08 pour les autres (270 joueurs), z = +2,45, juste sous le seuil. Si le z passe 2,5, la règle écrite dit retirer.
- **Outsider (ADJ_UNDERDOG 1,04)** : rien de net, -0,05 écart-type contre +0,01 (110 joueurs), z = -0,64. Garder, trop tôt.
- **Élan des props (ADJ_PROPS_SURGE 1,07)** : depuis le 24/11, ces joueurs font encore +3,7 pts au-dessus de la projection déjà relevée de 7 % (15 joueurs, z = 1,06) ; avant le 24/11, +3,4 (42 joueurs, z = 1,88). Même sens, trop peu de cas. Garder 7 %.

## Réfuté ou sans effet (ne pas rouvrir sans nouvelles données)

- **Aléa commun aux joueurs d'un même match** : corrélation -0,03, idée « regrouper deux joueurs d'un même match » écartée (16/11).
- **Titulaire qui revient de blessure** : ses coéquipiers sans props ne font pas moins que prévu, 22 joueurs, -0,2 min, +0,5 pt (23/11).
- **Recalage global des projections sur l'historique** : pas de gain hors échantillon, appris du 12 au 16/11 et testé sur 325 joueurs (erreur moyenne 7,13 -> 7,32) (23/11).

## En cours (tendance ou trop tôt)

Suivi chaque matin par `src/verdicts.py` : fourchette ±1 écart-type, biais moyen, élan des props, projections de 25 pts ou plus sans props, chance de jouer des incertains, rythme, tag explosif, petit total, outsider, estimations de match, total des matchs, report de minutes après blessure, banc d'essai paris.
