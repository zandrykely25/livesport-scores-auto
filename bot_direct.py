import os
import time
import json
import random
import requests
from datetime import datetime
from zoneinfo import ZoneInfo

# --- CONFIGURATION ---
FB_PAGE_ID = os.environ.get("FB_PAGE_ID")
FB_PAGE_TOKEN = os.environ.get("FB_PAGE_TOKEN")
MEMOIRE_FILE = "direct_vus.json"
TZ_MADA = ZoneInfo("Indian/Antananarivo")

# --- GESTION MÉMOIRE ---
def charger_memoire():
    if os.path.exists(MEMOIRE_FILE):
        try:
            with open(MEMOIRE_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            return set()
    return set()

def sauvegarder_memoire(vus):
    with open(MEMOIRE_FILE, "w", encoding="utf-8") as f:
        json.dump(list(vus), f, ensure_ascii=False, indent=2)

# --- VÉRIFICATION SI LES COMPOSITIONS SONT DISPONIBLES SUR ESPN ---
def compositions_disponibles_espn(event_id, league_slug):
    p = chr(46)
    url = f"https://site{p}api{p}espn{p}com/apis/site/v2/sports/soccer/{league_slug}/summary?event={event_id}"
    try:
        r = requests.get(url, timeout=10)
        data = r.json()
        rosters = data.get("rosters", [])
        if len(rosters) >= 2:
            titulaires_h = [pl for pl in rosters[0].get("roster", []) if pl.get("starter")]
            titulaires_a = [pl for pl in rosters[1].get("roster", []) if pl.get("starter")]
            if len(titulaires_h) >= 11 and len(titulaires_a) >= 11:
                return True
    except Exception:
        pass
    return False

# --- PUBLICATION TEXTE FACEBOOK (AVEC COUPE-CIRCUIT ANTI-SPAM) ---
def publier_texte_fb(message):
    if not FB_PAGE_ID or not FB_PAGE_TOKEN:
        print("⚠️ Identifiants Facebook manquants.")
        return "ERROR"

    p = chr(46)
    url = f"https://graph{p}facebook{p}com/v19{p}0/{FB_PAGE_ID}/feed"
    try:
        resp = requests.post(
            url,
            data={"message": message, "access_token": FB_PAGE_TOKEN},
            timeout=20
        )
        if resp.status_code == 200:
            print(f"✅ Coup d'envoi publié (sans compo dispo) : {message.splitlines()[0]}")
            return "OK"
        else:
            print(f"❌ Erreur Facebook ({resp.status_code}) : {resp.text}")
            if "368" in resp.text or "spam" in resp.text.lower() or "limit" in resp.text.lower():
                return "SPAM_LIMIT"
            return "ERROR"
    except Exception as e:
        print(f"❌ Exception Facebook : {e}")
        return "ERROR"

# --- BOUCLE PRINCIPALE ESPN (FILET DE SÉCURITÉ SANS DOUBLON) ---
def main():
    vus = charger_memoire()
    maintenant_mada = datetime.now(TZ_MADA)
    date_str = maintenant_mada.strftime("%Y%m%d")

    nouveaux_publies = 0
    total_en_cours = 0
    ignores_retard = 0
    ignores_compo_ok = 0

    MAX_POSTS_PAR_RUN = 3
    RETARD_MAX_MINUTES = 4.0

    p = chr(46)
    url = f"https://site{p}api{p}espn{p}com/apis/site/v2/sports/soccer/all/scoreboard?dates={date_str}"
    try:
        r = requests.get(url, timeout=15)
        data = r.json()
    except Exception as e:
        print(f"⚠️ Erreur récupération ESPN ({date_str}) : {e}")
        return

    events = data.get("events", [])
    for ev in events:
        event_id = str(ev.get("id", ""))
        cle_ko = f"{event_id}_KO"

        status_obj = ev.get("status", {})
        status_state = status_obj.get("type", {}).get("state", "")
        clock_val = float(status_obj.get("clock", 0) or 0)
        period = int(status_obj.get("period", 0) or 0)

        if status_state != "in":
            continue

        total_en_cours += 1
        if cle_ko in vus:
            continue

        # 1. VERROU ANTI-MATCH PASSÉ (minute > 4 ou 2e mi-temps ou coup d'envoi > 6 min)
        minute_match = clock_val / 60.0 if clock_val > 120 else clock_val
        trop_tard = False

        if period > 1 or minute_match > RETARD_MAX_MINUTES:
            trop_tard = True

        date_match_str = ev.get("date", "")
        if date_match_str and not trop_tard:
            try:
                dt_match = datetime.fromisoformat(date_match_str.replace("Z", "+00:00")).astimezone(TZ_MADA)
                retard_min = (maintenant_mada - dt_match).total_seconds() / 60.0
                if retard_min > 6.0:
                    trop_tard = True
            except Exception:
                pass

        if trop_tard:
            vus.add(cle_ko)
            sauvegarder_memoire(vus)
            ignores_retard += 1
            continue

        comp = ev.get("competitions", [{}])[0]
        league_slug = (
            ev.get("league", {}).get("slug")
            or comp.get("league", {}).get("slug")
            or ev.get("season", {}).get("slug")
            or "all"
        )

        # 2. SI LES COMPOSITIONS EXISTENT -> LAISSER ROBOT 4 PUBLIER LA PHOTO HD
        if compositions_disponibles_espn(event_id, league_slug):
            vus.add(cle_ko)
            sauvegarder_memoire(vus)
            ignores_compo_ok += 1
            continue

        # 3. PLAFOND & PAUSE ANTI-SPAM
        if nouveaux_publies >= MAX_POSTS_PAR_RUN:
            print("⏸️ Plafond de 3 coups d'envoi atteint pour ce cycle.")
            break

        if nouveaux_publies > 0:
            time.sleep(random.randint(25, 45))

        competitors = comp.get("competitors", [])
        home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0] if competitors else {})
        away = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1] if len(competitors) > 1 else {})

        home_name = home.get("team", {}).get("shortDisplayName", home.get("team", {}).get("name", "Domicile"))
        away_name = away.get("team", {}).get("shortDisplayName", away.get("team", {}).get("name", "Extérieur"))

        nom_competition = (
            ev.get("league", {}).get("name")
            or comp.get("league", {}).get("name")
            or ev.get("season", {}).get("slug", "Football").replace("-", " ").title()
        )
        if nom_competition.lower() in ("all", "football", "soccer", ""):
            nom_competition = "Football"

        tag_comp = "#" + "".join(c for c in nom_competition.upper() if c.isalnum())
        heure_mada = maintenant_mada.strftime("%H:%M")

        message = (
            f"🚩 COUP D'ENVOI : {home_name} 🆚 {away_name}\n"
            f"🏆 {tag_comp} | ⏱️ Début du match ({heure_mada} Mada)\n"
            f"📺 Suivez le score et les buts en direct sur #LiveSportTV #Direct #Football"
        )

        statut_fb = publier_texte_fb(message)
        if statut_fb == "OK":
            vus.add(cle_ko)
            sauvegarder_memoire(vus)
            nouveaux_publies += 1
        elif statut_fb == "SPAM_LIMIT":
            print("🛑 Limite anti-spam Facebook détectée : arrêt immédiat.")
            break

    print(f"📊 Bilan Robot 2 : {total_en_cours} en cours | {ignores_retard} passés ignorés | {ignores_compo_ok} laissés à Robot 4 | {nouveaux_publies} publiés.")

if __name__ == "__main__":
    main()

