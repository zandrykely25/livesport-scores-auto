import os, re, json, requests
from datetime import datetime, timezone

API_KEY = os.environ.get("APIFOOTBALL_KEY")
FB_PAGE_ID = os.environ.get("FB_PAGE_ID")
FB_PAGE_TOKEN = os.environ.get("FB_PAGE_TOKEN")

FICHIER_MEMOIRE = "events_vus.json"
BASE_URL = "https://v3" + chr(46) + "football" + chr(46) + "api-sports" + chr(46) + "io"
GRAPH_URL = "https:" + "//graph" + chr(46) + "facebook" + chr(46) + "com/v19" + chr(46) + "0"
HEADERS = {"x-apisports-key": API_KEY}
DIESE = "#"

COMPETITIONS_STRICTES = {
    "premier league": "PREMIERLEAGUE",
    "ligue 1": "LIGUE1",
    "la liga": "LALIGA",
    "serie a": "SERIEA",
    "bundesliga": "BUNDESLIGA",
    "uefa champions league": "CHAMPIONSLEAGUE",
    "uefa europa league": "EUROPALEAGUE",
    "uefa conference league": "CONFERENCELEAGUE",
    "world cup": "WORLDCUP",
    "euro championship": "EURO",
    "africa cup of nations": "CAN",
    "uefa nations league": "NATIONSLEAGUE",
    "fa cup": "FACUP",
    "copa del rey": "COPADELREY",
    "coupe de france": "COUPEDEFRANCE"
}

PAYS_EXCLUES = [
    "russia", "austria", "egypt", "nigeria", "ghana", "kenya", "uganda",
    "tanzania", "ethiopia", "south africa", "jamaica", "trinidad", "india",
    "indonesia", "malaysia", "thailand", "vietnam", "singapore", "bahrain",
    "kuwait", "oman", "jordan", "iraq", "syria", "lebanon", "uzbekistan"
]

LIGUES_EXCLUES = [
    "2", "3", "segunda", "serie b", "serie c", "championship", "league one",
    "league two", "ligue 2", "national", "women", "féminine", "u21", "u20",
    "u19", "u17", "reserve", "ii", "youth", "amateur", "cup qualification"
]

def obtenir_hashtag_competition(league):
    nom = (league.get("name") or "").lower().strip()
    pays = (league.get("country") or "").lower().strip()
    if pays in PAYS_EXCLUES:
        return None
    if any(re.search(rf'\b{re.escape(e)}\b', nom) for e in LIGUES_EXCLUES):
        return None
    for cle, tag in COMPETITIONS_STRICTES.items():
        if cle in nom:
            return DIESE + tag
    return None

def publier_facebook(message):
    if not FB_PAGE_ID or not FB_PAGE_TOKEN:
        return False
    r = requests.post(
        f"{GRAPH_URL}/{FB_PAGE_ID}/feed",
        data={"message": message, "access_token": FB_PAGE_TOKEN},
        timeout=15
    )
    print(f"Publication FB ({r.status_code}) : {r.text[:80]}")
    return r.status_code == 200
