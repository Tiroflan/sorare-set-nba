"""Briefing du matin : bilan de la nuit + meilleures équipes des 2 prochains soirs.

Lit la page en ligne (mêmes données que sur le téléphone) et affiche un
résumé en Markdown. Aucune écriture, aucun appel à Sorare.

Usage : python src/briefing.py [--local]   (--local : lit site/index.html)
"""

import json
import sys
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

from espn import PARIS

URL = "https://tiroflan.github.io/sorare-set-nba/"
LOCAL = Path(__file__).resolve().parent.parent / "site" / "index.html"
JOURS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
# Paliers 4 à 6 depuis le 14/12 (Sorare a bougé 240 et 270 à 230 et 260).
PALIERS = (230, 260, 290)
# Seuil de suivi : ancien palier 4, gardé seulement pour comparer toutes les nuits depuis le 12/11
# (les nuits d'avant le 14/12 n'ont pas de chance calculée pour 230). Ce n'est plus un palier.
SUIVI = "240"
VISE = 210  # palier où en est Romain (palier 3, 4 vies, dit le 14/12) : plan B et équipes en parallèle


def load(local: bool) -> dict:
    if local:
        html = LOCAL.read_text(encoding="utf-8")
    else:
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0", "Cache-Control": "no-cache"})
        html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
    start = html.index("const D = ") + len("const D = ")
    return json.JSONDecoder().raw_decode(html[start:])[0]


def when(iso: str) -> str:
    d = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(PARIS)
    return f"{JOURS[d.weekday()]} {d.day} à {d:%Hh%M}"


def night_label(n: str) -> str:
    d = datetime.fromisoformat(n) + timedelta(days=1)
    return f"nuit du {int(n[8:10])} au {d.day}/{d.month:02d}"


def pct(x: float) -> str:
    return "<1 %" if x < 0.005 else f"{round(x * 100)} %"


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def bilan_block(rows, title):
    pl = [r for r in rows if r["pl"]]
    err = [r["a"] - r["e"] for r in pl]
    inz = mean([abs(r["a"] - r["e"]) <= r["sd"] for r in pl if r["sd"] > 0])
    wp = [r for r in pl if r["pr"]]
    out = [f"**{title}** : {len(rows)} joueurs projetés, {len(pl)} ont joué",
           f"- biais {mean(err):+.1f} pts, écart moyen {mean([abs(e) for e in err]):.1f} pts par joueur",
           f"- dans la fourchette ±1 écart-type : {pct(inz)} (68 % attendu)"]
    if wp:
        better = sum(abs(r["a"] - r["e"]) < abs(r["a"] - r["h"]) for r in wp)
        out.append(f"- props : écart moyen {mean([abs(r['a'] - r['e']) for r in wp]):.1f} contre "
                   f"{mean([abs(r['a'] - r['h']) for r in wp]):.1f} pour l'historique seul "
                   f"(props plus proches pour {better} joueurs sur {len(wp)})")
    sure = [r for r in rows if r["pct"] >= 1]
    unsure = [r for r in rows if 0 < r["pct"] < 1]
    if sure:
        out.append(f"- présence : annoncés sûrs {pct(mean([r['pl'] for r in sure]))} ont joué"
                   + (f" ; incertains {pct(mean([r['pct'] for r in unsure]))} prévu, "
                      f"{pct(mean([r['pl'] for r in unsure]))} ont joué" if unsure else ""))
    return out


def top1(b, t=SUIVI):
    """Équipe n°1 d'une nuit pour un palier (les suivantes n'en changent qu'un ou deux joueurs)."""
    teams = [x for x in b["teams"] if t in x["p"]]
    return max(teams, key=lambda x: x["p"][t]) if teams else None


def verdict_paliers(t):
    """Passe ou rate, pour le palier visé et les paliers suivants, avec la chance prévue."""
    return " ; ".join(f"{'passe' if t['score'] >= c else 'rate'} {c} (prévu {pct(t['p'][str(c)])})"
                      for c in (VISE,) + PALIERS if str(c) in t["p"])


