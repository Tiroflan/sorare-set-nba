# Ce qu'on sait

Registre tenu par la routine du matin et la passe du lundi (voir METHODE.md). Chaque ligne donne la date, le chiffre et la source. Les z du jour sont dans `python src/verdicts.py`.

## Établi (|z| ≥ 2,5)

- **Les props des bookmakers font mieux que l'historique** : plus proches du réel de 0,42 pt en moyenne, 760 joueurs, z = 3,97 (25/11). On les utilise déjà, rien à changer.
- **Nos projections font mieux que la projection officielle de Sorare** : plus proches du réel de 0,50 pt, 786 joueurs, z = 3,07 (25/11).
- **Les équipes proposées font moins que leur projection** : meilleure équipe de chaque soir, -32 pts en moyenne sur 12 soirs, z = -3,11 (25/11). Repassé à tendance le 30/11 : -22 pts sur 15 soirs, z = -2,46 (`python src/verdicts.py`).
- **Notre total de points d'un match fait moins bien que celui des bookmakers** : +1,3 pt d'erreur en plus que les cotes, 83 matchs, z = 3,39 (30/11, `python src/verdicts.py` ; z = 2,26 la veille). Notre estimation date de la veille, les cotes du coup d'envoi. Corrigé à la passe du lundi 30/11 : SHRINK_GAMES 6 -> 12 ; test hors échantillon, appris sur les matchs d'avant le 24/11, vérifié sur les 38 matchs depuis : erreur sur le total 15,10 -> 14,77 pts. Verdict reparti du 30/11.
- **Cause du trou des équipes, en deux morceaux** (échéance traitée le 25/11, `python src/diag_equipes.py`, 12 soirs du 12 au 23/11) : sur -32,3 pts par soir, -13,0 viennent des joueurs eux-mêmes (sous leur projection finale) et -19,2 du glissement (forfaits et projections revues à la baisse entre le choix et le match). La part joueurs est stable avant et après la correction du 18/11 (-12,6 puis -13,4) : c'est un biais de sélection, les joueurs choisis font -1,78 pt contre leur projection (238 cas, z = -1,93) quand les autres font +0,72 (2 888 cas, z = 3,86), soit 2,5 pts d'écart par joueur malgré TEAM_SHRINK 0,87. Le glissement s'est creusé depuis le 18/11 (-25,2 contre -13,3 avant), mais LATE_NEWS_OUT (3 %, ajouté le 23/11) n'a qu'un soir mesuré (23/11, glissement 0) : trop tôt pour le juger. Correction proposée à la passe du lundi 30/11 (voir l'échéancier).
- **Mise à jour du 30/11 (échéance, `python src/diag_equipes.py`, 15 soirs, 25 et 29/11 incomplets)** : le trou s'est réduit, -22,3 pts par soir dont joueurs -6,1 et glissement -16,2. Depuis le 18/11 (9 soirs) : joueurs -1,7, glissement -18,1. Biais de sélection depuis le 18/11 : choisis -1,8 pt contre leur projection (185 cas, z = -1,6), autres +0,3 (2 619 cas, z = 1,3) : l'écart demeure mais n'est plus significatif. Glissement des soirs depuis le 23/11 (LATE_NEWS_OUT 3 %) : 0, -5, -5, -2, soit -3 en moyenne sur 4 soirs, contre -44, -60, -6, -41 du 19 au 22/11 : garder 3 %. Le gros du glissement passé vient de ces 4 soirs. TEAM_SHRINK : décision laissée à la passe du lundi avec test hors échantillon.
- **TEAM_SHRINK gardé à 0,87** (passe du lundi 30/11) : la pente réel contre projection, rapportés à la moyenne du niveau d'étoiles, vaut 0,875 sur 1 823 joueurs (0,883 du 12 au 23/11, 0,850 depuis le 24/11) : le réglage est déjà au bon niveau. Joueurs choisis depuis le 24/11 : -0,4 pt contre leur projection rétrécie (43 cas, z -0,2). Les renforcer pour effacer le -1,5 des nuits anciennes demanderait une pente sous 0,75, qui collerait au hasard de ces nuits. Le reste du trou est le glissement, suivi jusqu'au 07/12.
- **Fourchette ±1 écart-type trop large, mais seulement pour les joueurs avec props depuis le 24/11** (passe du lundi 30/11) : le verdict global (71 %, z 2,65) mélangeait deux régimes. Du 16 au 23/11 : avec props 66 %, sans props 78 %. Depuis VOL_SHRINK (24/11) : avec props 75 % (274 joueurs, z 2,4), sans props 66 % (198, z -0,6). Corrigé : SD_WIDEN_PROPS 1,1 -> 0,97, test hors échantillon 76 % -> 68 % sur 155 joueurs des 27 et 28/11. Verdict reparti du 30/11.
- **Petit total : la piste du 24/11 est réfutée, c'est l'inverse** (échéance traitée le 02/12, `python src/verdicts.py`, nuits depuis le 24/11 qui n'ont pas servi à la trouver) : les joueurs des matchs à 220 pts ou moins font +0,17 écart-type au-dessus de leur projection contre -0,04 pour les autres, 372 joueurs, z = +2,91. ADJ_LOW_TOTAL (0,98) va dans le mauvais sens : retrait (1,0) prévu à la passe du lundi 07/12, après test hors échantillon. Pas de règle inverse ajoutée : ce serait une nouvelle piste à suivre, pas une conclusion.

## Effets appliqués à moitié le 24/11 (échéance du 30/11, 5 nuits du 24 au 29/11, pas de journal le 26)

- **Petit total (ADJ_LOW_TOTAL 0,98)** : sens inversé. Joueurs des matchs à 220 ou moins : +0,11 écart-type contre -0,08 pour les autres (270 joueurs), z = +2,45, juste sous le seuil. Tranché le 02/12 (z +2,91, voir Établi) : retrait le 07/12.
- **Outsider (ADJ_UNDERDOG 1,04)** : rien de net, -0,05 écart-type contre +0,01 (110 joueurs), z = -0,64. Garder, trop tôt.
- **Élan des props (ADJ_PROPS_SURGE 1,07)** : depuis le 24/11, ces joueurs font encore +3,7 pts au-dessus de la projection déjà relevée de 7 % (15 joueurs, z = 1,06) ; avant le 24/11, +3,4 (42 joueurs, z = 1,88). Même sens, trop peu de cas. Garder 7 %.

## Réfuté ou sans effet (ne pas rouvrir sans nouvelles données)

- **Aléa commun aux joueurs d'un même match** : corrélation -0,03, idée « regrouper deux joueurs d'un même match » écartée (16/11).
- **Titulaire qui revient de blessure** : ses coéquipiers sans props ne font pas moins que prévu, 22 joueurs, -0,2 min, +0,5 pt (23/11).
- **Recalage global des projections sur l'historique** : pas de gain hors échantillon, appris du 12 au 16/11 et testé sur 325 joueurs (erreur moyenne 7,13 -> 7,32) (23/11).
- **Titulaires promus** : pas d'écart, 113 joueurs du 12 au 23/11 (+0,1 pt, z 0,1) et 44 depuis (-0,3 pt, z -0,2), alors qu'ils jouent 2 à 3 min de moins que prévu (passe du lundi 30/11, fouille du passé, non suivi).

## En cours (tendance ou trop tôt)

Pistes de la passe du lundi 30/11, trouvées en fouillant le passé (règle 4 : rien d'établi), proposées à Romain :

- **Queue basse de la simulation trop légère pour les joueurs sans props** : rejoués avec calib_check, 12,6 % sous le 10e centile du 12 au 23/11 (508 joueurs) et 17,1 % depuis (246), pour 10 % attendus ; au-dessus du 90e, 9,3 % puis 5,3 %. Avec DISP_HIST bas 1,2 -> 1,4 : 8,3 % puis 10,2 %.
- **Le biais moyen a disparu depuis le 24/11** : avec props +1,06 pt du 12 au 23/11 (760 joueurs, z 2,6), +0,09 depuis (274, z 0,1) ; sans props +0,17 puis -0,16. Le verdict « biais » (z 1,85) est porté par les nuits anciennes.
- **Les remplaçants qui explosent ont des coéquipiers absents** : les 7 remplaçants à +20 pts ou plus depuis le 23/11 (Dieng, Filipowski, Harkless, Alvarado, Kornet, Murray, Carter) jouaient 20 à 32 min pour 8 à 15 prévues, tous avec 3 à 5 absents dans leur équipe. Mais 68 % des équipes ont 3 absents ou plus un soir donné (131 équipes-soirs, 3,3 en moyenne) : la coïncidence ne prouve rien. Le verdict « report » (z 1,81), qui ne compte que les absences fraîches de titulaires, reste le bon test.

Suivi chaque matin par `src/verdicts.py` : fourchette ±1 écart-type, biais moyen, élan des props, projections de 25 pts ou plus sans props, chance de jouer des incertains, rythme, tag explosif, petit total, outsider, estimations de match, total des matchs, report de minutes après blessure, banc d'essai paris.
