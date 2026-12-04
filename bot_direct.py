import os, re, json, requests
from datetime import datetime, timezone

SPORTAPI_KEY = os.environ.get("SPORTAPI_KEY")
FB_PAGE_ID = os.environ.get("FB_PAGE_ID")
FB_PAGE_TOKEN = os.environ.get("FB_PAGE_TOKEN")
FICHIER_MEMOIRE = "direct_vus.json"
BASE_URL = "https://" + "sportapi.ai/api"
HEADERS = {"X-Api-Key": SPORTAPI_KEY}
DIESE = "#"

COMPETITIONS_STRICTES = {
    "premier league": "PREMIERLEAGUE", "english premier league": "PREMIERLEAGUE",
    "french ligue 1": "LIGUE1", "ligue 1": "LIGUE1",
    "la liga": "LALIGA", "laliga": "LALIGA", "spanish la liga": "LALIGA",
    "italian serie a": "SERIEA", "serie a": "SERIEA",
    "german bundesliga": "BUNDESLIGA", "bundesliga": "BUNDESLIGA",
    "uefa champions league": "CHAMPIONSLEAGUE", "champions league": "CHAMPIONSLEAGUE",
    "uefa europa league": "EUROPALEAGUE", "europa league": "EUROPALEAGUE",
    "uefa conference league": "CONFERENCELEAGUE", "europa conference league": "CONFERENCELEAGUE",
    "world cup": "WORLDCUP", "coupe du monde": "COUPEDUMONDE", "uefa euro": "EURO",
    "africa cup of nations": "CAN", "african nations cup": "CAN",
    "uefa nations league": "NATIONSLEAGUE", "nations league": "NATIONSLEAGUE",
    "fa cup": "FACUP", "copa del rey": "COPADELREY", "coupe de france": "COUPEDEFRANCE"
}

LIGUES_EXCLUES = [
    "2", "3", "segunda", "serie b", "serie c", "championship", "league one",
    "league two", "ligue 2", "national", "women", "féminine", "u21", "u20",
    "u19", "u17", "reserve", "ii", "austrian", "austria", "caf", "afc", "concacaf", "ofc", "youth"
]

def lire_texte(val, defaut=""):
    if isinstance(val, dict):
        return str(val.get("name") or val.get("title") or val.get("short") or val.get("type") or defaut)
    return str(val) if val is not None else defaut

def obtenir_hashtag_competition(nom_ligue, domicile="", exterieur=""):
    texte_complet = f"{nom_ligue} {domicile} {exterieur}".lower()
    if any(re.search(rf'\b{re.escape(exclu)}\b', texte_complet) for exclu in LIGUES_EXCLUES):
        return None
    nom_min = nom_ligue.lower().strip()
    for cle, tag in COMPETITIONS_STRICTES.items():
        if cle in nom_min:
            return DIESE + tag
    return None