def verifier_evenements():
    if not API_KEY:
        print("Erreur : Clé APIFOOTBALL_KEY manquante.")
        return

        memoire = json.load(open(FICHIER_MEMOIRE, "r", encoding="utf-8")) if os.path.exists(FICHIER_MEMOIRE) else {}
    date_jour = datetime.utcnow().strftime("%Y-%m-%d")
    r = requests.get(f"{BASE_URL}/fixtures?date={date_jour}", headers=HEADERS, timeout=15)
    print(f"Statut API-Football : {r.status_code}")
    if r.status_code != 200:
        print(f"Erreur API : {r.text[:200]}")
        return

    data_json = r.json()
    if data_json.get("errors"):
        print(f"Message API-Football : {data_json.get('errors')}")

    tous_matchs = data_json.get("response", [])
    matchs = [
        m for m in tous_matchs
        if (m.get("fixture", {}).get("status", {}).get("short") or "") in ("1H", "HT", "2H", "ET", "BT", "P", "LIVE")
    ]
        print(f"Matchs du jour : {len(tous_matchs)} | En direct : {len(matchs)}")
    changements = False
    matchs_tv = []

    for m in matchs:
        fixture = m.get("fixture", {})
        league = m.get("league", {})
        teams = m.get("teams", {})
        goals = m.get("goals", {})
        events = m.get("events", [])

        mid = str(fixture.get("id"))
        st = (fixture.get("status", {}).get("short") or "").upper()
        tag = obtenir_hashtag_competition(league)
        if not tag:
            continue

        dom = (teams.get("home", {}).get("name") or "ÉQUIPE A").upper()
        ext = (teams.get("away", {}).get("name") or "ÉQUIPE B").upper()
        s_dom = goals.get("home") if goals.get("home") is not None else 0
        s_ext = goals.get("away") if goals.get("away") is not None else 0

        # Préparation des données pour l'écran TV (tv.html)
        elapsed = fixture.get("status", {}).get("elapsed")
        if st == "HT":
            statut_tv, type_tv = "MI-TEMPS", "paused"
        elif st in ["FT", "AET", "PEN"]:
            statut_tv, type_tv = "FINI", "finished"
        else:
            statut_tv = f"{elapsed}'" if elapsed else "LIVE"
            type_tv = "live"

        buts_dom, buts_ext = [], []
        home_id = teams.get("home", {}).get("id")
        for ev in events:
            if (ev.get("type") or "").lower() == "goal" and "missed" not in (ev.get("detail") or "").lower():
                b_nom = (ev.get("player", {}).get("name") or "Buteur").strip()
                b_min = ev.get("time", {}).get("elapsed")
                b_ext = ev.get("time", {}).get("extra")
                m_str = f"{b_min}+{b_ext}'" if b_ext else (f"{b_min}'" if b_min else "")
                txt_but = f"{b_nom} {m_str}".strip()
                if ev.get("team", {}).get("id") == home_id:
                    buts_dom.append(txt_but)
                else:
                    buts_ext.append(txt_but)

        matchs_tv.append({
            "id": mid,
            "competition": league.get("name") or tag.replace("#", ""),
            "status": statut_tv,
            "statusType": type_tv,
            "home": {
                "name": teams.get("home", {}).get("name") or "Équipe A",
                "logo": teams.get("home", {}).get("logo") or "",
                "score": s_dom
            },
            "away": {
                "name": teams.get("away", {}).get("name") or "Équipe B",
                "logo": teams.get("away", {}).get("logo") or "",
                "score": s_ext
            },
            "scorersHome": buts_dom,
            "scorersAway": buts_ext
        })

        if mid not in memoire:
            memoire[mid] = {"ht": False, "reds": [], "goals": []}
        etat = memoire[mid]
        etat.setdefault("ht", False)
        etat.setdefault("reds", [])
        etat.setdefault("goals", [])

        # 1. MI-TEMPS
        if st == "HT" and not etat["ht"]:
            msg_ht = (
                f"⏸️ MI-TEMPS | {tag}\n"
                f"🏟️ {dom} vs {ext}\n"
                f"📊 Score : {dom} {s_dom} - {s_ext} {ext}\n\n"
                f"📲 Restez connectés pour la seconde période sur {DIESE}LiveSportTV\n\n"
                f"{DIESE}Football {DIESE}LiveSportTV {DIESE}MiTemps"
            )
            if publier_facebook(msg_ht):
                etat["ht"] = True
                changements = True

        # 2. BUTS AVEC PASSEUR ET CARTONS ROUGES
        for idx, ev in enumerate(events):
            ev_type = (ev.get("type") or "").lower()
            ev_detail = (ev.get("detail") or "").lower()
            minute = ev.get("time", {}).get("elapsed") or ""
            extra = ev.get("time", {}).get("extra")
            min_txt = f"{minute}+{extra}'" if extra else (f"{minute}'" if minute else "")

            # A. BUTS MARQUÉS (hors penaltys ratés)
            if ev_type == "goal" and "missed" not in ev_detail:
                buteur = (ev.get("player", {}).get("name") or "Buteur").strip().upper()
                passeur = (ev.get("assist", {}).get("name") or "").strip()
                equipe_but = (ev.get("team", {}).get("name") or "").upper()
                min_goal = f'{minute}+{extra}"' if extra else (f'{minute}"' if minute else "")
                cle_goal = f"{idx}_{buteur}_{minute}"

                if cle_goal not in etat["goals"]:
                    ligne_buteur = f"⚽ {buteur} {min_goal}".strip()
                    ligne_assist = f"🎯Assist : {passeur}\n" if passeur else ""
                    msg_goal = (
                        f"🔔 GOAL FOR {equipe_but} | {tag}\n"
                        f"{ligne_buteur}\n"
                        f"{ligne_assist}"
                        f"🚩 Direct : {dom} {s_dom}-{s_ext} {ext}\n"
                        f"📲 Toute l'actu foot en direct sur {DIESE}LiveSportTV\n\n"
                        f"{DIESE}Football {DIESE}LiveSportTV {DIESE}ButEnDirect"
                    )
                    if publier_facebook(msg_goal):
                        etat["goals"].append(cle_goal)
                        changements = True

            # B. CARTONS ROUGES UNIQUEMENT
            elif ev_type == "card" and "red" in ev_detail:
                joueur = (ev.get("player", {}).get("name") or "Joueur").strip()
                equipe_ev = (ev.get("team", {}).get("name") or "").upper()
                cle_red = f"{idx}_{joueur}_{minute}"

                if cle_red not in etat["reds"]:
                    msg_red = (
                        f"🟥 CARTON ROUGE ! | {tag}\n\n"
                        f"Expulsion dans le camp de {equipe_ev} !\n"
                        f"👤 Joueur expulsé : {joueur} ({min_txt})\n"
                        f"🚩 Direct : {dom} {s_dom} - {s_ext} {ext}\n\n"
                        f"📲 Toute l'actu foot en direct sur {DIESE}LiveSportTV\n\n"
                        f"{DIESE}Football {DIESE}LiveSportTV {DIESE}CartonRouge"
                    )
                    if publier_facebook(msg_red):
                        etat["reds"].append(cle_red)
                        changements = True

    # Sauvegarde pour l'écran TV
    with open("live_tv.json", "w", encoding="utf-8") as f_tv:
        json.dump({
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "matches": matchs_tv
        }, f_tv, indent=2, ensure_ascii=False)

    # Garder uniquement les 150 derniers matchs en mémoire
    if len(memoire) > 150:
        cles = list(memoire.keys())[-150:]
        memoire = {k: memoire[k] for k in cles}
        changements = True

    if changements:
        with open(FICHIER_MEMOIRE, "w", encoding="utf-8") as f:
            json.dump(memoire, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    verifier_evenements()
