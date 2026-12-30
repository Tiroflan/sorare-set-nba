"""Ce qu'on peut conclure, statistiquement, de tout ce que le journal a vu.

Chaque question ouverte est testée avec les bilans des soirs joués : un écart
mesuré, divisé par l'écart qu'on attendrait par simple hasard, donne un score z.
  |z| < 1,5        trop tôt : rien qu'on ne puisse expliquer par le hasard
  1,5 <= |z| < 2,5 tendance : à surveiller, pas encore prouvé
  |z| >= 2,5       on peut conclure (moins d'environ 1 chance sur 80 que ce soit le hasard)
Le seuil de 2,5 (au lieu des 2 habituels) tient compte du nombre de questions
testées en même temps : avec une dizaine de tests, un z de 2 finit par sortir
par hasard sur l'un d'eux.

Quand une question n'est pas tranchée, on estime combien de soirs il faudrait
encore si l'écart actuel se maintient (la précision croît comme la racine du
nombre d'observations).

Pour ne rien oublier : chaque question porte l'action à mener si elle se confirme.
Usage : python src/verdicts.py
"""

import json
import math
import statistics as st
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
J = ROOT / "journal"
SOLID, TREND = 2.5, 1.5
RECAL_DATE = "2026-11-16"  # premier soir projeté avec la simulation élargie
SD_RECAL = "2026-11-30"  # premier soir avec SD_WIDEN_PROPS 0,97 (passe du lundi 30/11) : la fourchette repart de là
MATCH_RECAL = "2026-11-30"  # premier soir avec SHRINK_GAMES 12 (passe du lundi 30/11) : verdicts de match repartent de là
BIAS_FROM = "2026-11-24"  # biais moyen compté depuis les réglages du 24/11 (oui de Romain le 30/11)
LOWTAIL_FROM = "2026-12-14"  # premier soir avec DISP_HIST bas 1,4 (passe du lundi 14/12) ; verdict ajouté le 30/11, conclu le 07/12 (z 3,5)
NOPROPS_FROM = "2026-12-14"  # verdict « sans_props » ajouté le 14/12 (passe du lundi) : jugé seulement sur les nuits suivantes
BENCH_RECAL = "2026-11-24"  # premier soir avec la règle des fins de banc du 24/11 (mi-chemin)
LENTBANC_FROM = "2026-12-21"  # verdict « lent_banc » ajouté le 21/12 (passe du lundi) : jugé seulement sur les nuits suivantes
CHOIX_FROM = "2026-12-21"  # verdict « choix_sans_props » ajouté le 21/12 (passe du lundi) : idem
MIX_FROM = "2026-12-23"  # verdicts « melange_sorare » et « stars_45 » ajoutés le 23/12 (rejeu des soirs) : jugés seulement sur les nuits suivantes

PENTE_FROM = "2026-12-30"  # verdicts « pente_hist », « melange_hist » et « fourchette_petits » ajoutés le 30/12 : idem
# Droite réel = a + b x projection des joueurs sans props, apprise sur les nuits du 24/11 au 28/12 (1 643 joueurs).
# Figée : ne pas la réapprendre tant que le verdict « pente_hist » n'est pas tranché.
PENTE_A, PENTE_B = 3.48, 0.71


def _load():
    nights = []
    for f in sorted(J.glob("bilan-*.json")):
        b = json.loads(f.read_text(encoding="utf-8"))
        jf = J / f"{b['night']}.json"
        j = json.loads(jf.read_text(encoding="utf-8")) if jf.exists() else {"players": {}, "teams": None}
        nights.append((b, j))
    return nights


def _verdict(z):
    if z is None:
        return "trop tôt"
    a = abs(z)
    return "on peut conclure" if a >= SOLID else "tendance" if a >= TREND else "trop tôt"


def _remaining(z, n_obs, per_night):
    """Soirs encore nécessaires pour atteindre |z| = 2,5 si l'écart se maintient."""
    if z is None or abs(z) >= SOLID or per_night <= 0:
        return None
    if abs(z) < 0.3:
        return "rien de visible pour l'instant : pas d'écart à confirmer"
    need = n_obs * (SOLID / abs(z)) ** 2 - n_obs
    soirs = math.ceil(need / per_night)
    return f"environ {soirs} soir{'s' if soirs > 1 else ''} de plus si l'écart se maintient" if soirs <= 40 \
        else "plus de 40 soirs : l'écart est trop petit pour être tranché d'ici le 6 janvier"


def _item(key, question, chiffre, z, n_obs, per_night, action):
    return {"key": key, "question": question, "chiffre": chiffre, "z": None if z is None else round(z, 2),
            "verdict": _verdict(z), "reste": _remaining(z, n_obs, per_night), "action": action}


def _var(p):
    """Variance du score d'un joueur, chance de jouer comprise."""
    pct, e, sd = p.get("pct", 1), p.get("exp", 0), p.get("sd", 0)
    return pct * sd * sd + pct * (1 - pct) * e * e


TEAM_PRIOR_NIGHTS = 5  # le trou mesuré compte pour n / (n + 5) : moitié avec 5 soirs, 80 % avec 20


def team_offset():
    """Correction ajoutée au score des équipes dans la simulation : trou moyen des équipes
    proposées (réel - projeté, toutes les équipes complètes d'un soir, moyenné par soir),
    réduit tant qu'il y a peu de soirs. Se recalcule chaque nuit : si le trou n'était que
    de la malchance, la correction s'efface d'elle-même. Renvoie (correction, soirs, trou)."""
    nights = _load()
    actual = {(b["night"], r["slug"]): (r["actual"] or 0.0) for b, _ in nights for r in b["joueurs"]}
    per_night = []
    for b, j in nights:
        nxt = (date.fromisoformat(b["night"]) + timedelta(days=1)).isoformat()
        gaps = []
        for t in (j.get("teams") or {}).get("list") or []:
            pts = [actual.get((b["night"], s), actual.get((nxt, s))) for s in t["slugs"]]
            if None not in pts:
                gaps.append(sum(pts) - t["mu"])
        if gaps:
            per_night.append(st.mean(gaps))
    if not per_night:
        return 0.0, 0, 0.0
    n, gap = len(per_night), st.mean(per_night)
    return gap * n / (n + TEAM_PRIOR_NIGHTS), n, gap