def teams_block(B):
    """L'équipe n°1 de chaque nuit fait-elle ce qu'on lui prédit ? En choisissant les plus hautes
    projections, l'outil attrape aussi les joueurs surestimés par hasard : on le surveille."""
    out, nights, sel, oth, vis = [], [], [], [], {}
    for b in sorted(B, key=lambda b: b["night"]):
        t = top1(b)
        if not t or t["score"] is None or not t.get("mu"):
            continue
        nights.append((t["mu"], t["score"], t["score"] >= 240, t["p"][SUIVI]))
        out.append(f"- {night_label(b['night'])} : projetée {t['mu']:.0f}, réel {t['score']:.0f} ({t['score'] - t['mu']:+.0f}), "
                   f"{'passe' if t['score'] >= 240 else 'rate'} 240 (prévu {pct(t['p'][SUIVI])})")
        for c in (VISE,) + PALIERS:
            tc = top1(b, str(c))
            if tc and tc["score"] is not None and "230" in tc["p"]:  # nuits depuis le 14/12
                vis.setdefault(c, []).append((tc["score"] >= c, tc["p"][str(c)]))
        names = {n for x in b["teams"] for n in x["names"]}
        for r in b["rows"]:
            if r["pl"]:
                (sel if r["n"] in names else oth).append(r["a"] - r["e"])
    if not nights:
        return []
    head = [f"\n**Équipe n°1 de chaque nuit, projeté contre réel** ({len(nights)} nuits, sur le seuil de suivi 240 : "
            "ancien palier 4, gardé pour comparer toutes les nuits depuis le 12/11, ce n'est plus un palier)"]
    tail = [f"- cumul : {mean([n[1] - n[0] for n in nights]):+.0f} pts par nuit ; 240 passé {sum(n[2] for n in nights)} nuits "
            f"sur {len(nights)}, {sum(n[3] for n in nights):.1f} attendues",
            f"- joueurs retenus dans les équipes proposées : {mean(sel):+.1f} pts contre leur projection ({len(sel)} joueurs), "
            f"les autres {mean(oth):+.1f} ({len(oth)}). Un écart qui se creuse = les équipes sont trop optimistes"]
    if vis:
        tail.append("- sur les vrais paliers depuis le 14/12, équipe n°1 de chaque palier : " + " ; ".join(
            f"{c} passé {sum(v[0] for v in vis[c])} nuits sur {len(vis[c])}, {sum(v[1] for v in vis[c]):.1f} attendues"
            for c in sorted(vis)))
    return head + out + tail


def team_line(x, P, t):
    ps = [P[i] for i in x["ids"]]
    lock = min(ps, key=lambda p: p["tip"])
    return (f"{pct(x['p'][str(t)])} : " + ", ".join(f"{p['name']} {p['stars']:g}★" for p in ps)
            + f" · {sum(p['stars'] for p in ps):g}★ · figée {when(lock['tip'])}")


def plan_b(x, pool, P, t):
    """Pour chaque joueur vraiment incertain (sous 97 % ; 97 % = simple risque de forfait tardif sans compo) :
    la meilleure équipe calculée qui garde les 4 autres."""
    late = [P[i]["name"].split()[-1] for i in x["ids"] if 0.97 <= P[i]["pct"] < 1]
    out = [f"  - {', '.join(late)} : pas encore de compo du jour, 3 % de risque de forfait tardif"] if late else []
    for i in x["ids"]:
        if P[i]["pct"] >= 0.97:
            continue
        rest = [j for j in x["ids"] if j != i]
        alt = next((u for u in pool if i not in u["ids"] and all(j in u["ids"] for j in rest)), None)
        if alt:
            inn = P[next(j for j in alt["ids"] if j not in rest)]
            out.append(f"  - si {P[i]['name']} (joue {pct(P[i]['pct'])}) est forfait : {inn['name']} {inn['stars']:g}★, "
                       f"{pct(alt['p'][str(t)])}")
        else:
            out.append(f"  - si {P[i]['name']} (joue {pct(P[i]['pct'])}) est forfait : pas de variante calculée, "
                       "voir Ma compo sur la page")
    return out


