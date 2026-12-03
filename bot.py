import os
import json
import requests

API_KEY = os.environ["FOOTBALL_API_KEY"]
PAGE_ID = os.environ["FB_PAGE_ID"]
PAGE_TOKEN = os.environ["FB_PAGE_TOKEN"]

STATE_FILE = "scores_vus.json"

def charger_etat():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def sauvegarder_etat(etat):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(etat, f, ensure_ascii=False, indent=2)

def publier_facebook(message):
    domaine_fb = "graph." + "facebook.com"
    url = f"https://{domaine_fb}/v21.0/{PAGE_ID}/feed"
    payload = {
        "message": message,
        "access_token": PAGE_TOKEN
    }
    reponse = requests.post(url, data=payload)
    print("Statut Facebook:", reponse.status_code, reponse.text)

def verifier_matchs():
    headers = {"X-Auth-Token": API_KEY}
    domaine_foot = "api." + "football-data.org"
    url = f"https://{domaine_foot}/v4/matches"
    reponse = requests.get(url, headers=headers)
    
    if reponse.status_code != 200:
        print("Erreur API Football:", reponse.status_code, reponse.text)
        return

    donnees = reponse.json()
    matchs = donnees.get("matches", [])
    etat = charger_etat()
    modifie = False

    for match in matchs:
        match_id = str(match["id"])
        statut = match["status"]
        competition = match["competition"]["name"]
        domicile = match["homeTeam"]["shortName"] or match["homeTeam"]["name"]
        exterieur = match["awayTeam"]["shortName"] or match["awayTeam"]["name"]
        score_dom = match["score"]["fullTime"]["home"]
        score_ext = match["score"]["fullTime"]["away"]

        if score_dom is None or score_ext is None:
            continue

        cle_actuelle = f"{statut}_{score_dom}_{score_ext}"
        ancien_etat = etat.get(match_id)

        if cle_actuelle == ancien_etat:
            continue

        message = None
        if statut == "IN_PLAY":
            message = (
                f"⚽ BUT EN DIRECT ! ({competition})\n\n"
                f"🏟️ {domicile} {score_dom} - {score_ext} {exterieur}\n\n"
                f"#Football #LiveScore #Direct"
            )
        elif statut == "PAUSED":
            message = (
                f"⏸️ MI-TEMPS ({competition})\n\n"
                f"🏟️ {domicile} {score_dom} - {score_ext} {exterieur}\n\n"
                f"#Football #MiTemps #LiveScore"
            )
        elif statut == "FINISHED":
            message = (
                f"🏁 FIN DU MATCH ({competition})\n\n"
                f"🏟️ {domicile} {score_dom} - {score_ext} {exterieur}\n\n"
                f"#Football #Resultat #ScoreFinal"
            )

        if message:
            publier_facebook(message)
            etat[match_id] = cle_actuelle
            modifie = True

    if modifie:
        sauvegarder_etat(etat)

if __name__ == "__main__":
    verifier_matchs()
  