def compute():
    nights = _load()
    out = []
    played = [(b["night"], r, j["players"].get(r["slug"], {})) for b, j in nights for r in b["joueurs"]
              if r["played"] and r.get("actual") is not None]
    n_nights = max(1, len(nights))
    per_night = len(played) / n_nights

    # 1. Équipes proposées : la mieux classée pour 240 de chaque soir (une par soir, indépendantes).
    actual = {(b["night"], r["slug"]): (r["actual"] or 0.0) for b, _ in nights for r in b["joueurs"]}
    jall = {b["night"]: j for b, j in nights}
    zs, gaps, split = [], [], []
    for b, j in nights:
        teams = (j.get("teams") or {}).get("list") or []
        if not teams:
            continue
        t = max(teams, key=lambda t: t["p"]["240"])
        nxt = (date.fromisoformat(b["night"]) + timedelta(days=1)).isoformat()
        jn = jall.get(nxt)
        pts, var, fin, ok = 0.0, 0.0, 0.0, True
        for s in t["slugs"]:
            if (b["night"], s) in actual:
                p = j["players"].get(s, {})
                pts += actual[(b["night"], s)]
            elif jn and (nxt, s) in actual:
                p = jn["players"].get(s, {})
                pts += actual[(nxt, s)]
            else:
                ok = False
                continue
            var += _var(p)
            fin += p.get("exp", 0) * p.get("pct", 1)
        if ok and var > 0:
            zs.append((pts - t["mu"]) / math.sqrt(var))
            gaps.append(pts - t["mu"])
            if b["night"] >= "2026-11-18":
                split.append((pts - fin, fin - t["mu"]))
    z = sum(zs) / math.sqrt(len(zs)) if zs else None
    # Découpage (diagnostic du 23/11, src/diag_equipes.py) : joueurs sous leur dernière projection,
    # ou projection revue à la baisse entre le choix et le match (forfait, props plus basses).
    detail = (f" ; depuis la correction du 18/11 ({len(split)} soirs) : {st.mean(a for a, _ in split):+.0f} pts "
              f"de joueurs sous leur dernière projection et {st.mean(g for _, g in split):+.0f} pts de forfaits "
              f"et de projections revues à la baisse après le choix") if split else ""
    out.append(_item(
        "equipes", "Les équipes proposées font-elles leur projection ?",
        f"meilleure équipe de chaque soir : {st.mean(gaps):+.0f} pts en moyenne sur {len(gaps)} soirs "
        f"({sum(g < 0 for g in gaps)} sous la projection){detail}" if gaps else "pas encore de soir complet",
        z, len(zs), 1,
        "relancer python src/diag_equipes.py : si les joueurs sont sous leur dernière projection, renforcer "
        "TEAM_SHRINK ; si ce sont les forfaits après le choix, revoir LATE_NEWS_OUT"))

    # 2. Fourchette depuis l'élargissement : 68 % des joueurs dans ±1 écart-type.
    rec = [(r, p) for n, r, p in played if n >= SD_RECAL and p.get("sd", 0) > 0]
    if not rec:
        out.append(_item("fourchette", "La fourchette ±1 écart-type est-elle bien réglée (68 %) ?",
                         "fourchette des joueurs avec props resserrée le 30/11 (75 % dedans depuis le 24/11) : "
                         "pas encore de soir joué avec le nouveau réglage", None, 0, 1,
                         "relancer python src/calib_check.py et réajuster SD_WIDEN_PROPS, SD_WIDEN_HIST"))
    if rec:
        k = sum(abs(r["actual"] - p["exp"]) <= p["sd"] for r, p in rec)
        frac = k / len(rec)
        z = (frac - 0.68) / math.sqrt(0.68 * 0.32 / len(rec))
        out.append(_item(
            "fourchette", "La fourchette ±1 écart-type est-elle bien réglée (68 %) ?",
            f"{frac:.0%} dans la fourchette sur {len(rec)} joueurs depuis le {SD_RECAL[8:]}/{SD_RECAL[5:7]}",
            z, len(rec), len(rec) / max(1, len({n for n, _, _ in played if n >= SD_RECAL})),
            "relancer python src/calib_check.py sur les soirs depuis le recalage et réajuster DISP_PROPS, DISP_HIST, SD_WIDEN"))

    # 3. Biais global : les projections sont-elles trop basses ou trop hautes ?
    # Compté depuis le 24/11 (oui de Romain le 30/11) : avec props, +1,06 pt avant (760 joueurs, z 2,6),
    # +0,09 depuis (274, z 0,1). Les vieilles nuits pouvaient faire conclure à un biais disparu.
    d = [r["actual"] - p["exp"] for n, r, p in played if "exp" in p and n >= BIAS_FROM]
    if len(d) > 2:
        z = st.mean(d) / (st.stdev(d) / math.sqrt(len(d)))
        out.append(_item(
            "biais", "Nos projections sont-elles trop basses ou trop hautes en moyenne ?",
            f"{st.mean(d):+.1f} pt par joueur sur {len(d)} joueurs depuis le {BIAS_FROM[8:]}/{BIAS_FROM[5:7]}", z, len(d),
            len(d) / max(1, len({n for n, _, _ in played if n >= BIAS_FROM})),
            "corriger le niveau moyen des projections (par source : props ou historique)"))

    # 3 bis. Queue basse des joueurs sans props (proposé par la passe du lundi 30/11, oui de Romain le 30/11).
    # Rejoué avec calib_check : 17,1 % sous le 10e centile depuis le 24/11 (246 joueurs), 12,6 % avant (508),
    # pour 10 % attendus. Trouvé en fouillant le passé : jugé seulement sur les nuits à partir du 30/11.
    try:
        import calib_check
        cs = [c for c in calib_check.cases() if not c["props"] and c["night"] >= LOWTAIL_FROM]
        rk = calib_check.ranks(cs) if cs else []
    except Exception:  # historique absent : la question attend
        rk = []
    act_low = ("appliqué le 14/12 (DISP_HIST bas 1,2 -> 1,4) : si le taux reste au-dessus de 10 %, "
               "regarder d'abord le biais des joueurs sans props avant d'élargir encore")
    if len(rk) < 10:
        out.append(_item("queue_basse", "Les joueurs sans props tombent-ils trop souvent sous leur plancher (10e centile) ?",
                         f"piste du 30/11 (17 % sous le 10e centile depuis le 24/11, 246 joueurs), jugée sur les nuits "
                         f"à partir du {LOWTAIL_FROM[8:]}/{LOWTAIL_FROM[5:7]} : pas encore assez de joueurs ({len(rk)})",
                         None, 0, 1, act_low))
    else:
        frac = sum(x < 0.1 for x in rk) / len(rk)
        z = (frac - 0.10) / math.sqrt(0.10 * 0.90 / len(rk))
        nn = len({c["night"] for c in cs})
        out.append(_item("queue_basse", "Les joueurs sans props tombent-ils trop souvent sous leur plancher (10e centile) ?",
                         f"{frac:.0%} sous le 10e centile sur {len(rk)} joueurs depuis le {LOWTAIL_FROM[8:]}/{LOWTAIL_FROM[5:7]} "
                         f"(10 % attendus)", z, len(rk), len(rk) / max(1, nn), act_low))

    # 3 ter. Biais des joueurs sans props non promus (passe du lundi 14/12). Trouvé sur le passé : du 03 au 12/12,
    # -2,2 pts et -1,8 min par joueur (284 joueurs, 9 nuits sur 9, z -4,3), contre +0,2 pt du 12/11 au 02/12 (1 096).
    # Jugé seulement sur les nuits à partir du 14/12.
    npj = [(r, p) for n, r, p in played if n >= NOPROPS_FROM and "exp" in p
           and not p.get("usesProps") and not p.get("promoted")]
    act_np = ("retirer aux minutes des joueurs sans props non promus l'écart de minutes mesuré, après test hors "
              "échantillon (apprendre avant le 14/12, vérifier depuis), à la passe du lundi")
    if len(npj) > 2:
        d = [r["actual"] - p["exp"] for r, p in npj]
        dm = [r["min"] - p["estMin"] for r, p in npj if r.get("min") is not None and p.get("estMin") is not None]
        z = st.mean(d) / (st.stdev(d) / math.sqrt(len(d))) if st.stdev(d) > 0 else None
        nn = len({n for n, _, p in played if n >= NOPROPS_FROM})
        out.append(_item(
            "sans_props", "Les joueurs sans props (non promus) sont-ils projetés trop haut ?",
            f"{st.mean(d):+.1f} pt et {st.mean(dm) if dm else 0:+.1f} min par joueur sur {len(d)} joueurs depuis le "
            f"{NOPROPS_FROM[8:]}/{NOPROPS_FROM[5:7]}", z, len(d), len(d) / max(1, nn), act_np))
    else:
        out.append(_item("sans_props", "Les joueurs sans props (non promus) sont-ils projetés trop haut ?",
                         "piste du 14/12 (-2,2 pts et -1,8 min par joueur du 03 au 12/12, 284 joueurs), jugée sur les "
                         "nuits à partir du 14/12 : pas encore de nuit jouée", None, 0, 1, act_np))

    # 4. Props contre historique (mêmes joueurs).
    pr = [abs(r["actual"] - p["hist"]) - abs(r["actual"] - p["exp"]) for _, r, p in played
          if p.get("usesProps") and "hist" in p]
    if len(pr) > 2:
        z = st.mean(pr) / (st.stdev(pr) / math.sqrt(len(pr)))
        out.append(_item(
            "props", "Les props des bookmakers font-elles mieux que l'historique ?",
            f"props plus proches du réel de {st.mean(pr):.2f} pt en moyenne sur {len(pr)} joueurs",
            z, len(pr), len(pr) / n_nights, "rien à changer si oui (on les utilise déjà) ; si non, revoir leur conversion"))

    # 4 bis. Quand les props dépassent nettement l'historique (+20 % ou plus), les bookmakers
    # voient-ils encore trop court ? (intuition de Romain, cas Henderson +43 % le 19/11)
    hi = [(r["actual"] - p["exp"], p) for _, r, p in played
          if p.get("usesProps") and p.get("hist", 0) > 0 and p["exp"] >= 1.2 * p["hist"]]
    if len(hi) > 2:
        d = [x for x, _ in hi]
        z = st.mean(d) / (st.stdev(d) / math.sqrt(len(d)))
        out.append(_item(
            "props_hausse", "Quand les props dépassent l'historique de 20 % ou plus, faut-il viser encore plus haut ?",
            f"ces joueurs font {st.mean(d):+.1f} pts de plus que les props ({len(d)} joueurs)", z, len(d), len(d) / n_nights,
            "(moitié appliquée depuis le 24/11 : ADJ_PROPS_SURGE) passer à l'effet plein" if z > 0
            else "retirer ADJ_PROPS_SURGE (appliqué depuis le 24/11)"))

    # 5. Grosses projections sans props (le cas Gafford, Hyland).
    big = [(r["actual"] - p["exp"], p) for _, r, p in played if not p.get("usesProps") and p.get("exp", 0) >= 25]
    if len(big) > 2:
        z = sum(x for x, _ in big) / math.sqrt(sum(p["sd"] ** 2 for _, p in big))
        out.append(_item(
            "hist25", "Les projections de 25 pts ou plus sans props sont-elles trop hautes ?",
            f"{st.mean(x for x, _ in big):+.1f} pts en moyenne sur {len(big)} joueurs", z, len(big), len(big) / n_nights,
            "rabaisser ces projections (souvent des remplaçants promus estimés sur leurs meilleurs matchs)"))

    # 5 bis. Projections sans props trop étalées (passe du 30/12) : les basses sont trop basses, les hautes trop hautes.
    # Trouvé sur le passé : pente réel contre projection 0,84 du 24/11 au 13/12 (793 joueurs), 0,62 du 14 au 20/12 (429),
    # 0,51 du 21 au 28/12 (421). Jugé en écart quadratique (on corrige une moyenne), seulement à partir du 30/12.
    nph = [(r, p) for n, r, p in played if n >= PENTE_FROM and not p.get("usesProps") and p.get("exp", 0) > 0]
    nn_h = max(1, len({b["night"] for b, _ in nights if b["night"] >= PENTE_FROM}))
    act_pe = ("remplacer la projection des joueurs sans props par PENTE_A + PENTE_B x projection (src/soirs.py), si l'erreur moyenne "
              "de ceux projetés 15 pts ou plus ne se dégrade pas non plus, à la passe du lundi")
    q_pe = "Rapprocher les projections sans props de leur moyenne les rend-il plus justes ?"
    dq = [(r["actual"] - p["exp"]) ** 2 - (r["actual"] - PENTE_A - PENTE_B * p["exp"]) ** 2 for r, p in nph]
    if len(dq) > 10 and st.stdev(dq) > 0:
        rm = lambda f: math.sqrt(st.mean((r["actual"] - f(p["exp"])) ** 2 for r, p in nph))
        out.append(_item("pente_hist", q_pe,
                         f"écart quadratique {rm(lambda e: e):.2f} -> {rm(lambda e: PENTE_A + PENTE_B * e):.2f} pts sur {len(dq)} "
                         f"joueurs depuis le {PENTE_FROM[8:]}/{PENTE_FROM[5:7]}",
                         st.mean(dq) / (st.stdev(dq) / math.sqrt(len(dq))), len(dq), len(dq) / nn_h, act_pe))
    else:
        out.append(_item("pente_hist", q_pe, "piste du 30/12 (pente 0,84 puis 0,62 puis 0,51 ; hors échantillon 9,29 -> 9,01 pts depuis "
                         f"le 21/12, 421 joueurs), jugée à partir du {PENTE_FROM[8:]}/{PENTE_FROM[5:7]} : pas encore assez de cas "
                         f"({len(dq)})", None, 0, 1, act_pe))

    # 5 ter. Fourchette des petits projetés (passe du 30/12) : sans props sous 10 pts, 47,7 % dans ±1 écart-type depuis le
    # 14/12 (329 joueurs), contre 76 % à 15 pts ou plus (274). C'est ce qui porte le verdict « fourchette ».
    pt = [(r, p) for r, p in nph if p["exp"] < 10 and p.get("sd", 0) > 0]
    act_pt = ("écart-type des joueurs sans props = racine de (8 x (1 + bonus))² + (0,5 x écart-type actuel)² (src/soirs.py), après "
              "contrôle sur les nuits depuis le 30/12, à la passe du lundi")
    q_pt = "La fourchette des joueurs sans props projetés sous 10 pts est-elle bien réglée (68 %) ?"
    if len(pt) > 10:
        frac = sum(abs(r["actual"] - p["exp"]) <= p["sd"] for r, p in pt) / len(pt)
        out.append(_item("fourchette_petits", q_pt,
                         f"{frac:.0%} dans la fourchette sur {len(pt)} joueurs depuis le {PENTE_FROM[8:]}/{PENTE_FROM[5:7]}",
                         (frac - 0.68) / math.sqrt(0.68 * 0.32 / len(pt)), len(pt), len(pt) / nn_h, act_pt))
    else:
        out.append(_item("fourchette_petits", q_pt, "piste du 30/12 (48 % depuis le 14/12, 329 joueurs), jugée à partir du "
                         f"{PENTE_FROM[8:]}/{PENTE_FROM[5:7]} : pas encore assez de cas ({len(pt)})", None, 0, 1, act_pt))

    # 6. Chance de jouer des incertains (moins de 70 %).
    unc = [r for b, _ in nights if b["night"] >= BENCH_RECAL for r in b["joueurs"] if 0 < r["pct"] < 0.7]
    if not unc:
        out.append(_item("presence", "La chance de jouer des incertains est-elle juste ?",
                         "règle des fins de banc revue le 24/11 : pas encore de soir joué avec la nouvelle règle", None, 0, 1,
                         "réajuster BENCH_PCT_A et BENCH_PCT_B"))
    if unc:
        exp_ = sum(r["pct"] for r in unc)
        obs = sum(bool(r["played"]) for r in unc)
        z = (obs - exp_) / math.sqrt(sum(r["pct"] * (1 - r["pct"]) for r in unc))
        out.append(_item(
            "presence", "La chance de jouer des incertains est-elle juste ?",
            f"{exp_ / len(unc):.0%} prévu, {obs / len(unc):.0%} ont joué ({len(unc)} joueurs)", z, len(unc),
            len(unc) / n_nights, "réajuster BENCH_PCT_A et BENCH_PCT_B (testé le 30/12 : pas confirmé hors échantillon, voir l'échéancier)"))

    # 7. Rythme (matchs rapides contre lents, toutes nuits) : chantier fermé le 14/12, verdict retiré le 21/12 (il
    # mélangeait les nuits d'avant le retrait d'ADJ_LOW_TOTAL). Remplacé par « lent_banc » ci-dessous.
    # 7 bis. Remplaçants sans props des matchs lents (passe du lundi 21/12). Trouvé sur le passé : du 14 au 19/12,
    # +0,96 écart-type et +2,4 min (76 joueurs) contre +0,16 pour les autres remplaçants sans props (219) ; du 24/11
    # au 13/12, +0,09 (161) contre +0,00 (476). Jugé seulement sur les nuits à partir du 21/12.
    lb = [(r, p) for n, r, p in played if n >= LENTBANC_FROM and not p.get("usesProps") and p.get("sd")
          and p.get("role") == "remplaçant" and "pace" in p]
    slow = [(r["actual"] - p["exp"]) / p["sd"] for r, p in lb if p["pace"] < 0.97]
    rest = [(r["actual"] - p["exp"]) / p["sd"] for r, p in lb if p["pace"] >= 0.97]
    act_lb = ("ajouter aux minutes des remplaçants sans props des matchs lents (rythme < 0,97) l'écart de minutes mesuré, "
              "après test hors échantillon (apprendre avant le 21/12, vérifier depuis), à la passe du lundi")
    if len(slow) > 10 and len(rest) > 10:
        z = (st.mean(slow) - st.mean(rest)) / math.sqrt(1 / len(slow) + 1 / len(rest))
        dm = [r["min"] - p["estMin"] for r, p in lb if p["pace"] < 0.97 and r.get("min") is not None and p.get("estMin")]
        nn = len({n for n, _, _ in played if n >= LENTBANC_FROM})
        out.append(_item(
            "lent_banc", "Les remplaçants sans props des matchs lents font-ils mieux que prévu ?",
            f"écart réduit {st.mean(slow):+.2f} en match lent ({len(slow)} joueurs, {st.mean(dm) if dm else 0:+.1f} min) contre "
            f"{st.mean(rest):+.2f} pour les autres remplaçants sans props ({len(rest)}) depuis le "
            f"{LENTBANC_FROM[8:]}/{LENTBANC_FROM[5:7]}", z, len(slow), len(slow) / max(1, nn),
            "rien à coder : ajouter des minutes a été testé le 30/12 et dégrade l'erreur moyenne hors échantillon (voir CONNAISSANCES.md)"))
    else:
        out.append(_item("lent_banc", "Les remplaçants sans props des matchs lents font-ils mieux que prévu ?",
                         "piste du 21/12 (+0,96 écart-type et +2,4 min du 14 au 19/12, 76 joueurs, contre +0,16 pour les "
                         f"autres remplaçants sans props), jugée sur les nuits à partir du {LENTBANC_FROM[8:]}/{LENTBANC_FROM[5:7]} : "
                         f"pas encore assez de joueurs ({len(slow)})", None, 0, 1, act_lb))

    # 7 ter. Joueurs sans props retenus dans les équipes proposées (passe du lundi 21/12). Trouvé sur le passé
    # (diag_equipes.py) : -6,9 pts contre leur projection (75 cas, z -3,6) ; jugé seulement à partir du 21/12.
    ch = []
    for b, j in nights:
        if b["night"] < CHOIX_FROM:
            continue
        teams = (j.get("teams") or {}).get("list") or []
        if not teams:
            continue
        slugs = {s for t in teams for s in t["slugs"]}  # joueurs choisis dans au moins une équipe proposée
        nxt = (date.fromisoformat(b["night"]) + timedelta(days=1)).isoformat()
        jn = jall.get(nxt)
        rows_n = {r["slug"]: r for r in b["joueurs"]}
        bn = next((bb for bb, _ in nights if bb["night"] == nxt), None)
        rows_x = {r["slug"]: r for r in bn["joueurs"]} if bn else {}
        for s in slugs:
            r, p = rows_n.get(s), j["players"].get(s, {})
            if not r and jn:
                r, p = rows_x.get(s), jn["players"].get(s, {})
            if r and r["played"] and r.get("actual") is not None and "exp" in p and not p.get("usesProps") and p.get("sd"):
                ch.append((r["actual"] - p["exp"], p["sd"]))
    act_ch = ("dans le choix des équipes, rabaisser les projections sans props de l'écart mesuré (en plus de TEAM_SHRINK), "
              "après test hors échantillon (apprendre avant le 21/12, vérifier depuis), à la passe du lundi")
    if len(ch) > 5:
        z = sum(d for d, _ in ch) / math.sqrt(sum(s * s for _, s in ch))
        out.append(_item(
            "choix_sans_props", "Les joueurs sans props retenus dans les équipes proposées font-ils moins que leur projection ?",
            f"{st.mean(d for d, _ in ch):+.1f} pts par joueur ({len(ch)} cas) depuis le {CHOIX_FROM[8:]}/{CHOIX_FROM[5:7]}",
            z, len(ch), len(ch) / max(1, len({b['night'] for b, _ in nights if b['night'] >= CHOIX_FROM})), act_ch))
    else:
        out.append(_item("choix_sans_props", "Les joueurs sans props retenus dans les équipes proposées font-ils moins que leur projection ?",
                         "piste du 21/12 (-6,9 pts, 75 cas sur toutes les nuits, z -3,6, diag_equipes.py), jugée sur les nuits "
                         f"à partir du {CHOIX_FROM[8:]}/{CHOIX_FROM[5:7]} : pas encore assez de cas ({len(ch)})", None, 0, 1, act_ch))

    # 8. Tag explosif : verdict clos le 05/12 (12 % des tagués à +12 pts contre 15 % des autres, z -0,87),
    # tag retiré de la page. Voir CONNAISSANCES.md.

    # 10. Nous contre la projection officielle Sorare (enregistrée depuis le 18/11).
    vs = [(r, p) for _, r, p in played if p.get("sorare") is not None]
    if len(vs) > 2:
        dd = [abs(r["actual"] - p["sorare"] * (1 + p["bonus"])) - abs(r["actual"] - p["exp"]) for r, p in vs]
        z = st.mean(dd) / (st.stdev(dd) / math.sqrt(len(dd))) if st.stdev(dd) > 0 else None
        out.append(_item(
            "sorare", "Faisons-nous mieux que la projection officielle de Sorare ?",
            f"nous plus proches du réel de {st.mean(dd):+.2f} pt en moyenne ({sum(d > 0 for d in dd)} joueurs sur {len(dd)})",
            z, len(dd), len(dd) / max(1, len({n for n, _, p in played if p.get('sorare') is not None})),
            "on fait mieux : rien à changer" if (z or 0) > 0 else "Sorare fait mieux : chercher pourquoi et s'en servir comme repère"))
    else:
        out.append(_item("sorare", "Faisons-nous mieux que la projection officielle de Sorare ?",
                         "projection Sorare enregistrée depuis le 18/11 : premier bilan demain", None, 0, 1, ""))

    # 10 bis. Mélange 75 % notre projection, 25 % projection Sorare (piste du 23/12). Une projection Sorare
    # absente ou à 0 (vu pour des joueurs qui jouent) est ignorée.
    mx = []
    for n, r, p in played:
        if n >= MIX_FROM and p.get("sorare") and p.get("exp"):
            mix = 0.75 * p["exp"] + 0.25 * p["sorare"] * (1 + p["bonus"])
            mx.append(abs(r["actual"] - p["exp"]) - abs(r["actual"] - mix))
    act_mx = ("mélanger 25 % de projection Sorare aux projections des joueurs sans props (là où le gain se voit), après test "
              "hors échantillon, à la passe du lundi")
    if len(mx) > 5 and st.stdev(mx) > 0:
        out.append(_item("melange_sorare", "Mélanger 25 % de projection Sorare à la nôtre la rend-elle plus juste ?",
                         f"erreur réduite de {st.mean(mx):+.2f} pt par joueur ({len(mx)} joueurs) depuis le {MIX_FROM[8:]}/{MIX_FROM[5:7]}",
                         st.mean(mx) / (st.stdev(mx) / math.sqrt(len(mx))), len(mx),
                         len(mx) / max(1, len({b["night"] for b, _ in nights if b["night"] >= MIX_FROM})), act_mx))
    else:
        out.append(_item("melange_sorare", "Mélanger 25 % de projection Sorare à la nôtre la rend-elle plus juste ?",
                         f"piste du 23/12, jugée à partir du {MIX_FROM[8:]}/{MIX_FROM[5:7]} : pas encore assez de cas ({len(mx)})",
                         None, 0, 1, act_mx))

    # 10 bis b. Le même mélange, jugé sur les seuls joueurs sans props, ceux que l'action vise (passe du 30/12). Sur le passé
    # depuis le 23/12 : 0,27 pt (286 joueurs, z 3,1) sans props, -0,01 (514) avec : le verdict d'ensemble dilue l'effet.
    mh = [abs(r["actual"] - p["exp"]) - abs(r["actual"] - 0.75 * p["exp"] - 0.25 * p["sorare"] * (1 + p["bonus"]))
          for r, p in nph if p.get("sorare")]
    act_mh = ("mélanger 25 % de projection Sorare aux joueurs sans props, à la passe du lundi ; si « pente_hist » conclut aussi, "
              "appliquer d'abord la pente et n'ajouter le mélange que s'il réduit encore l'écart quadratique")
    q_mh = "Pour les seuls joueurs sans props, mélanger 25 % de projection Sorare aide-t-il ?"
    if len(mh) > 10 and st.stdev(mh) > 0:
        out.append(_item("melange_hist", q_mh, f"erreur réduite de {st.mean(mh):+.2f} pt par joueur ({len(mh)} joueurs) depuis le "
                         f"{PENTE_FROM[8:]}/{PENTE_FROM[5:7]}", st.mean(mh) / (st.stdev(mh) / math.sqrt(len(mh))), len(mh),
                         len(mh) / nn_h, act_mh))
    else:
        out.append(_item("melange_hist", q_mh, "piste du 30/12 (0,27 pt depuis le 23/12, 286 joueurs, z 3,1), jugée à partir du "
                         f"{PENTE_FROM[8:]}/{PENTE_FROM[5:7]} : pas encore assez de cas ({len(mh)})", None, 0, 1, act_mh))

    # 10 ter. Joueurs à 4,5 ou 5 étoiles projetés 20 pts ou plus : au-dessus de leur projection ? (piste du 23/12)
    s45 = [(r["actual"] - p["exp"]) / (1 + p["bonus"]) for n, r, p in played
           if n >= MIX_FROM and p.get("stars", 0) >= 4.5 and p.get("exp", 0) >= 20]
    act_45 = ("relever leur projection de la moitié de l'écart mesuré, après test hors échantillon, à la passe du lundi")
    if len(s45) > 5 and st.stdev(s45) > 0:
        out.append(_item("stars_45", "Les joueurs à 4,5 et 5 étoiles font-ils mieux que leur projection ?",
                         f"{st.mean(s45):+.1f} pts par joueur ({len(s45)} cas) depuis le {MIX_FROM[8:]}/{MIX_FROM[5:7]}",
                         st.mean(s45) / (st.stdev(s45) / math.sqrt(len(s45))), len(s45),
                         len(s45) / max(1, len({b["night"] for b, _ in nights if b["night"] >= MIX_FROM})), act_45))
    else:
        out.append(_item("stars_45", "Les joueurs à 4,5 et 5 étoiles font-ils mieux que leur projection ?",
                         f"piste du 23/12, jugée à partir du {MIX_FROM[8:]}/{MIX_FROM[5:7]} : pas encore assez de cas ({len(s45)})",
                         None, 0, 1, act_45))

    # 11 et 12. Pistes de l'analyse du 24/11 (« qu'est-ce qui annonce une explosion ? ») : matchs à petit
    # total et équipes très outsiders. Écart au projeté, en écarts-types, contre tous les autres joueurs.
    jg = {b["night"]: (j.get("games") or {}) for b, j in nights}
    def ctx(n, p):
        g = jg.get(n, {}).get((p.get("game") or "").split(":")[0], {})
        line = g.get("odds") or g.get("est") or {}
        sh = line.get("spread_home")
        home = (p.get("game") or "@").split(":")[0].split("@")[-1] == p.get("team")
        return line.get("total"), (None if sh is None else (sh if home else -sh))
    # Trouvées en fouillant 26 critères sur les nuits du 12 au 23/11 : jugées seulement sur les nuits suivantes,
    # qui n'ont pas servi à les trouver (sinon un z de 2,5 peut sortir par hasard).
    zz = [((r["actual"] - p["exp"]) / p["sd"], ctx(n, p)) for n, r, p in played if p.get("sd") and n >= "2026-11-24"]
    allz = [z_ for z_, _ in zz]
    for key, question, f, act in (
            # petit_total clos le 05/12 : effet inversé (z +3,04), ADJ_LOW_TOTAL retiré. Voir CONNAISSANCES.md.
            ("outsider", "Les joueurs d'une équipe outsider de 8 pts ou plus font-ils mieux que prévu ?",
             lambda c: c[1] is not None and c[1] >= 8, "(moitié appliquée depuis le 24/11 : ADJ_UNDERDOG) si l'écart reste positif, passer à l'effet plein ; s'il s'inverse, retirer"),):
        g = [z_ for z_, c in zz if f(c)]
        o = [z_ for z_, c in zz if not f(c)]
        if len(g) <= 10 or len(o) <= 10:
            out.append(_item(key, question, "piste du 24/11 (sur les nuits passées : petit total -0,9 pt, z -2,6 ; outsider +1,8 pt, z +2,3), "
                             "à confirmer sur les nuits suivantes", None, 0, 1, act))
        else:
            z = (st.mean(g) - st.mean(o)) / math.sqrt(st.pvariance(allz) * (1 / len(g) + 1 / len(o)))
            out.append(_item(key, question, f"écart moyen {st.mean(g):+.2f} écart-type contre {st.mean(o):+.2f} pour les autres ({len(g)} joueurs)",
                             z, len(g), len(g) / n_nights, act))

    # 9. Nos estimations de match (sans cotes) contre les vraies cotes, sur l'écart final.
    gl = [x for b, _ in nights if b["night"] >= MATCH_RECAL for x in (b.get("matchs") or {}).get("lignes", [])
          if x.get("est") and x.get("odds") and x.get("real_spread") is not None]
    if len(gl) <= 2:
        out.append(_item("matchs_total", "Notre total de points d'un match vaut-il celui des bookmakers ?",
                         "estimations de match rapprochées de la moyenne de la ligue le 30/11 (SHRINK_GAMES 6 -> 12 ; "
                         "avant : +1,2 pt d'erreur de plus que les cotes, 81 matchs, z 3,06) : pas encore assez de matchs",
                         None, 0, 1, "rapprocher encore nos totaux de la moyenne de la ligue (SHRINK_GAMES)"))
    if len(gl) > 2:
        per = len(gl) / max(1, len({b['night'] for b, _ in nights if (b.get('matchs') or {}).get('lignes')}))
        win = lambda sp, real: (sp < 0) == (real < 0)
        w_est = sum(win(x["est"]["spread_home"], x["real_spread"]) for x in gl)
        w_odd = sum(win(x["odds"]["spread_home"], x["real_spread"]) for x in gl)
        dd = [abs(x["est"]["spread_home"] - x["real_spread"]) - abs(x["odds"]["spread_home"] - x["real_spread"]) for x in gl]
        z = st.mean(dd) / (st.stdev(dd) / math.sqrt(len(dd)))
        out.append(_item(
            "matchs", "Nos estimations de match font-elles aussi bien que les bookmakers ?",
            f"sur l'écart final, {st.mean(dd):+.1f} pt d'erreur en plus que les cotes ({len(dd)} matchs) ; "
            f"vainqueur trouvé {w_est / len(gl):.0%} des fois, contre {w_odd / len(gl):.0%} pour les cotes",
            z, len(dd), per,
            "si nettement moins bien : se méfier des soirs sans cotes (baisser leurs chances affichées)"))
        dt = [abs(x["est"]["total"] - x["real_total"]) - abs(x["odds"]["total"] - x["real_total"]) for x in gl]
        zt = st.mean(dt) / (st.stdev(dt) / math.sqrt(len(dt)))
        out.append(_item(
            "matchs_total", "Notre total de points d'un match vaut-il celui des bookmakers ?",
            f"{st.mean(dt):+.1f} pt d'erreur en plus que les cotes ({len(dt)} matchs ; notre estimation date de la veille, "
            f"les cotes du coup d'envoi)", zt, len(dt), per,
            "rapprocher nos totaux de la moyenne de la ligue (SHRINK_GAMES plus grand dans team_ratings.py)" if zt > 0
            else "rien à changer"))

    # 11. Report de minutes : un titulaire (24 min ou plus d'habitude) absent ce soir alors qu'il jouait
    # au match d'avant. Ses coéquipiers projetés sur l'historique (sans props) font-ils mieux que prévu ?
    fresh = _fresh_absences(nights)
    if len(fresh) > 2:
        d = [x for x in fresh]
        z = st.mean(d) / (st.stdev(d) / math.sqrt(len(d)))
        out.append(_item(
            "report", "Quand un titulaire vient de se blesser, ses coéquipiers sans props font-ils mieux que prévu ?",
            f"{st.mean(d):+.1f} pts au-dessus de leur projection ({len(d)} joueurs, absences suivies depuis le 18/11)",
            z, len(d), len(d) / max(1, len({b['night'] for b, j in nights if j.get('absences')})),
            "rien à coder : ajouter des minutes à ces joueurs a été testé le 24/12 et dégrade l'erreur moyenne hors échantillon (voir CONNAISSANCES.md)"
            if z > 0 else "rien à faire : l'historique récent suffit"))
    # Banc d'essai face aux paris : affiché seulement une fois concluant (python src/verdicts.py --paris pour tout voir).
    out += [it for it in compute_paris(nights) if it["verdict"] == "on peut conclure"]
    return out


