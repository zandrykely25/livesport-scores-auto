import os, re, json, requests
from datetime import datetime, timezone, timedelta

FB_PAGE_ID = os.environ.get("FB_PAGE_ID")
FB_PAGE_TOKEN = os.environ.get("FB_PAGE_TOKEN")

FICHIER_MEMOIRE = "events_vus.json"
GRAPH_URL = "https:" + "//graph" + chr(46) + "facebook" + chr(46) + "com/v19" + chr(46) + "0"
ESPN_BASE = "https:" + "//site" + chr(46) + "api" + chr(46) + "espn" + chr(46) + "com/apis/site/v2/sports/soccer"
DIESE = "#"
TZ_MADA = timezone(timedelta(hours=3))
RETARD_MAX_MINUTES = 3

LIGUES_ESPN = [
    ("eng.1", "Premier League", "#PREMIERLEAGUE"),
    ("fra.1", "Ligue 1", "#LIGUE1"),
    ("esp.1", "La Liga", "#LALIGA"),
    ("ita.1", "Serie A", "#SERIEA"),
    ("ger.1", "Bundesliga", "#BUNDESLIGA"),
    ("uefa.champions", "UEFA Champions League", "#CHAMPIONSLEAGUE"),
    ("uefa.europa", "UEFA Europa League", "#EUROPALEAGUE"),
    ("uefa.europa.conf", "UEFA Conference League", "#CONFERENCELEAGUE"),
    ("fifa.world", "World Cup", "#WORLDCUP"),
    ("uefa.euro", "Euro Championship", "#EURO"),
    ("caf.nations", "Africa Cup of Nations", "#CAN"),
    ("uefa.nations", "UEFA Nations League", "#NATIONSLEAGUE"),
    ("eng.fa", "FA Cup", "#FACUP"),
    ("esp.copa_del_rey", "Copa del Rey", "#COPADELREY"),
    ("fra.coupe_de_france", "Coupe de France", "#COUPEDEFRANCE"),
]

def maintenant_mada():
    return datetime.now(TZ_MADA)

def extraire_minute(clock_str):
    if not clock_str:
        return None
    m = re.search(r'(\d+)', str(clock_str))
    return int(m.group(1)) if m else None

def evenement_est_frais(minute_ev, minute_match, debut_detection_iso):
    if minute_ev is not None and minute_match is not None:
        if (minute_match - minute_ev) > RETARD_MAX_MINUTES:
            return False
    if debut_detection_iso:
        try:
            dt_detect = datetime.fromisoformat(debut_detection_iso)
            age_minutes = (maintenant_mada() - dt_detect).total_seconds() / 60.0
            if age_minutes > RETARD_MAX_MINUTES:
                return False
        except Exception:
            pass
    return True

def publier_facebook(message):
    if not FB_PAGE_ID or not FB_PAGE_TOKEN:
        print("Identifiants FB manquants.")
        return False
    try:
        r = requests.post(
            f"{GRAPH_URL}/{FB_PAGE_ID}/feed",
            data={"message": message, "access_token": FB_PAGE_TOKEN},
            timeout=15
        )
        print(f"[{maintenant_mada().strftime('%H:%M:%S')} Mada] Publication FB ({r.status_code}) : {r.text[:80]}")
        return r.status_code == 200
    except Exception as e:
        print(f"Erreur envoi FB : {e}")
        return False

