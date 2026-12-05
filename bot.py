import os
import json
import requests
from datetime import datetime, timedelta, timezone

API_KEY = os.environ.get("FOOTBALL_API_KEY")
FB_PAGE_ID = os.environ.get("FB_PAGE_ID")
FB_PAGE_TOKEN = os.environ.get("FB_PAGE_TOKEN")

FICHIER_MEMOIRE = "scores_vus.json"

def charger_memoire():
    if os.path.exists(FICHIER_MEMOIRE):
        try:
            with open(FICHIER_MEMOIRE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return list(data.keys()) if isinstance(data, dict) else data
        except Exception:
            return []
    return []

def sauvegarder_memoire(scores_vus):
    with open(FICHIER_MEMOIRE, "w", encoding="utf-8") as f:
        json.dump(scores_vus, f, indent=2, ensure_ascii=False)

def publier_facebook(message):
    if not FB_PAGE_ID or not FB_PAGE_TOKEN:
        print("Erreur : Identifiants Facebook manquants.")
        return False
    base_fb = "https://" + "graph.facebook.com" + "/v19.0/"
    url = base_fb + str(FB_PAGE_ID) + "/feed"
    payload = {
        "message": message,
        "access_token": FB_PAGE_TOKEN
    }
    try:
        r = requests.post(url, data=payload, timeout=15)
        if r.status_code == 200:
            print("Publication Facebook réussie !")
            return True
        else:
            print(f"Erreur Facebook ({r.status_code}) : {r.text}")
            return False
    except Exception as e:
        print(f"Exception lors de la publication Facebook : {e}")
        return False

def verifier_fins_de_match():
    if not API_KEY:
        print("Erreur : Clé FOOTBALL_API_KEY manquante.")
        return

    maintenant_utc = datetime.now(timezone.utc)
    date_hier = (maintenant_utc - timedelta(days=1)).strftime("%Y-%m-%d")
    date_aujourd_hui = maintenant_utc.strftime("%Y-%m-%d")

    base_api = "https://" + "api.football-data.org" + "/v4/matches"
    url = f"{base_api}?dateFrom={date_hier}&dateTo={date_aujourd_hui}&status=FINISHED"
    headers = {"X-Auth-Token": API_KEY}

    try:
        r = requests.get(url, headers=headers, timeout=15)
        if r.status_code != 200:
            print(f"Erreur API football-data.org ({r.status_code}) : {r.text}")
            return
        data = r.json()
    except Exception as e:
        print(f"Erreur de connexion à football-data.org : {e}")
        return

    matchs = data.get("matches", [])
    print(f"Matchs terminés trouvés : {len(matchs)}")

    scores_vus = charger_memoire()
    nouveaux_ajouts = False

    for match in matchs:
        match_id = str(match.get("id"))
        if match_id in scores_vus:
            continue

        competition = match.get("competition", {}).get("name", "Football")
        tag_comp = "".join(c for c in competition if c.isalnum())

        domicile = match.get("homeTeam", {}).get("shortName") or match.get("homeTeam", {}).get("name")
        exterieur = match.get("awayTeam", {}).get("shortName") or match.get("awayTeam", {}).get("name")

        score_full = match.get("score", {}).get("fullTime", {})
        score_dom = score_full.get("home")
        score_ext = score_full.get("away")

        if score_dom is None or score_ext is None:
            continue

        message = (
            f"🏁 FIN DU MATCH | #{tag_comp}\n"
            f"⚽ {domicile} {score_dom} - {score_ext} {exterieur}\n"
            f"📲 Tous les résultats en direct sur #LiveSportTV\n\n"
            f"#Football #LiveSportTV #Resultats #{tag_comp}"
        )

        print(f"Publication du résultat : {domicile} {score_dom}-{score_ext} {exterieur}")
        if publier_facebook(message):
            scores_vus.append(match_id)
            nouveaux_ajouts = True

    if nouveaux_ajouts:
        sauvegarder_memoire(scores_vus[-300:])

if __name__ == "__main__":
    verifier_fins_de_match()
                