# ---------- Banc d'essai face aux paris (side project, décidé le 23/11) ----------
# Paris fictifs, 1 unité par pari, règles figées le 23/11 : ne pas les retoucher en cours de route.
# Cotes stockées dans le journal à partir du 24/11 (dernier passage avant chaque match). Point prévu vers le 23/12.
SIGMA_MARGIN = 12.0  # même valeur que model.SIGMA_MARGIN : écart final autour du spread
VALUE_EDGE = 0.03    # on ne parie que si notre proba x cote décimale dépasse 1,03
PROP_GAP = 0.15      # props : seulement si notre historique s'écarte de la ligne d'au moins 15 % (et 1 unité)


def _dec(american):
    a = 100.0 if str(american).upper() == "EVEN" else float(american)
    return 1 + (a / 100 if a > 0 else 100 / -a)


def _implied(american):
    return 1 / _dec(american)


def compute_paris(nights=None):
    from statistics import NormalDist
    nights = nights if nights is not None else _load()
    out = []

    # Vainqueur : notre proba (estimation de la veille, sans cotes) contre celle de la cote Pinnacle.
    rows = []
    for b, _ in nights:
        for x in (b.get("matchs") or {}).get("lignes", []):
            o, e = x.get("odds") or {}, x.get("est") or {}
            if o.get("ml_home") is None or e.get("spread_home") is None or x.get("real_spread") in (None, 0):
                continue
            ih, ia = _implied(o["ml_home"]), _implied(o["ml_away"])
            rows.append((b["night"], NormalDist().cdf(-e["spread_home"] / SIGMA_MARGIN), ih / (ih + ia),
                         x["real_spread"] < 0, o["ml_home"], o["ml_away"]))
    if len(rows) > 2:
        d = [(pm - y) ** 2 - (po - y) ** 2 for _, po, pm, y, _, _ in rows]
        sd = st.stdev(d)
        z = st.mean(d) / (sd / math.sqrt(len(d))) if sd > 0 else None
        bets = []
        for _, po, _, y, mh, ma in rows:
            if po * _dec(mh) > 1 + VALUE_EDGE:
                bets.append(_dec(mh) - 1 if y else -1)
            elif (1 - po) * _dec(ma) > 1 + VALUE_EDGE:
                bets.append(_dec(ma) - 1 if not y else -1)
        b_our = st.mean((po - y) ** 2 for _, po, _, y, _, _ in rows)
        b_mkt = st.mean((pm - y) ** 2 for _, _, pm, y, _, _ in rows)
        roi = f", {sum(bets):+.1f} unités ({sum(bets) / len(bets):+.0%} par pari)" if bets else ""
        out.append(_item(
            "paris_vainqueur", "Notre probabilité de victoire bat-elle celle de la cote Pinnacle ?",
            f"erreur de probabilité (Brier, plus bas = mieux) : nous {b_our:.3f}, cote {b_mkt:.3f} sur {len(rows)} matchs ; "
            f"paris fictifs quand on voit {VALUE_EDGE:.0%} de valeur : {len(bets)} paris{roi}",
            z, len(rows), len(rows) / max(1, len({n for n, *_ in rows})),
            "nous faisons mieux que la cote : la question des paris sur le vainqueur se pose" if (z or 0) > 0
            else "la cote fait mieux : se fier aux cotes, pas de pari"))
    else:
        out.append(_item("paris_vainqueur", "Notre probabilité de victoire bat-elle celle de la cote Pinnacle ?",
                         "cotes de victoire stockées depuis le 24/11 : pas encore de match joué", None, 0, 1, ""))

    # Props : quand notre historique (ajusté rythme et blowout) s'écarte nettement de la ligne,
    # le côté qu'il désigne passe-t-il plus souvent que ne le dit la cote (marge retirée) ?
    hits, exp_, var, profit, n = 0, 0.0, 0.0, 0.0, 0
    nights_with = set()
    for b, j in nights:
        rows_b = {r["slug"]: r for r in b["joueurs"]}
        for slug, p in j["players"].items():
            r = rows_b.get(slug)
            if not p.get("lines") or not r or not r.get("played") or not r.get("min") or not r.get("stats"):
                continue
            for k, ls in p["lines"].items():
                hist, actual = (p.get("histComps") or {}).get(k), r["stats"].get(k)
                if hist is None or actual is None or not ls:
                    continue
                h, po, over, under = min(ls, key=lambda l: abs(l[1] - 0.5))  # ligne principale
                if abs(hist - h) < max(PROP_GAP * h, 1.0) or actual == h:
                    continue
                is_over = hist > h
                ps = po if is_over else 1 - po
                win = actual > h if is_over else actual < h
                hits += win
                exp_ += ps
                var += ps * (1 - ps)
                profit += _dec(over if is_over else under) - 1 if win else -1
                n += 1
                nights_with.add(b["night"])
    if n > 2:
        z = (hits - exp_) / math.sqrt(var)
        out.append(_item(
            "paris_props", "Quand notre historique s'écarte nettement des props, a-t-il raison contre la cote ?",
            f"côté désigné par l'historique gagnant {hits / n:.0%} des fois, la cote en promettait {exp_ / n:.0%} "
            f"({n} lignes, écart de {PROP_GAP:.0%} ou plus) ; paris fictifs : {profit:+.1f} unités ({profit / n:+.0%} par pari)",
            z, n, n / max(1, len(nights_with)),
            "l'historique voit quelque chose que la cote rate : s'en servir pour corriger les props dans Sorare, "
            "et la question des paris sur les props se pose" if z > 0
            else "la cote a raison : coller aux props, ne pas parier contre"))
    else:
        out.append(_item("paris_props", "Quand notre historique s'écarte nettement des props, a-t-il raison contre la cote ?",
                         "prix des props stockés depuis le 24/11 : pas encore de match joué", None, 0, 1, ""))
    return out