def verifier_evenements():
    heure_mada = maintenant_mada()
    date_espn = heure_mada.strftime("%Y%m%d")
    print(f"=== Vérification ESPN [{heure_mada.strftime('%Y-%m-%d %H:%M:%S')} Madagascar] ===")
    
    memoire = json.load(open(FICHIER_MEMOIRE, "r", encoding="utf-8")) if os.path.exists(FICHIER_MEMOIRE) else {}
    changements = False
    matchs_tv = []
    total_direct = 0

    for code_ligue, nom_comp_defaut, tag in LIGUES_ESPN:
        url = f"{ESPN_BASE}/{code_ligue}/scoreboard?dates={date_espn}"
        try:
            r = requests.get(url, timeout=12)
            if r.status_code != 200:
                continue
            data = r.json()
        except Exception as e:
            print(f"Erreur réseau ESPN ({code_ligue}) : {e}")
            continue

        nom_comp = (data.get("leagues") or [{}])[0].get("name") or nom_comp_defaut

        for event in data.get("events", []):
            comp = (event.get("competitions") or [{}])[0]
            status_obj = comp.get("status") or event.get("status") or {}
            type_st = status_obj.get("type") or {}
            state = (type_st.get("state") or "").lower()
            detail_st = (type_st.get("shortDetail") or "").upper()
            clock_display = status_obj.get("displayClock") or detail_st

            if state != "in":
                continue

            total_direct += 1
            mid = f"espn_{event.get('id')}"
            competitors = comp.get("competitors") or []
            home_c = next((c for c in competitors if c.get("homeAway") == "home"), {})
            away_c = next((c for c in competitors if c.get("homeAway") == "away"), {})

            home_team = home_c.get("team") or {}
            away_team = away_c.get("team") or {}
            home_id = str(home_team.get("id") or "")

            dom_nom_tv = home_team.get("displayName") or home_team.get("name") or "Équipe A"
            ext_nom_tv = away_team.get("displayName") or away_team.get("name") or "Équipe B"
            dom = dom_nom_tv.upper()
            ext = ext_nom_tv.upper()

            s_dom = int(home_c.get("score") or 0)
            s_ext = int(away_c.get("score") or 0)

            est_mi_temps = ("HT" in detail_st) or ("HALFTIME" in (type_st.get("name") or "").upper())
            minute_match = extraire_minute(clock_display)

            if est_mi_temps:
                statut_tv, type_tv = "MI-TEMPS", "paused"
            else:
                statut_tv = clock_display if clock_display else "LIVE"
                type_tv = "live"

            details = comp.get("details") or []
            buts_dom, buts_ext = [], []
            evenements_detectes = []

            for idx, ev in enumerate(details):
                ev_type_txt = ((ev.get("type") or {}).get("text") or "").lower()
                is_goal = bool(ev.get("scoringPlay"))
                is_red = bool(ev.get("redCard")) or ("red card" in ev_type_txt)
                is_own_goal = bool(ev.get("ownGoal")) or ("own goal" in ev_type_txt)
                is_penalty = bool(ev.get("penaltyKick")) or ("penalty" in ev_type_txt)

                clock_ev = ((ev.get("clock") or {}).get("displayValue") or "").strip()
                minute_ev = extraire_minute(clock_ev)
                team_ev_id = str((ev.get("team") or {}).get("id") or "")

                athletes = ev.get("athletesInvolved") or []
                joueur_principal = (athletes[0].get("displayName") or "Joueur").strip() if len(athletes) >= 1 else "Joueur"
                passeur = (athletes[1].get("displayName") or "").strip() if len(athletes) >= 2 else ""

                if is_goal:
                    suffixe_tv = " (P)" if is_penalty else (" (CSC)" if is_own_goal else "")
                    txt_but_tv = f"{joueur_principal}{suffixe_tv} {clock_ev}".strip()
                    if team_ev_id == home_id:
                        buts_dom.append(txt_but_tv)
                    else:
                        buts_ext.append(txt_but_tv)

                    equipe_but = dom if team_ev_id == home_id else ext
                    evenements_detectes.append({
                        "kind": "goal",
                        "idx": idx,
                        "joueur": joueur_principal.upper(),
                        "passeur": passeur,
                        "equipe": equipe_but,
                        "clock": clock_ev,
                        "minute": minute_ev,
                        "is_penalty": is_penalty,
                        "is_own_goal": is_own_goal
                    })
                elif is_red:
                    equipe_ev = dom if team_ev_id == home_id else ext
                    evenements_detectes.append({
                        "kind": "red",
                        "idx": idx,
                        "joueur": joueur_principal,
                        "equipe": equipe_ev,
                        "clock": clock_ev,
                        "minute": minute_ev
                    })

            matchs_tv.append({
                "id": mid,
                "competition": nom_comp,
                "status": statut_tv,
                "statusType": type_tv,
                "home": {
                    "name": dom_nom_tv,
                    "logo": home_team.get("logo") or "",
                    "score": s_dom
                },
                "away": {
                    "name": ext_nom_tv,
                    "logo": away_team.get("logo") or "",
                    "score": s_ext
                                },
                "scorersHome": buts_dom,
                "scorersAway": buts_ext
            })

            if mid not in memoire:
                memoire[mid] = {"ht": False, "reds": [], "goals": [], "seen_at": {}}
                changements = True
            etat = memoire[mid]
            etat.setdefault("ht", False)
            etat.setdefault("reds", [])
            etat.setdefault("goals", [])
                        etat.setdefault("seen_at", {})

            if est_mi_temps and not etat["ht"]:
                cle_ht = "ht_time"
                if cle_ht not in etat["seen_at"]:
                    etat["seen_at"][cle_ht] = heure_mada.isoformat()
                    changements = True
                if evenement_est_frais(None, None, etat["seen_at"][cle_ht]):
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
                else:
                    print(f"[Ignoré - Retard > {RETARD_MAX_MINUTES} min] Mi-temps {dom} vs {ext}")
                    etat["ht"] = True
                    changements = True

            for ev in evenements_detectes:
                cle = f"{ev['kind']}_{ev['idx']}_{ev['joueur']}_{ev['minute']}"
                if cle not in etat["seen_at"]:
                    etat["seen_at"][cle] = heure_mada.isoformat()
                    changements = True

                if ev["kind"] == "goal" and cle not in etat["goals"]:
                    if not evenement_est_frais(ev["minute"], minute_match, etat["seen_at"][cle]):
                        print(f"[Ignoré - Retard > {RETARD_MAX_MINUTES} min] But de {ev['joueur']} à {ev['clock']}")
                        etat["goals"].append(cle)
                        changements = True
                        continue

                    tag_special = " (P)" if ev["is_penalty"] else (" (CSC)" if ev["is_own_goal"] else "")
                    min_goal = ev["clock"].replace("'", '"') if ev["clock"] else ""
                    ligne_buteur = f"⚽ {ev['joueur']}{tag_special} {min_goal}".strip()
                    ligne_assist = f"🎯Assist : {ev['passeur']}\n" if (ev["passeur"] and not ev["is_own_goal"] and not ev["is_penalty"]) else ""

                    msg_goal = (
                        f"🔔 GOAL FOR {ev['equipe']} | {tag}\n"
                        f"{ligne_buteur}\n"
                        f"{ligne_assist}"
                        f"🚩 Direct : {dom} {s_dom}-{s_ext} {ext}\n"
                        f"📲 Toute l'actu foot en direct sur {DIESE}LiveSportTV\n\n"
                        f"{DIESE}Football {DIESE}LiveSportTV {DIESE}ButEnDirect"
                    )
                    if publier_facebook(msg_goal):
                        etat["goals"].append(cle)
                        changements = True

                elif ev["kind"] == "red" and cle not in etat["reds"]:
                    if not evenement_est_frais(ev["minute"], minute_match, etat["seen_at"][cle]):
                        print(f"[Ignoré - Retard > {RETARD_MAX_MINUTES} min] Rouge {ev['joueur']} à {ev['clock']}")
                        etat["reds"].append(cle)
                        changements = True
                        continue

                    msg_red = (
                        f"🟥 CARTON ROUGE ! | {tag}\n\n"
                        f"Expulsion dans le camp de {ev['equipe']} !\n"
                        f"👤 Joueur expulsé : {ev['joueur']} ({ev['clock']})\n"
                        f"🚩 Direct : {dom} {s_dom} - {s_ext} {ext}\n\n"
                        f"📲 Toute l'actu foot en direct sur {DIESE}LiveSportTV\n\n"
                        f"{DIESE}Football {DIESE}LiveSportTV {DIESE}CartonRouge"
                    )
                    if publier_facebook(msg_red):
                        etat["reds"].append(cle)
                        changements = True

    print(f"Total matchs en direct trouvés sur ESPN : {total_direct}")

    with open("live_tv.json", "w", encoding="utf-8") as f_tv:
        json.dump({
            "updated_at": heure_mada.isoformat(),
            "matches": matchs_tv
        }, f_tv, indent=2, ensure_ascii=False)

    if len(memoire) > 150:
        cles = list(memoire.keys())[-150:]
        memoire = {k: memoire[k] for k in cles}
        changements = True

    if changements:
        with open(FICHIER_MEMOIRE, "w", encoding="utf-8") as f:
            json.dump(memoire, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    verifier_evenements()
            
