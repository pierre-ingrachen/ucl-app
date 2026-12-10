"""Amorce la base locale de la Copa Libertadores et de la Copa Sudamericana depuis ESPN : saison en cours et les 3
precedentes (comme les coupes d'Europe), pays et logos des clubs. Outil ponctuel, comme `ajout_ligues`.

    .venv/bin/python -m calendrier.ajout_conmebol
"""
import json
from datetime import date, timedelta

import requests

from . import espn, logos, source
from .base import Base
from .equipes import Annuaire, FICHIER_ANNUAIRE
from .ligues import LIGUES

# Championnats ESPN servant a connaitre le pays de chaque club (meme identifiant ESPN dans toutes les competitions)
CHAMPIONNATS_PAYS = {"arg.1": "Argentina", "arg.2": "Argentina", "bra.1": "Brazil", "bra.2": "Brazil",
                     "uru.1": "Uruguay", "par.1": "Paraguay", "col.1": "Colombia", "chi.1": "Chile",
                     "ecu.1": "Ecuador", "per.1": "Peru", "bol.1": "Bolivia", "ven.1": "Venezuela",
                     "mex.1": "Mexico"}
ANNEES = 4
# Clubs absents des listes actuelles (relegues, divisions inferieures) : pays verifie sur les affiches du 1er tour
# de la Sudamericana, qui oppose des clubs d'un meme pays.
PAYS_FORCES = {"10094": "Venezuela", "10142": "Chile", "17363": "Chile", "17365": "Chile", "18985": "Peru",
               "20654": "Bolivia", "21316": "Paraguay", "4132": "Chile", "4820": "Paraguay", "5498": "Uruguay",
               "5567": "Peru", "6038": "Venezuela", "6054": "Bolivia", "882": "Ecuador"}


def pays_par_club():
    pays = dict(PAYS_FORCES)
    for slug, nom in CHAMPIONNATS_PAYS.items():
        d = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams", timeout=20).json()
        for t in d["sports"][0]["leagues"][0]["teams"]:
            pays.setdefault(t["team"]["id"], nom)
    return pays


def amorcer(id_ligue, annuaire, base, pays, annee_courante):
    slug = LIGUES[id_ligue]["espn"]
    info = requests.get(espn.URL.format(slug=slug), timeout=20).json()["leagues"][0]
    annuaire.badges_ligue.setdefault(id_ligue, (info.get("logos") or [{}])[0].get("href", "").replace("http://", "https://"))
    sans_pays = set()
    for annee in range(annee_courante - ANNEES + 1, annee_courante + 1):
        jours = [date(annee, 1, 15) + timedelta(k) for k in range(340)]
        with espn.ThreadPoolExecutor(espn.THREADS) as pool:
            bruts = [b for lot in pool.map(lambda j: espn.telecharger_jour(slug, j), jours) for b in lot]
        fiches = base.equipes()
        for brut in bruts:
            for c in brut["competitions"][0]["competitors"]:
                t = c["team"]
                cle = f"espn:{t['id']}"
                id_club = annuaire.pont.get(cle) or f"espn-{t['id']}"  # jamais de rapprochement par nom
                annuaire.pont[cle] = id_club
                annuaire.pont_modifie = True
                fiche = annuaire.equipes.setdefault(id_club, {"nom": t["displayName"], "badge": t.get("logo") or "",
                                                              "ligues": []})
                if id_ligue not in fiche["ligues"]:
                    fiche["ligues"].append(id_ligue)
                if id_club not in fiches:
                    if t["id"] not in pays:
                        sans_pays.add((t["id"], t["displayName"]))
                    fiches[id_club] = {"nom": t["displayName"], "pays": pays.get(t["id"], ""),
                                       "badge": t.get("logo") or "",
                                       "ligue": {"id": id_ligue, "nom": LIGUES[id_ligue]["nom"]}}
        base.ecrire_equipes(fiches)
        evenements = [e for e in (espn.convertir(b, id_ligue, annuaire) for b in bruts) if e]
        evenements = [e for e in evenements if e["strPostponed"] != "yes"]
        for e in evenements:
            e["strSeason"] = str(annee)
            e["idEvent"] = source.identifiant_stable(e)
        base.ecrire_saison(id_ligue, str(annee), evenements)
        print(f"{LIGUES[id_ligue]['nom']:<18} {annee} : {len(evenements)} matchs, "
              f"{sum(e['intRound'] == '1' for e in evenements)} en groupes", flush=True)
    return sans_pays


if __name__ == "__main__":
    base, annuaire, pays = Base(), Annuaire(), pays_par_club()
    sans_pays = set()
    for id_ligue, ligue in LIGUES.items():
        if ligue.get("conmebol"):
            sans_pays |= amorcer(id_ligue, annuaire, base, pays, date.today().year)
    annuaire.sauvegarder_pont()
    with open(FICHIER_ANNUAIRE, "w", encoding="utf-8") as f:
        json.dump({"equipes": annuaire.equipes, "ligues": annuaire.badges_ligue}, f, ensure_ascii=False, indent=0)
    recents = source._lire_recents()
    recents["couvert_jusqu_au"].update({i: str(date.today()) for i, l in LIGUES.items() if l.get("conmebol")})
    source._ecrire_recents(recents)
    ok, echecs, _ = logos.telecharger_manquants(base)
    print(f"{ok} logos telecharges, {len(echecs)} echecs ; clubs sans pays : {sorted(sans_pays)}")