def _fresh_absences(nights):
    """Écarts réel - projection des joueurs sans props dont un titulaire vient de se déclarer absent."""
    usual, absn, played = {}, {}, set()
    for b, j in nights:
        for p in j["players"].values():
            usual[p["name"]] = max(usual.get(p["name"], 0), p.get("estMin", 0))
        played |= {(b["night"], r["name"]) for r in b["joueurs"] if r["played"]}
        if not j.get("absences"):
            continue
        for k in j.get("games") or {}:
            for t in k.split("@"):
                absn[(t, b["night"])] = set(j["absences"].get(t, []))
    by_team = {}
    for t, n in sorted(absn, key=lambda x: x[1]):
        by_team.setdefault(t, []).append(n)
    out = []
    for b, j in nights:
        n = b["night"]
        rows = {r["slug"]: r for r in b["joueurs"]}
        for t, ns in by_team.items():
            if n not in ns or ns.index(n) == 0:
                continue
            before = absn[(t, ns[ns.index(n) - 1])]
            new_out = {x for x in absn[(t, n)] - before if usual.get(x, 0) >= 24}
            back = {x for x in before - absn[(t, n)] if usual.get(x, 0) >= 24 and (n, x) in played}
            if not new_out or back:
                continue
            for s, p in j["players"].items():
                r = rows.get(s)
                if p["team"] == t and r and r["played"] and not p.get("usesProps") and p["pct"] > 0:
                    out.append(r["actual"] - p["exp"])
    return out