def obtenir_minute_match(match, status):
    minute_api = match.get("minute") or match.get("elapsed")
    if isinstance(match.get("time"), dict):
        minute_api = minute_api or match["time"].get("elapsed") or match["time"].get("minute")
    if minute_api and str(minute_api).isdigit():
        return f"{minute_api}'"

    debut_val = match.get("start_timestamp") or match.get("timestamp") or match.get("date") or match.get("start_time") or match.get("commence_time")
    if debut_val:
        try:
            maintenant = datetime.now(timezone.utc)
            if isinstance(debut_val, (int, float)) or str(debut_val).isdigit():
                dt_debut = datetime.fromtimestamp(int(debut_val), tz=timezone.utc)
            else:
                dt_debut = datetime.fromisoformat(str(debut_val).replace("Z", "+00:00"))
                if dt_debut.tzinfo is None:
                    dt_debut = dt_debut.replace(tzinfo=timezone.utc)

            ecart_min = int((maintenant - dt_debut).total_seconds() // 60)
            if ecart_min >= 0:
                if status in ["1H", "FIRST_HALF", "1ST_HALF"]:
                    return "45+'" if ecart_min > 45 else f"{max(1, ecart_min)}'"
                elif status in ["2H", "SECOND_HALF", "2ND_HALF"]:
                    min_2h = ecart_min - 15
                    if min_2h < 46:
                        min_2h = 46
                    return "90+'" if min_2h > 90 else f"{min_2h}'"
                elif status in ["ET", "EXTRA_TIME"]:
                    min_et = ecart_min - 25
                    return f"{max(91, min_et)}'"
                else:
                    return f"{min(90, max(1, ecart_min))}'"
        except Exception:
            pass
    return ""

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
    r = requests.post(url, data={"message": message, "access_token": FB_PAGE_TOKEN}, timeout=15)
    print(f"Publication FB ({r.status_code}) : {r.text[:80]}")

def recuperer_matchs_du_jour():
    date_jour = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    r = requests.get(f"{BASE_URL}/fixtures/date/{date_jour}", headers=HEADERS, timeout=15)
    if r.status_code != 200:
        return []
    data = r.json()
    return data if isinstance(data, list) else data.get("data", data.get("fixtures", []))

def verifier_direct():
    memoire = charger_memoire()
    matchs = recuperer_matchs_du_jour()
    print(f"Matchs trouvés : {len(matchs)}")
    changements = False
    statuts_en_cours = ["1H", "HT", "2H", "ET", "BT", "LIVE", "IN_PLAY", "INPROGRESS", "STARTED", "FIRST_HALF", "SECOND_HALF", "HALF_TIME", "1ST_HALF", "2ND_HALF"]

    for match in matchs:
        if not isinstance(match, dict):
            continue
        match_id = str(match.get("id", ""))
        if not match_id:
            continue
        status = lire_texte(match.get("status", "")).upper().strip()
        if status not in statuts_en_cours:
            continue

        ligue = lire_texte(match.get("league") or match.get("tournament") or match.get("competition") or match.get("league_name"), "")
        domicile = lire_texte(match.get("home_team") or match.get("homeTeam") or (match.get("teams", {}).get("home") if isinstance(match.get("teams"), dict) else None), "Équipe A").upper()
        exterieur = lire_texte(match.get("away_team") or match.get("awayTeam") or (match.get("teams", {}).get("away") if isinstance(match.get("teams"), dict) else None), "Équipe B").upper()

        tag_ligue = obtenir_hashtag_competition(ligue, domicile, exterieur)
        if not tag_ligue:
            continue

        score_obj = match.get("score") if isinstance(match.get("score"), dict) else {}
        goals_obj = match.get("goals") if isinstance(match.get("goals"), dict) else {}
        score_dom = int(match.get("home_score") if match.get("home_score") is not None else (score_obj.get("home") if score_obj.get("home") is not None else goals_obj.get("home", 0)) or 0)
        score_ext = int(match.get("away_score") if match.get("away_score") is not None else (score_obj.get("away") if score_obj.get("away") is not None else goals_obj.get("away", 0)) or 0)

        if match_id not in memoire or isinstance(memoire[match_id], list):
            anciens_tags = memoire.get(match_id, []) if isinstance(memoire.get(match_id), list) else []
            memoire[match_id] = {
                "start": "START" in anciens_tags,
                "ht": "HT" in anciens_tags,
                "dom": 0,
                "ext": 0
            }

        etat = memoire[match_id]

        if status in ["1H", "LIVE", "IN_PLAY", "INPROGRESS", "STARTED", "FIRST_HALF", "1ST_HALF"] and not etat.get("start"):
            msg = f"⏱️ COUP D'ENVOI | {tag_ligue}\n\n🏟️ {domicile} vs {exterieur}\n📊 Score : {domicile} 0 - 0 {exterieur}\n\n📲 Suivez toute la rencontre en direct sur {DIESE}LiveSportTV\n\n{DIESE}Football {DIESE}LiveSportTV {DIESE}Direct"
            publier_facebook(msg)
            etat["start"] = True
            changements = True

        if status in ["HT", "HALF_TIME"] and not etat.get("ht"):
            msg = f"⏸️ MI-TEMPS | {tag_ligue}\n\nC'est la pause à la mi-temps dans cette rencontre !\n🏟️ {domicile} vs {exterieur}\n📊 Score : {domicile} {score_dom} - {score_ext} {exterieur}\n\n📲 Restez connectés pour la seconde période sur {DIESE}LiveSportTV\n\n{DIESE}Football {DIESE}LiveSportTV {DIESE}MiTemps"
            publier_facebook(msg)
            etat["ht"] = True
            changements = True

        ancien_dom = etat.get("dom", 0)
        ancien_ext = etat.get("ext", 0)

        if score_dom != ancien_dom or score_ext != ancien_ext:
            minute_str = obtenir_minute_match(match, status)
            bloc_minute = f" ({minute_str})" if minute_str else ""

            if score_dom > ancien_dom:
                msg = (
                    f"⚽ BUT POUR {domicile}{bloc_minute} | {tag_ligue}\n"
                    f"🚩 {domicile} {score_dom}-{score_ext} {exterieur}\n"
                    f"📲 Toute l'actu foot en direct sur {DIESE}LiveSportTV\n\n"
                    f"{DIESE}Football {DIESE}LiveSportTV {DIESE}ButEnDirect"
                )
                publier_facebook(msg)
            elif score_ext > ancien_ext:
                msg = (
                    f"⚽ BUT POUR {exterieur}{bloc_minute} | {tag_ligue}\n"
                    f"🚩 {domicile} {score_dom}-{score_ext} {exterieur}\n"
                    f"📲 Toute l'actu foot en direct sur {DIESE}LiveSportTV\n\n"
                    f"{DIESE}Football {DIESE}LiveSportTV {DIESE}ButEnDirect"
                )
                publier_facebook(msg)

            etat["dom"] = score_dom
            etat["ext"] = score_ext
            changements = True

    if changements:
        sauvegarder_memoire(memoire)

if __name__ == "__main__":
    verifier_direct()
               
