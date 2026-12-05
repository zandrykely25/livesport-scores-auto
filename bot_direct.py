import os, re, json, requests
from datetime import datetime, timezone

SPORTAPI_KEY = os.environ.get("SPORTAPI_KEY")
FB_PAGE_ID = os.environ.get("FB_PAGE_ID")
FB_PAGE_TOKEN = os.environ.get("FB_PAGE_TOKEN")
FICHIER_MEMOIRE = "direct_vus.json"
BASE_URL = "https://" + "sportapi.ai/api"
GRAPH_URL = "https:" + "//graph" + chr(46) + "facebook" + chr(46) + "com/v19" + chr(46) + "0"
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
    "u19", "u17", "reserve", "ii", "austrian", "austria", "caf", "afc", "concacaf", "ofc", "youth", "russia", "russian"
]

def lire_texte(val, defaut=""):
    if isinstance(val, dict):
        return str(val.get("name") or val.get("title") or val.get("short") or val.get("type") or defaut)
    return str(val) if val is not None else defaut

def obtenir_hashtag_competition(nom_ligue, dom="", ext=""):
    txt = f"{nom_ligue} {dom} {ext}".lower()
    if any(re.search(rf'\b{re.escape(e)}\b', txt) for e in LIGUES_EXCLUES):
        return None
    nom_min = nom_ligue.lower().strip()
    for cle, tag in COMPETITIONS_STRICTES.items():
        if cle in nom_min:
            return DIESE + tag
    return None

def obtenir_minute_match(match, status):
    for cle in ["minute", "elapsed", "match_minute", "current_minute"]:
        val = match.get(cle)
        if val and str(val).isdigit():
            return f"{val}'"
    if isinstance(match.get("time"), dict) and str(match["time"].get("elapsed", "")).isdigit():
        return f"{match['time']['elapsed']}'"
    debut = match.get("start_timestamp") or match.get("timestamp") or match.get("kickoff") or match.get("date") or match.get("start_time")
    if debut:
        try:
            now = datetime.now(timezone.utc)
            dt = datetime.fromtimestamp(int(debut), tz=timezone.utc) if str(debut).isdigit() else datetime.fromisoformat(str(debut).replace("Z", "+00:00"))
            if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
            ecart = int((now - dt).total_seconds() // 60)
            if 0 <= ecart <= 130:
                if status in ["1H", "FIRST_HALF", "1ST_HALF"]: return "45+'" if ecart > 45 else f"{max(1, ecart)}'"
                if status in ["2H", "SECOND_HALF", "2ND_HALF"]:
                    m2 = max(46, ecart - 15)
                    return "90+'" if m2 > 90 else f"{m2}'"
                if ecart <= 95:
                    return f"{max(1, ecart)}'"
        except Exception: pass
    return ""

def publier_facebook(message):
    r = requests.post(f"{GRAPH_URL}/{FB_PAGE_ID}/feed", data={"message": message, "access_token": FB_PAGE_TOKEN}, timeout=15)
    print(f"Publication FB ({r.status_code}) : {r.text[:80]}")
    return r.json().get("id") if r.status_code == 200 else None

def verifier_direct():
    memoire = json.load(open(FICHIER_MEMOIRE, "r", encoding="utf-8")) if os.path.exists(FICHIER_MEMOIRE) else {}
    date_jour = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    r = requests.get(f"{BASE_URL}/fixtures/date/{date_jour}", headers=HEADERS, timeout=15)
    print(f"Statut SportAPI : {r.status_code}")
    if r.status_code != 200:
        print(f"Erreur SportAPI : {r.text[:200]}")
        return
    data_json = r.json()
    matchs = data_json if isinstance(data_json, list) else data_json.get("data", data_json.get("fixtures", []))
    print(f"Matchs trouvés : {len(matchs)}")
    changements = False
    statuts = ["1H", "HT", "2H", "ET", "BT", "LIVE", "IN_PLAY", "INPROGRESS", "STARTED", "FIRST_HALF", "SECOND_HALF", "HALF_TIME", "1ST_HALF", "2ND_HALF"]

    for m in matchs:
        if not isinstance(m, dict) or not m.get("id"): continue
        mid = str(m["id"])
        st = lire_texte(m.get("status", "")).upper().strip()
        if st not in statuts: continue

        ligue = lire_texte(m.get("league") or m.get("tournament") or m.get("competition") or m.get("league_name"), "")
        dom = lire_texte(m.get("home_team") or m.get("homeTeam") or (m.get("teams", {}).get("home") if isinstance(m.get("teams"), dict) else None), "Équipe A").upper()
        ext = lire_texte(m.get("away_team") or m.get("awayTeam") or (m.get("teams", {}).get("away") if isinstance(m.get("teams"), dict) else None), "Équipe B").upper()
        tag = obtenir_hashtag_competition(ligue, dom, ext)
        if not tag: continue

        sc = m.get("score") if isinstance(m.get("score"), dict) else {}
        gl = m.get("goals") if isinstance(m.get("goals"), dict) else {}
        s_dom = int(m.get("home_score") if m.get("home_score") is not None else (sc.get("home") if sc.get("home") is not None else gl.get("home", 0)) or 0)
        s_ext = int(m.get("away_score") if m.get("away_score") is not None else (sc.get("away") if sc.get("away") is not None else gl.get("away", 0)) or 0)

        if mid not in memoire or isinstance(memoire[mid], list):
            anc = memoire.get(mid, []) if isinstance(memoire.get(mid), list) else []
            memoire[mid] = {"start": "START" in anc, "ht": "HT" in anc, "dom": 0, "ext": 0, "posts": []}
        etat = memoire[mid]

        if st in ["1H", "LIVE", "IN_PLAY", "INPROGRESS", "STARTED", "FIRST_HALF", "1ST_HALF"] and not etat["start"]:
            m_deb = obtenir_minute_match(m, st).replace("'", "").replace("+", "")
            if not m_deb or (m_deb.isdigit() and int(m_deb) <= 15):
                publier_facebook(f"⏱️ COUP D'ENVOI | {tag}\n\n🏟️ {dom} vs {ext}\n📊 Score : {dom} 0 - 0 {ext}\n\n📲 Suivez toute la rencontre en direct sur {DIESE}LiveSportTV\n\n{DIESE}Football {DIESE}LiveSportTV {DIESE}Direct")
            etat["start"] = True; changements = True

        if st in ["HT", "HALF_TIME"] and not etat["ht"]:
            publier_facebook(f"⏸️ MI-TEMPS | {tag}\n\nC'est la pause à la mi-temps dans cette rencontre !\n🏟️ {dom} vs {ext}\n📊 Score : {dom} {s_dom} - {s_ext} {ext}\n\n📲 Restez connectés pour la seconde période sur {DIESE}LiveSportTV\n\n{DIESE}Football {DIESE}LiveSportTV {DIESE}MiTemps")
            etat["ht"] = True; changements = True

    if changements:
        with open(FICHIER_MEMOIRE, "w", encoding="utf-8") as f:
            json.dump(memoire, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    verifier_direct()
    