# Chantiers décidés ou proposés, hors statistiques, pour ne pas les perdre de vue.
# Échéancier (règles dans METHODE.md). Une échéance est due quand sa date est passée OU quand le verdict
# nommé atteint « on peut conclure ». Le jour venu, la routine du matin fait l'analyse décrite, écrit le
# résultat dans CONNAISSANCES.md, puis retire l'échéance d'ici ou la redate. Une correction du modèle qui
# en découle attend la passe du lundi (sauf bug).
ECHEANCES = [
    {"date": None, "verdict": "hist25", "sujet": "Projections de 25 pts ou plus sans props trop hautes",
     "contexte": "passe du lundi 14/12 : verdict hist25 à z -2,36 (-4,6 pts, 70 joueurs) ; parmi les joueurs choisis dans les équipes, "
                 "ceux sans props font -6,5 pts contre leur projection (59 cas, z -3,1, diag_equipes.py), ceux avec props -0,4 (455). "
                 "C'est là qu'est le reste du trou des équipes (verdict equipes conclu, z -2,99) ; renforcer TEAM_SHRINK n'aide pas hors échantillon",
     "analyse": "rabaisser les projections de 25 pts ou plus sans props (action écrite du verdict) : mesurer le facteur sur les nuits "
                "anciennes, le vérifier sur les récentes, appliquer à la passe du lundi suivante si le test ne dégrade pas"},
    {"date": None, "verdict": "sans_props", "sujet": "Biais des joueurs sans props non promus",
     "contexte": "passe du lundi 14/12 : -2,2 pts et -1,8 min par joueur du 03 au 12/12 (284 joueurs, 9 nuits sur 9), "
                 "contre +0,2 pt avant ; titulaires -1,0 min, milieux -1,1, remplaçants -0,8. Pèse sur les équipes et sur hist25. "
                 "Passe du lundi 21/12 : sens inversé depuis le 14/12, +1,0 pt et +0,8 min (345 joueurs, z +1,85), porté par les "
                 "remplaçants des matchs lents (verdict lent_banc). Appris avant le 14/12, l'écart de minutes aurait le mauvais signe",
     "analyse": "mesurer l'écart de minutes sur les nuits avant le 14/12, le vérifier sur les nuits depuis ; s'il améliore "
                "l'erreur moyenne, le retirer aux minutes des joueurs sans props non promus à la passe du lundi"},
    {"date": "2027-01-11", "verdict": "pente_hist", "sujet": "Projections sans props trop étalées",
     "contexte": "passe du 30/12 : pente réel contre projection 0,84 (24/11 au 13/12), 0,62 (14 au 20/12), 0,51 (21 au 28/12). Sous 8 pts, "
                 "+4,1 pts depuis le 14/12 (207 joueurs) ; à 20 pts ou plus, trop haut. Hors échantillon, appris avant le 21/12 : écart "
                 "quadratique 9,29 -> 9,01 (421 joueurs, z 4,6). Le recalage global refusé le 23/11 portait sur tous les joueurs et 5 "
                 "nuits ; ici, sans props seulement et données nouvelles. Recoupe hist25 et choix_sans_props",
     "analyse": "si tranché : appliquer PENTE_A et PENTE_B aux projections sans props dans soirs.py si les 15 pts ou plus ne se dégradent "
                "pas, puis faire repartir hist25, choix_sans_props, sans_props et fourchette ; le 11/01 sans conclusion, clore"},
    {"date": "2027-01-11", "verdict": "melange_hist", "sujet": "Mélange Sorare, joueurs sans props seulement",
     "contexte": "passe du 30/12 : depuis le 23/12, erreur réduite de 0,27 pt sans props (286, z 3,1), rien avec props (-0,01, 514)",
     "analyse": "si tranché : traiter après pente_hist ; n'ajouter le mélange que s'il réduit encore l'écart quadratique une fois la "
                "pente appliquée ; le 11/01 sans conclusion, clore"},
    {"date": "2027-01-11", "verdict": "fourchette_petits", "sujet": "Fourchette des joueurs sans props projetés sous 10 pts",
     "contexte": "passe du 30/12 : 48 % dans ±1 écart-type depuis le 14/12 (329), contre 76 % à 15 pts ou plus (274). Élargir tout le monde "
                 "(SD_WIDEN_HIST 1,5) remet l'ensemble à 68 % mais dégrade les 15 pts ou plus, ceux qui entrent dans les équipes",
     "analyse": "si tranché : appliquer la formule écrite dans le verdict si elle améliore aussi les 15 pts ou plus ; si pente_hist est "
                "appliqué, la revérifier avec les projections corrigées ; le 11/01 sans conclusion, clore"},
    {"date": "2027-01-04", "verdict": None, "sujet": "Report de minutes après une blessure : second test",
     "contexte": "chantier fermé le 24/12, rouvert le 30/12 sur données nouvelles : +3,8 pts depuis le 21/12 (95 joueurs, z 3,8), verdict à "
                 "z 3,56 (398). Appris avant le 21/12 (+2,0 min) : erreur moyenne 7,91 -> 7,88, écart quadratique 10,28 -> 9,91, mais "
                 "la coupure du 14/12 disait l'inverse",
     "analyse": "ajouter 2,0 min (figé) aux joueurs sans props non promus de _fresh_absences sur les nuits depuis le 30/12 : si l'erreur "
                "moyenne ne se dégrade pas et si l'écart quadratique baisse, appliquer à cette passe ; sinon refermer"},
    {"date": "2027-01-04", "verdict": None, "sujet": "Chance de jouer des fins de banc",
     "contexte": "verdict presence conclu (z 2,89) mais porté par les nuits depuis le 14/12 : 57 % ont joué pour 46 % prévus (503 cas à "
                 "moins de 70 %), contre 46 % pour 48 % avant (485). Appris sur toutes les nuits d'avant le 21/12, le réglage n'aide pas "
                 "(z -0,2) ; appris sur le 14 au 20/12 seul, il aide (z 2,0)",
     "analyse": "tester sur les nuits depuis le 30/12 le réglage figé 0,354 + 0,52 x taux d'apparition (appris du 14 au 20/12) contre "
                "0,13 + 0,86 : l'appliquer si l'erreur de probabilité baisse, sinon garder et clore"},
    {"date": "2027-01-04", "verdict": "choix_sans_props", "sujet": "Joueurs sans props retenus dans les équipes",
     "contexte": "passe du lundi 21/12 : -6,7 pts contre leur projection sur toutes les nuits (71 cas, z -3,4) ; du 14 au 19/12, "
                 "après la piste du 14/12, -8,1 pts (9 cas). Recoupe hist25 et le trou des équipes",
     "analyse": "si tranché : mesurer sur les nuits avant le 21/12 le rabais qui annule l'écart des sans props choisis, le "
                "vérifier depuis (erreur des équipes proposées), l'appliquer à la passe du lundi ; le 04/01 sans conclusion, clore"},
    {"date": "2027-01-11", "verdict": "melange_sorare", "sujet": "Mélange de 25 % de projection Sorare",
     "contexte": "rejeu du 23/12 : sur les nuits du 24/11 au 22/12, erreur réduite de 0,09 pt par joueur (3 241 joueurs, z 4,6) ; "
                 "sur toutes les nuits, 0,19 sans props (z 5,1), 0,03 avec (z 1,5). Pas de gain net visible sur les équipes",
     "analyse": "si tranché : régler le poids sur les nuits avant le 23/12, le vérifier depuis, l'appliquer aux joueurs sans props à la "
                "passe du lundi ; le 11/01 sans conclusion, clore"},
    {"date": "2027-02-01", "verdict": "stars_45", "sujet": "Joueurs à 4,5 et 5 étoiles",
     "contexte": "rejeu du 23/12 : +3,5 pts au-dessus de leur projection (97 cas, z 2,7), même sens dans les deux moitiés du set. "
                 "Trouvé en fouillant une vingtaine de familles : rien d'établi",
     "analyse": "si tranché : relever leur projection de la moitié de l'écart après test hors échantillon ; le 01/02 sans conclusion, clore"},
]


