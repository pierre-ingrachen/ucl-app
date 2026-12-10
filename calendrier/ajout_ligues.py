"""Amorce la base locale des championnats ajoutes (`site_seul` dans ligues.py) depuis ESPN : saison precedente et
saison en cours (matchs a venir compris), fiches des clubs et logos. Outil ponctuel ; le workflow quotidien met
ensuite ces championnats a jour comme les autres.

    .venv/bin/python -m calendrier.ajout_ligues [id_ligue ...]     # sans argument : toutes les ligues `site_seul`
"""
import json
import sys
from datetime import date, timedelta

from . import espn, logos, source
from .base import Base
from .equipes import Annuaire, FICHIER_ANNUAIRE, normaliser
from .ligues import LIGUES, saison

# id -> pays des clubs, dans la forme utilisee par equipes.json (releve TheSportsDB)
PAYS = {"4668": "Saudi Arabia", "4329": "England", "4401": "France", "4400": "Spain", "4399": "Germany",
        "4394": "Italy", "4356": "Australia", "4406": "Argentina", "4350": "Mexico", "4633": "Japan",
        "4346": "United States", "4351": "Brazil", "4359": "China"}
JAPON = "4633"  # passe en 2026 de l'annee civile a la saison ete -> printemps


def periodes(id_ligue, aujourd_hui):
    """[(saison, debut, fin)] : saison precedente puis saison en cours."""
    annee = aujourd_hui.year
    if LIGUES[id_ligue].get("civile"):
        return [(str(a), date(a, 1, 1), date(a, 12, 31)) for a in (annee - 1, annee)]
    debut = annee if aujourd_hui.month >= 7 else annee - 1
    courante = (saison(id_ligue, aujourd_hui), date(debut, 7, 1), date(debut + 1, 6, 30))
    if id_ligue == JAPON:  # saison precedente = championnat 2025 (civil), sans le tournoi de transition 2026
        return [(f"{debut - 1}-{debut}", date(debut - 1, 1, 1), date(debut - 1, 12, 31)), courante]
    return [(f"{debut - 1}-{debut}", date(debut - 1, 7, 1), date(debut, 6, 30)), courante]


def resoudre_clubs(bruts, id_ligue, annuaire, base):
    """Fixe dans le pont ESPN l'id de chaque club AVANT la conversion des matchs : club deja connu (relegue,
    promu) -> son id TheSportsDB (meme nom normalise dans le meme pays), sinon id « espn-<id> ». Jamais de
    rapprochement approche : « Independiente » et « Independiente Rivadavia » sont deux clubs."""
    fiches = base.equipes()
    memes_pays = {normaliser(f["nom"]): i for i, f in fiches.items() if f.get("pays") == PAYS[id_ligue]}
    nouveaux = {}
    for brut in bruts:
        for c in brut["competitions"][0]["competitors"]:
            equipe = c["team"]
            cle = f"espn:{equipe['id']}"
            id_club = annuaire.pont.get(cle) or memes_pays.get(normaliser(equipe["displayName"]))
            if not id_club:
                id_club = f"espn-{equipe['id']}"
                annuaire.equipes[id_club] = {"nom": equipe["displayName"], "badge": equipe.get("logo") or "",
                                             "ligues": []}
            annuaire.pont[cle] = id_club
            annuaire.pont_modifie = True
            fiche = annuaire.equipes.setdefault(id_club, {"nom": fiches.get(id_club, {}).get("nom")
                                                          or equipe["displayName"], "badge": "", "ligues": []})
            if id_ligue not in fiche["ligues"]:
                fiche["ligues"].append(id_ligue)
                annuaire._index.pop(id_ligue, None)
            if id_club not in fiches:
                nouveaux[id_club] = {"nom": fiche["nom"], "pays": PAYS[id_ligue], "badge": equipe.get("logo") or "",
                                     "ligue": {"id": id_ligue, "nom": LIGUES[id_ligue]["nom"]}}
    if nouveaux:
        base.ecrire_equipes({**fiches, **nouveaux})


def amorcer(id_ligue, annuaire, base, aujourd_hui=None):
    aujourd_hui = aujourd_hui or date.today()
    slug = LIGUES[id_ligue]["espn"]
    # Logo de la ligue (absent de l'annuaire TheSportsDB)
    info = espn.requests.get(espn.URL.format(slug=slug), timeout=20).json()["leagues"][0]
    annuaire.badges_ligue.setdefault(id_ligue, (info.get("logos") or [{}])[0].get("href", "").replace("http://", "https://"))
    for nom_saison, debut, fin in periodes(id_ligue, aujourd_hui):
        jours = [debut + timedelta(k) for k in range((fin - debut).days + 1)]
        with espn.ThreadPoolExecutor(espn.THREADS) as pool:
            bruts = [b for lot in pool.map(lambda j: espn.telecharger_jour(slug, j), jours) for b in lot]
        resoudre_clubs(bruts, id_ligue, annuaire, base)
        evenements = [e for e in (espn.convertir(b, id_ligue, annuaire) for b in bruts) if e]
        for e in evenements:
            e["strSeason"] = nom_saison
        evenements = [e for e in evenements if e["strPostponed"] != "yes"]
        for e in evenements:
            e["idEvent"] = source.identifiant_stable(e)
        base.ecrire_saison(id_ligue, nom_saison, evenements)
        joues = sum(e["intHomeScore"] is not None for e in evenements)
        clubs = {e[f"id{c}Team"] for e in evenements for c in ("Home", "Away")}
        print(f"{LIGUES[id_ligue]['nom']:<18} {nom_saison:<10} {len(evenements):>4} matchs, {joues:>4} joues, "
              f"{len(clubs)} clubs", flush=True)


if __name__ == "__main__":
    base, annuaire = Base(), Annuaire()
    for id_ligue in sys.argv[1:] or [i for i, l in LIGUES.items() if l.get("site_seul")]:
        amorcer(id_ligue, annuaire, base)
        annuaire.sauvegarder_pont()
        with open(FICHIER_ANNUAIRE, "w", encoding="utf-8") as f:
            json.dump({"equipes": annuaire.equipes, "ligues": annuaire.badges_ligue}, f, ensure_ascii=False, indent=0)
    ok, echecs, deja = logos.telecharger_manquants(base)
    print(f"{ok} logos telecharges, {len(echecs)} echecs")
