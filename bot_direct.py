import os
import json
import requests
from datetime import datetime, timezone

SPORTAPI_KEY = os.environ.get("SPORTAPI_KEY")
FB_PAGE_ID = os.environ.get("FB_PAGE_ID")
FB_PAGE_TOKEN = os.environ.get("FB_PAGE_TOKEN")

FICHIER_MEMOIRE = "direct_vus.json"
BASE_URL = "https://" + "sportapi.ai/api"
HEADERS = {"X-Api-Key": SPORTAPI_KEY}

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
    print(f"Publication FB ({r.status_code}) : {message[:40]}...")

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
    changements = False

    statuts_en_cours = ["1H", "HT", "2H", "ET", "BT", "LIVE", "IN_PLAY"]

    for match in matchs:
        match_id = str(match.get("id", ""))
        if not match_id:
            continue

        status = str(match.get("status", {}).get("short", match.get("status", ""))).upper()
        if status not in statuts_en_cours:
            continue

        ligue = match.get("league", {}).get("name", "Football")
        domicile = match.get("home_team", {}).get("name", match.get("teams", {}).get("home", {}).get("name", "Équipe A"))
        exterieur = match.get("away_team", {}).get("name", match.get("teams", {}).get("away", {}).get("name", "Équipe B"))
        score_dom = match.get("score", {}).get("home", match.get("goals", {}).get("home", 0)) or 0
        score_ext = match.get("score", {}).get("away", match.get("goals", {}).get("away", 0)) or 0

        if match_id not in memoire:
            memoire[match_id] = []

        # 1. DÉBUT DU MATCH
        if status in ["1H", "LIVE", "IN_PLAY"] and "START" not in memoire[match_id]:
            msg = (
                f"⏱️ COUP D'ENVOI | {ligue.upper()}\n\n"
                f"🏟️ {domicile} vs {exterieur}\n"
                f"📊 Score : {domicile} 0 - 0 {exterieur}\n\n"
                f"📲 Suivez le direct sur Live Sport TV\n\n"
                f"#Football #Direct #LiveSportTV"
            )
            publier_facebook(msg)
            memoire[match_id].append("START")
            changements = True

        # 2. MI-TEMPS
        if status == "HT" and "HT" not in memoire[match_id]:
            msg = (
                f"⏸️ MI-TEMPS | {ligue.upper()}\n\n"
                f"🏟️ Pause à la mi-temps dans cette rencontre.\n"
                f"📊 {domicile} {score_dom} - {score_ext} {exterieur}\n\n"
                f"📲 Restez connectés sur Live Sport TV\n\n"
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
            ev_type = str(ev.get("type", "")).lower()
            ev_detail = str(ev.get("detail", "")).lower()
            minute = ev.get("minute", ev.get("time", {}).get("elapsed", "?"))
            joueur = ev.get("player", {}).get("name", ev.get("player_name", "Joueur"))
            passeur = ev.get("assist", {}).get("name", ev.get("assist_name", ""))

            cle_ev = f"EV_{idx}_{minute}_{ev_type}"
            if cle_ev in memoire[match_id]:
                continue

            if "goal" in ev_type or "penalty" in ev_detail:
                if "missed" in ev_detail:
                    entete = f"❌ PENALTY RATÉ | {ligue.upper()}"
                    details = f"⏱️ {minute}' — 👤 Tireur : {joueur} manque son penalty !"
                elif "penalty" in ev_detail:
                    entete = f"⚽ BUT SUR PENALTY | {ligue.upper()}"
                    details = f"⏱️ {minute}' — 👤 Buteur : {joueur} (Pen.)"
                else:
                    entete = f"⚽ BUT EN DIRECT | {ligue.upper()}"
                    details = f"⏱️ {minute}' — 👤 Buteur : {joueur}"
                    if passeur:
                        details += f"\n🎯 Passe décisive : {passeur}"

                msg = (
                    f"{entete}\n\n"
                    f"🏟️ {domicile} {score_dom} - {score_ext} {exterieur}\n"
                    f"📊 Nouveau score : {score_dom} - {score_ext}\n"
                    f"{details}\n\n"
                    f"📲 Toute l'actu foot sur Live Sport TV\n\n"
                    f"#Football #ButEnDirect #LiveSportTV"
                )
                publier_facebook(msg)
                memoire[match_id].append(cle_ev)
                changements = True

    if changements:
        sauvegarder_memoire(memoire)

if __name__ == "__main__":
    verifier_direct()
  