def _due(e, today, concluded):
    return (e["date"] is not None and e["date"] <= today) or (e["verdict"] in concluded)


def echeances(items=None, today=None):
    """Échéances dues aujourd'hui (date passée ou verdict tranché), puis les autres."""
    today = today or date.today().isoformat()
    concluded = {it["key"] for it in (items or []) if it["verdict"] == "on peut conclure"}
    due = [e for e in ECHEANCES if _due(e, today, concluded)]
    return due, [e for e in ECHEANCES if e not in due]


def _label(e):
    quand = []
    if e["date"]:
        quand.append(f"le {e['date'][8:]}/{e['date'][5:7]}")
    if e["verdict"]:
        quand.append(f"dès que le verdict « {e['verdict']} » est tranché")
    return f"{e['sujet']} ({' ou '.join(quand)}) : {e['analyse']}"


A_FAIRE = [_label(e) for e in ECHEANCES]  # lu par build_page.py
# Chantiers fermés, pour ne pas les rouvrir sans nouvelles données :
# - 30/12, queue basse après DISP_HIST bas 1,4 : 10 % sous le 10e centile depuis le 14/12 (717 joueurs), pour 10 % attendus. Gardé.
# - 30/12, remplaçants sans props des matchs lents : effet conclu (z 3,01, 85 joueurs, +2,2 min ; z 2,3 en regroupant par match), mais
#   ajouter les minutes apprises avant le 21/12 (+0,8) dégrade l'erreur moyenne depuis : 7,50 -> 7,56 (z -0,9) ; écart quadratique
#   9,70 -> 9,63 (z 1,2). Non codé, échéance close.
# - 30/12, SD_WIDEN_HIST 1,4 -> 1,5 (verdict fourchette, z -2,63) : écarté, dégrade les joueurs à 15 pts ou plus (z -4,3). Voir
#   « fourchette_petits ».
# - 30/12, TEAM_SHRINK et LATE_NEWS_OUT (verdict equipes, z -2,99) : 8 forfaits sur 281 joueurs du lendemain choisis depuis le 23/11
#   (2,8 %, pour 3 % réglés) ; la pente trop faible vient des sans props (0,43 depuis le 14/12), pas des props (0,88). Gardés.
# - 24/12, report de minutes après une blessure : effet conclu (z 2,61, +1,5 pt et +1,6 min, 338 joueurs), mais la correction
#   écrite (ajouter des minutes) dégrade l'erreur moyenne hors échantillon : +1,8 min appris avant le 01/12, 7,42 -> 7,74 depuis
#   (211 joueurs non promus, z -3,3) ; écart quadratique 9,99 -> 9,94 (z 0,5). La moyenne est tirée par quelques grosses
#   soirées, la médiane est à -0,7 pt. Non codé, échéance close ; le verdict reste suivi. Détail dans CONNAISSANCES.md.
# - 23/12, banc d'essai paris : aucun avantage visible. Vainqueur z 0,15 (176 matchs), props z 0,46 (1 399 lignes, -72,9 unités).
#   Échéance close ; compute_paris continue et n'apparaît dans les verdicts que s'il devient concluant.
# - 14/12, rythme : depuis le 05/12 (sans la baisse petit total), joueurs sans props des matchs rapides -0,12 écart-type
#   (79) contre -0,27 pour les lents (80), z +0,85 ; tous joueurs z +0,39. L'écart du 24/11 au 04/12 (z -3,86) a disparu
#   avec le retrait d'ADJ_LOW_TOTAL. pace_slope gardé, échéance close.
# - 14/12, fourchette des joueurs avec props : 65,5 % dans ±1 écart-type depuis le 30/11 (742 joueurs, z -1,62), 68,2 %
#   depuis le 07/12 (333). Sous le seuil de 2,5 : SD_WIDEN_PROPS 0,97 gardé (Romain avait dit non à 1,05 le 09/12).
# - 14/12, outsider (z 0,63, 295 joueurs) et élan des props (z 1,54, 75 joueurs) : écarts trop petits pour être tranchés
#   d'ici le 6 janvier. ADJ_UNDERDOG 1,04 et ADJ_PROPS_SURGE 1,07 gardés, plus d'échéance ; les verdicts restent suivis.
# - 14/12, équipes : renforcer TEAM_SHRINK (action écrite) n'est pas confirmé hors échantillon. Pente réel contre
#   projection au sein d'un niveau d'étoiles 0,865 avant le 07/12 (2 665 joueurs), 0,944 depuis (512) ; erreur moyenne
#   depuis le 07/12 7,668 sans rétrécissement, 7,679 à 0,87. TEAM_SHRINK gardé. Glissement -3 pts par soir depuis le 30/11.
# - 21/12, back-to-back des joueurs sans props (piste du 07/12, +0,45 écart-type contre +0,03 sur le passé) : sur les nuits
#   nouvelles du 14 au 19/12, +0,26 écart-type (46 joueurs) contre +0,29 pour les autres (313). Ne tient pas, non suivi.
# - 21/12, verdict « rythme » (toutes nuits, z -4,21) retiré : il mélangeait les nuits d'avant le retrait d'ADJ_LOW_TOTAL.
#   L'écart lents contre rapides est revenu du 14 au 19/12 (z -5,53, 162 joueurs sans props), mais il passe par les minutes
#   des remplaçants : suivi par « lent_banc », pas par pace_slope (gardé).
# - 23/11, titulaire qui revient : ses coéquipiers sans props ne font pas moins que prévu (22 joueurs, -0,2 min,
#   +0,5 pt). Pas de correction.
# - 07/12, totaux de match après SHRINK_GAMES 12 : +0,2 pt d'erreur de plus que les cotes (29 matchs, z 0,22), contre
#   +1,3 avant (83 matchs). Correction du 30/11 gardée, contrôle clos.
# - 23/11, recalage global des projections sur l'historique : testé hors échantillon (appris du 12 au 16/11, testé
#   sur 325 joueurs ensuite), pas de gain net (erreur moyenne 7,13 -> 7,32, écart quadratique 9,34 -> 9,28).
#   Le seul vrai défaut est la queue haute, suivie par le verdict « hist25 ».


def show(items):
    print("## Ce qu'on peut conclure (statistiquement)\n")
    for it in items:
        print(f"- **{it['question']}** {it['verdict']} (z = {it['z']}) : {it['chiffre']}."
              + (f" Reste : {it['reste']}." if it["reste"] else "")
              + (f" Si confirmé : {it['action']}." if it["verdict"] != "trop tôt" else ""))
    print("\nz mesure l'écart en nombre d'« écarts de hasard » : 2,5 ou plus = conclusion, 1,5 à 2,5 = tendance.")
    due, later = echeances(items)
    if due:
        print("\n**Échéances dues : analyse à faire maintenant**")
        for e in due:
            print(f"- {_label(e)}. Contexte : {e['contexte']}")
    print("\n**Échéancier**")
    for e in later:
        print(f"- {_label(e)}")


if __name__ == "__main__":
    import sys
    show(compute_paris() if "--paris" in sys.argv else compute())