def main():
    D = load("--local" in sys.argv)
    P = {p["id"]: p for p in D["players"]}
    print(f"# Briefing Set NBA\n\nPage mise à jour le {D['generated']}.\n")

    B = D.get("bilans") or []
    print("## Bilan\n")
    if not B:
        print("Pas encore de bilan.\n")
    else:
        last = B[0]
        print("\n".join(bilan_block(last["rows"], night_label(last["night"]))))
        if len(B) > 1:
            print("\n".join(bilan_block([r for b in B for r in b["rows"]], f"Cumul sur {len(B)} nuits")))
        gl = [x for b in B for x in b.get("games", [])]
        est = [x for x in gl if x.get("est") and x.get("odds")]
        if est:
            m = lambda f: sum(abs(f(x)) for x in est) / len(est)
            print(f"- matchs estimés la veille ({len(est)}, cumul) : à {m(lambda x: x['est']['spread_home'] - x['odds']['spread_home']):.1f} pts "
                  f"des vraies cotes sur l'écart, {m(lambda x: x['est']['total'] - x['odds']['total']):.1f} sur le total")
        top = sorted(last["rows"], key=lambda r: -abs(r["a"] - r["e"]) if r["pl"] else 0)[:5]
        print("- plus gros écarts : " + " ; ".join(
            f"{r['n']} {r['a']:.0f} pour {r['e']:.0f} prévus ({r['em']:.0f} → {r['m']} min)" for r in top if r["pl"]))
        for b in B[:2]:
            t = top1(b, str(VISE)) or top1(b)
            if not t or t["score"] is None:
                continue
            print(f"\nÉquipe n°1 pour {VISE} figée la {night_label(b['night'])} : {t['score']:.1f} pts, "
                  f"{verdict_paliers(t)}. Joueurs : "
                  + ", ".join(f"{n.split()[-1]} {x:.0f}" for n, x in zip(t["names"], t["pts"])))
        print("\n".join(teams_block(B)))
        print()

    try:  # verdicts lus dans le journal local (git pull avant)
        import verdicts
        verdicts.show(verdicts.compute())
        print()
    except Exception as e:
        print(f"(verdicts non calculés : {e!r})\n")

    print("## Les 2 prochains soirs\n")
    nights = {}
    for g in D["games"]:
        nights.setdefault(g["night"], []).append(g)
    for n, gs in nights.items():
        print(f"**{night_label(n)}** : {len(gs)} matchs, " + ", ".join(
            f"{g['away']}@{g['home']} {g['when'].split(' · ')[-1]}" for g in gs))
        no = [f"{g['away']}@{g['home']}" for g in gs if not g.get("book") or g["book"].startswith("estimation")]
        if no:
            print(f"  sans cotes pour l'instant (estimés d'après les matchs joués) : {', '.join(no)}")
    # Une équipe appartient au soir où elle se fige (son premier match), même avec des joueurs du lendemain.
    lock_night = lambda x: min((P[i] for i in x["ids"]), key=lambda p: p["tip"])["night"]
    for n in sorted(nights):
        pool_n = [x for x in D["teams"] if lock_night(x) == n]
        print(f"\n**{night_label(n)}**")
        if not pool_n:
            print("- pas encore d'équipe calculée sur cette seule nuit")
            continue
        for t in [x for x in D["targets"] if x >= VISE]:
            mn = (D.get("playMin") or {}).get(str(t), 0)
            x = max(pool_n, key=lambda u: u["p"][str(t)])
            print(f"- équipe n°1 pour {t} : {team_line(x, P, t)} · "
                  f"{'à jouer' if x['p'][str(t)] >= mn else 'soir creux'} (seuil {pct(mn) if mn else 'aucun'})")
        pool_n.sort(key=lambda u: -u["p"][str(VISE)])
        same = [u for u in pool_n if all(P[i]["night"] == n for i in u["ids"])]
        if same and same[0] is not pool_n[0]:
            print(f"- joueurs de ce soir seulement (cotes de tous connues), pour {VISE} : {team_line(same[0], P, VISE)}")
        print(f"- plan B de l'équipe n°1 pour {VISE} :")
        print("\n".join(plan_b(pool_n[0], pool_n, P, VISE)) or "  - les 5 joueurs sont annoncés sûrs")
        sets = ((D.get("parallel") or {}).get(n) or {}).get(str(VISE)) or []
        rec = (((D.get("reco") or {}).get(n) or {}).get(str(VISE)) or {}).get("4")
        if len(sets) > 1:
            print(f"- équipes sans joueur commun pour {VISE} (plusieurs vies le même soir, joueurs de ce soir seulement) :"
                  + (f" avec 4 vies, en jouer {rec['m']} ({pct(rec['p'])} de passer ce soir)" if rec and rec["m"]
                     else " avec 4 vies, attendre un meilleur soir" if rec else ""))
            for k, x in enumerate(sets, 1):
                print(f"  {k}. {team_line(x, P, VISE)}")

if __name__ == "__main__":
    main()
