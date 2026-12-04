import os
import re
import json
import requests
from datetime import datetime, timezone

SPORTAPI_KEY = os.environ.get("SPORTAPI_KEY")
FB_PAGE_ID = os.environ.get("FB_PAGE_ID")
FB_PAGE_TOKEN = os.environ.get("FB_PAGE_TOKEN")

FICHIER_MEMOIRE = "direct_vus.json"
BASE_URL = "https://" + "sportapi.ai/api"
HEADERS = {"X-Api-Key": SPORTAPI_KEY}

LIGUES_AUTORISEES = [
    "premier league",
    "ligue 1",
    "la liga",
    "laliga",
    "serie a",
    "bundesliga",
    "champions league",
    "europa league",
    "conference league",
    "world cup",
    "coupe du monde",
    "euro",
    "africa cup",
    "can",
    "nations league",
    "fa cup",
    "copa del rey",
    "coupe de france"
]

LIGUES_EXCLUES = [
    "2", "3", "segunda", "serie b", "serie c", "championship",
    "league one", "league two", "ligue 2", "national", "women",
    "féminine", "u21", "u20", "u19", "u17", "reserve", "ii"
]

def lire_texte(val, defaut=""):
    if isinstance(val, dict):
        return str(val.get("name") or val.get("title") or val.get("short") or val.get("type") or defaut)
    return str(val) if val is not None else defaut

def nettoyer_hashtag(texte):
    propre = re.sub(r'[^a-zA-Z0-9À-ÿ]', '', texte)
    return f"#{propre.upper()}" if propre else "#FOOTBALL"

def est_ligue_autorisee(nom_ligue, domicile="", exterieur=""):
    texte_complet = f"{nom_ligue} {domicile} {exterieur}".lower()
    if any(re.search(rf'\b{re.escape(exclu)}\b', texte_complet) for exclu in LIGUES_EXCLUES):
        return False
    nom_min = nom_ligue.lower()
    return any(mot in nom_min for mot in LIGUES_AUTORISEES)

