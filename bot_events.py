import os, json, requests
from datetime import datetime, timezone, timedelta

ESPN_BASE = "https:" + "//site" + chr(46) + "api" + chr(46) + "espn" + chr(46) + "com/apis/site/v2/sports/soccer"
TZ_MADA = timezone(timedelta(hours=3))

LIGUES_ESPN = [
    ("eng.1", "Premier League"),
    ("fra.1", "Ligue 1"),
    ("esp.1", "La Liga"),
    ("ita.1", "Serie A"),
    ("ger.1", "Bundesliga"),
    ("uefa.champions", "UEFA Champions League"),
    ("uefa.europa", "UEFA Europa League"),
    ("uefa.europa.conf", "UEFA Conference League"),
    ("fifa.world", "World Cup"),
    ("uefa.euro", "Euro Championship"),
    ("caf.nations", "Africa Cup of Nations"),
    ("uefa.nations", "UEFA Nations League"),
    ("eng.fa", "FA Cup"),
    ("esp.copa_del_rey", "Copa del Rey"),
    ("fra.coupe_de_france", "Coupe de France"),
]

def maintenant_mada():
    return datetime.now(TZ_MADA)

def mettre_a_jour_tv():
    heure_mada = maintenant_mada()
    print(f"=== Mise à jour Direct TV [{heure_mada.strftime('%Y-%m-%d %H:%M:%S')} Madagascar] ===")

    matchs_tv = []
    total_direct = 0

    for code_ligue, nom_comp_defaut in LIGUES_ESPN:
        url = f"{ESPN_BASE}/{code_ligue}/scoreboard"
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

            s_dom = int(home_c.get("score") or 0)
            s_ext = int(away_c.get("score") or 0)

            est_mi_temps = ("HT" in detail_st) or ("HALFTIME" in (type_st.get("name") or "").upper())

            if est_mi_temps:
                statut_tv, type_tv = "MI-TEMPS", "paused"
            else:
                statut_tv = clock_display if clock_display else "LIVE"
                type_tv = "live"

            details = comp.get("details") or []
            buts_dom, buts_ext = [], []

            for ev in details:
                is_goal = bool(ev.get("scoringPlay"))
                if not is_goal:
                    continue

                ev_type_txt = ((ev.get("type") or {}).get("text") or "").lower()
                is_own_goal = bool(ev.get("ownGoal")) or ("own goal" in ev_type_txt)
                is_penalty = bool(ev.get("penaltyKick")) or ("penalty" in ev_type_txt)

                clock_ev = ((ev.get("clock") or {}).get("displayValue") or "").strip()
                team_ev_id = str((ev.get("team") or {}).get("id") or "")

                athletes = ev.get("athletesInvolved") or []
                joueur_principal = (athletes[0].get("displayName") or "Joueur").strip() if len(athletes) >= 1 else "Joueur"

                suffixe_tv = " (P)" if is_penalty else (" (CSC)" if is_own_goal else "")
                txt_but_tv = f"{joueur_principal}{suffixe_tv} {clock_ev}".strip()
                if team_ev_id == home_id:
                    buts_dom.append(txt_but_tv)
                else:
                    buts_ext.append(txt_but_tv)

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

    print(f"Total matchs en direct trouvés pour la TV : {total_direct}")

    with open("live_tv.json", "w", encoding="utf-8") as f_tv:
        json.dump({
            "updated_at": heure_mada.isoformat(),
            "matches": matchs_tv
        }, f_tv, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    mettre_a_jour_tv()