def charger_memoire():
    if os.path.exists(FICHIER_MEMOIRE):
        with open(FICHIER_MEMOIRE, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return {}
    return {}

def sauvegarder_memoire(memoire):
    with open(FICHIER_MEMOIRE, "w", encoding="utf-8") as f:
        json.dump(memoire, f, indent=2, ensure_ascii=False)

def publier_facebook(message):
    url = "https" + "://graph." + "facebook" + ".com/" + f"{FB_PAGE_ID}/feed"
    payload = {"message": message, "access_token": FB_PAGE_TOKEN}
    r = requests.post(url, data=payload, timeout=15)
    print(f"Publication FB ({r.status_code}) : {r.text[:100]}")

def recuperer_matchs_du_jour():
    date_jour = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    url = f"{BASE_URL}/fixtures/date/{date_jour}"
    r = requests.get(url, headers=HEADERS, timeout=15)
    if r.status_code != 200:
        print("Erreur API SportAPI :", r.status_code)
        return []
    data = r.json()
    return data if isinstance(data, list) else data.get("data", data.get("fixtures", []))

def verifier_direct():
    memoire = charger_memoire()
    matchs = recuperer_matchs_du_jour()
    print(f"Matchs trouvés aujourd'hui : {len(matchs)}")
    changements = False

    lien_page = "https://" + "www." + "facebook" + ".com/" + str(FB_PAGE_ID)
    statuts_en_cours = [
        "1H", "HT", "2H", "ET", "BT", "LIVE", "IN_PLAY", "INPROGRESS",
        "STARTED", "FIRST_HALF", "SECOND_HALF", "HALF_TIME", "1ST_HALF", "2ND_HALF"
    ]

    for match in matchs:
        if not isinstance(match, dict):
            continue

        match_id = str(match.get("id", ""))
        if not match_id:
            continue

        status = lire_texte(match.get("status", "")).upper().strip()
        if status not in statuts_en_cours:
            continue

        ligue = lire_texte(
            match.get("league") or match.get("tournament") or match.get("competition") or match.get("league_name") or match.get("category"),
            ""
        )
        domicile = lire_texte(match.get("home_team") or match.get("homeTeam") or (match.get("teams", {}).get("home") if isinstance(match.get("teams"), dict) else None), "Équipe A")
        exterieur = lire_texte(match.get("away_team") or match.get("awayTeam") or (match.get("teams", {}).get("away") if isinstance(match.get("teams"), dict) else None), "Équipe B")

        print(f"Match en direct : {domicile} vs {exterieur} | Ligue: {ligue} | Statut: {status}")

        if not ligue or not est_ligue_autorisee(ligue, domicile, exterieur):
            continue

        tag_ligue = nettoyer_hashtag(ligue)

        score_obj = match.get("score") if isinstance(match.get("score"), dict) else {}
        goals_obj = match.get("goals") if isinstance(match.get("goals"), dict) else {}
        score_dom = match.get("home_score") if match.get("home_score") is not None else (score_obj.get("home") if score_obj.get("home") is not None else goals_obj.get("home", 0))
        score_ext = match.get("away_score") if match.get("away_score") is not None else (score_obj.get("away") if score_obj.get("away") is not None else goals_obj.get("away", 0))
        score_dom = 0 if score_dom is None else score_dom
        score_ext = 0 if score_ext is None else score_ext

        if match_id not in memoire:
            memoire[match_id] = []

        # 1. DÉBUT DU MATCH
        if status in ["1H", "LIVE", "IN_PLAY", "INPROGRESS", "STARTED", "FIRST_HALF", "1ST_HALF"] and "START" not in memoire[match_id]:
            msg = (
                f"⏱️ COUP D'ENVOI | {tag_ligue}\n\n"
                f"Le match vient de débuter !\n"
                f"🏟️ {domicile} vs {exterieur}\n"
                f"📊 Score actuel : {domicile} 0 - 0 {exterieur}\n\n"
                f"📲 Suivez toute la rencontre en direct sur Live Sport TV :\n"
                f"👉 {lien_page}\n\n"
                f"#Football #Direct #LiveSportTV"
            )
            publier_facebook(msg)
            memoire[match_id].append("START")
            changements = True

        # 2. MI-TEMPS
        if status in ["HT", "HALF_TIME"] and "HT" not in memoire[match_id]:
            msg = (
                f"⏸️ MI-TEMPS | {tag_ligue}\n\n"
                f"C'est la pause à la mi-temps dans cette rencontre !\n"
                f"🏟️ {domicile} vs {exterieur}\n"
                f"📊 Score à la pause : {domicile} {score_dom} - {score_ext} {exterieur}\n\n"
                f"📲 Restez connectés pour la seconde période sur Live Sport TV :\n"
                f"👉 {lien_page}\n\n"
                f"#Football #MiTemps #LiveSportTV"
            )
            publier_facebook(msg)
            memoire[match_id].append("HT")
            changements = True

        # 3. BUTS & PENALTYS
        events = match.get("events", [])
        if not events:
            r_ev = requests.get(f"{BASE_URL}/fixtures/{match_id}/events", headers=HEADERS, timeout=15)
            if r_ev.status_code == 200:
                ev_data = r_ev.json()
                events = ev_data if isinstance(ev_data, list) else ev_data.get("data", [])

        for idx, ev in enumerate(events):
            if not isinstance(ev, dict):
                continue

            ev_type = lire_texte(ev.get("type", "")).lower()
            ev_detail = lire_texte(ev.get("detail", "")).lower()
            minute = ev.get("minute") or (ev.get("time", {}).get("elapsed") if isinstance(ev.get("time"), dict) else None)
            joueur = lire_texte(ev.get("player") or ev.get("player_name"), "").strip()
            passeur = lire_texte(ev.get("assist") or ev.get("assist_name"), "").strip()

            if not minute or not joueur or joueur.lower() in ["none", "null", "joueur"]:
                continue

            cle_ev = f"EV_{idx}_{minute}_{ev_type}"
            if cle_ev in memoire[match_id]:
                continue

            if "goal" in ev_type or "penalty" in ev_detail or "penalty" in ev_type:
                if "missed" in ev_detail or "missed" in ev_type:
                    entete = f"❌ PENALTY RATÉ | {tag_ligue}"
                    details = f"⏱️ {minute}' — 👤 Tireur : {joueur} manque son penalty !"
                elif "penalty" in ev_detail or "penalty" in ev_type:
                    entete = f"⚽ BUT SUR PENALTY | {tag_ligue}"
                    details = f"⏱️ {minute}' — 👤 Buteur : {joueur} (Penalty)"
                else:
                    entete = f"⚽ BUT EN DIRECT | {tag_ligue}"
                    details = f"⏱️ {minute}' — 👤 Buteur : {joueur}"
                    if passeur and passeur.lower() not in ["none", "null"]:
                        details += f"\n🎯 Passe décisive : {passeur}"

                msg = (
                    f"{entete}\n\n"
                    f"🏟️ {domicile} {score_dom} - {score_ext} {exterieur}\n"
                    f"📊 Nouveau score : {score_dom} - {score_ext}\n"
                    f"{details}\n\n"
                    f"📲 Toute l'actu foot en direct sur Live Sport TV :\n"
                    f"👉 {lien_page}\n\n"
                    f"#Football #ButEnDirect #LiveSportTV"
                )
                publier_facebook(msg)
                memoire[match_id].append(cle_ev)
                changements = True

    if changements:
        sauvegarder_memoire(memoire)

if __name__ == "__main__":
    verifier_direct()
                
