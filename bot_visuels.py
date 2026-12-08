import os, re, io, json, time, random, requests
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageFont

FB_PAGE_ID = os.environ.get("FB_PAGE_ID")
FB_PAGE_TOKEN = os.environ.get("FB_PAGE_TOKEN")

FICHIER_MEMOIRE = "visuels_vus.json"
GRAPH_URL = "https:" + "//graph" + chr(46) + "facebook" + chr(46) + "com/v19" + chr(46) + "0"
ESPN_BASE = "https:" + "//site" + chr(46) + "api" + chr(46) + "espn" + chr(46) + "com/apis/site/v2/sports/soccer"
DIESE = "#"
TZ_MADA = timezone(timedelta(hours=3))
RETARD_MAX_MINUTES = 5
MAX_POSTS_PAR_RUN = 2

MOTS_EXCLUS = [
    "u15", "u16", "u17", "u18", "u19", "u20", "u21", "u23", "youth", "junior",
    "women", "féminine", "feminine", "femenina", "frauen", "femminile", "wsl",
    "reserve", "reserves", "ii", "b team", "primavera",
    "league one", "league two", "national league", "national 2", "national 3",
    "3. liga", "regionalliga", "serie c", "serie d", "primera federacion", "segunda federacion",
    "third division", "fourth division", "3rd division", "4th division",
    "friendly", "amical", "club friendlies", "oberliga", "non league"
]

FUSEAUX_PAYS = {
    "england": "Europe/London", "united kingdom": "Europe/London", "scotland": "Europe/London",
    "wales": "Europe/London", "ireland": "Europe/Dublin", "portugal": "Europe/Lisbon",
    "france": "Europe/Paris", "spain": "Europe/Madrid", "italy": "Europe/Rome",
    "germany": "Europe/Berlin", "netherlands": "Europe/Amsterdam", "belgium": "Europe/Brussels",
    "switzerland": "Europe/Zurich", "austria": "Europe/Vienna", "poland": "Europe/Warsaw",
    "denmark": "Europe/Copenhagen", "sweden": "Europe/Stockholm", "norway": "Europe/Oslo",
    "czech republic": "Europe/Prague", "czechia": "Europe/Prague", "croatia": "Europe/Zagreb",
    "serbia": "Europe/Belgrade", "hungary": "Europe/Budapest", "slovakia": "Europe/Bratislava",
    "greece": "Europe/Athens", "turkey": "Europe/Istanbul", "romania": "Europe/Bucharest",
    "bulgaria": "Europe/Sofia", "ukraine": "Europe/Kyiv", "russia": "Europe/Moscow",
    "morocco": "Africa/Casablanca", "algeria": "Africa/Algiers", "tunisia": "Africa/Tunis",
    "egypt": "Africa/Cairo", "south africa": "Africa/Johannesburg", "nigeria": "Africa/Lagos",
    "senegal": "Africa/Dakar", "ivory coast": "Africa/Abidjan", "cameroon": "Africa/Douala",
    "saudi arabia": "Asia/Riyadh", "united arab emirates": "Asia/Dubai", "qatar": "Asia/Qatar",
    "japan": "Asia/Tokyo", "south korea": "Asia/Seoul", "australia": "Australia/Sydney",
    "brazil": "America/Sao_Paulo", "argentina": "America/Argentina/Buenos_Aires",
    "colombia": "America/Bogota", "chile": "America/Santiago", "mexico": "America/Mexico_City",
    "usa": "America/New_York", "united states": "America/New_York", "canada": "America/Toronto"
}

def competition_est_autorisee(nom_comp, slug_comp):
    texte = f"{nom_comp} {slug_comp}".lower()
    if any(mot in texte for mot in MOTS_EXCLUS):
        return False
    if re.search(r'\.(3|4|5|6)$', slug_comp.lower()):
        return False
    return True

def maintenant_mada():
    return datetime.now(TZ_MADA)
def charger_police(taille, gras=True):
    chemins = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if gras else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
    ]
    for p in chemins:
        if os.path.exists(p):
            return ImageFont.truetype(p, taille)
    return ImageFont.load_default()

def telecharger_logo(url, taille=(150, 150)):
    if not url:
        return None
    try:
        r = requests.get(url, timeout=10)
        if r.status_code == 200:
            img = Image.open(io.BytesIO(r.content)).convert("RGBA")
            img.thumbnail(taille, Image.Resampling.LANCZOS)
            return img
    except Exception:
        pass
    return None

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
            if (maintenant_mada() - dt_detect).total_seconds() / 60.0 > RETARD_MAX_MINUTES:
                return False
        except Exception:
            pass
    return True

def publier_photo_facebook(chemin_image, legende):
    if not FB_PAGE_ID or not FB_PAGE_TOKEN:
        print("Identifiants FB manquants.")
        return "ERROR"
    try:
        with open(chemin_image, "rb") as img_file:
            r = requests.post(
                f"{GRAPH_URL}/{FB_PAGE_ID}/photos",
                data={"caption": legende, "access_token": FB_PAGE_TOKEN},
                files={"source": img_file},
                timeout=25
            )
        print(f"[{maintenant_mada().strftime('%H:%M:%S')}] Photo FB ({r.status_code}) : {r.text[:90]}")
        if r.status_code == 200:
            return "OK"
        if "368" in r.text or "spam" in r.text.lower() or "limit" in r.text.lower():
            return "SPAM_LIMIT"
        return "ERROR"
    except Exception as e:
        print(f"Erreur publication photo FB : {e}")
        return "ERROR"

def extraire_stats_espn(event_id, code_ligue, home_id, away_id):
    url = f"{ESPN_BASE}/{code_ligue}/summary?event={event_id}"
    stats = {"poss_h": None, "poss_a": None, "shots_h": None, "shots_a": None, "sot_h": None, "sot_a": None}
    try:
        r = requests.get(url, timeout=10)
        if r.status_code != 200:
            return stats
        data = r.json()
        for ts in (data.get("boxscore") or {}).get("teams") or []:
            tid = str((ts.get("team") or {}).get("id") or "")
            is_home = (tid == str(home_id))
            for st in (ts.get("statistics") or []):
                sname = (st.get("name") or "").lower()
                sval = str(st.get("displayValue") or "").strip()
                if not sval or sval == "-":
                    continue
                if "possession" in sname:
                    stats["poss_h" if is_home else "poss_a"] = sval if "%" in sval else f"{sval}%"
                elif sname in ("totalshots", "shots"):
                    stats["shots_h" if is_home else "shots_a"] = sval
                elif sname in ("shotsontarget", "shotsongoal"):
                    stats["sot_h" if is_home else "sot_a"] = sval
    except Exception:
        pass
    return stats
def generer_visuel_score(dom_nom, ext_nom, s_dom, s_ext, statut_txt, logo_dom_url, logo_ext_url, buts_dom, buts_ext, stats=None, rouges_dom=0, rouges_ext=0, sortie="score_hd.png"):
    L, H = 1200, 520
    img = Image.new("RGB", (L, H), (28, 22, 24))
    draw = ImageDraw.Draw(img)

    for x in range(L):
        ratio = x / L
        r = int(58 * (1 - ratio) + 34 * ratio)
        g = int(34 * (1 - ratio) + 46 * ratio)
        b = int(38 * (1 - ratio) + 34 * ratio)
        draw.line([(x, 0), (x, H)], fill=(r, g, b))

    p_badge = charger_police(18, True)
    draw.text((L // 2, 24), "LIVE SPORT TV • DIRECT", fill=(210, 210, 210), font=p_badge, anchor="mm")

    logo_d = telecharger_logo(logo_dom_url, (145, 145))
    logo_e = telecharger_logo(logo_ext_url, (145, 145))
    if logo_d:
        img.paste(logo_d, (215 - logo_d.width // 2, 115 - logo_d.height // 2), logo_d)
    if logo_e:
        img.paste(logo_e, (985 - logo_e.width // 2, 115 - logo_e.height // 2), logo_e)

    p_score = charger_police(76, True)
    p_chrono = charger_police(30, True)
    p_equipe = charger_police(30, True)
    p_buteur = charger_police(24, False)

    draw.text((L // 2, 105), f"{s_dom} - {s_ext}", fill=(255, 255, 255), font=p_score, anchor="mm")
    draw.text((L // 2, 168), statut_txt, fill=(235, 110, 110), font=p_chrono, anchor="mm")

    draw.text((215, 220), dom_nom[:22], fill=(255, 255, 255), font=p_equipe, anchor="mm")
    draw.text((985, 220), ext_nom[:22], fill=(255, 255, 255), font=p_equipe, anchor="mm")

    if rouges_dom > 0:
        for i in range(min(rouges_dom, 3)):
            draw.rounded_rectangle([200 + i * 18, 244, 212 + i * 18, 262], radius=2, fill=(235, 45, 55))
    if rouges_ext > 0:
        for i in range(min(rouges_ext, 3)):
            draw.rounded_rectangle([970 + i * 18, 244, 982 + i * 18, 262], radius=2, fill=(235, 45, 55))

    draw.ellipse([(L // 2 - 16, 272), (L // 2 + 16, 304)], fill=(46, 204, 113))
    draw.ellipse([(L // 2 - 7, 281), (L // 2 + 7, 295)], fill=(25, 35, 25))

    def dessiner_buteurs(liste, x_pos, align):
        y = 288
        for item in liste[:3]:
            draw.text((x_pos, y), item, fill=(225, 225, 225), font=p_buteur, anchor=align)
            y += 38
        if len(liste) > 3:
            draw.text((x_pos, y), f"+{len(liste) - 3} goals", fill=(180, 180, 180), font=p_buteur, anchor=align)

    dessiner_buteurs(buts_dom, L // 2 - 42, "rm")
    dessiner_buteurs(buts_ext, L // 2 + 42, "lm")

    if stats:
        lignes_st = []
        if stats.get("poss_h") and stats.get("poss_a"):
            lignes_st.append((stats["poss_h"], "POSSESSION", stats["poss_a"]))
        if stats.get("shots_h") and stats.get("shots_a"):
            th = f"{stats['shots_h']} ({stats['sot_h']})" if stats.get("sot_h") else stats["shots_h"]
            ta = f"{stats['shots_a']} ({stats['sot_a']})" if stats.get("sot_a") else stats["shots_a"]
            lignes_st.append((th, "TIRS (CADRÉS)", ta))

        if lignes_st:
            p_st = charger_police(20, True)
            y_st = H - 30 - (len(lignes_st) - 1) * 28
            for vh, lbl, va in lignes_st:
                draw.text((L // 2 - 110, y_st), str(vh), fill=(255, 255, 255), font=p_st, anchor="rm")
                draw.text((L // 2, y_st), lbl, fill=(180, 210, 195), font=p_st, anchor="mm")
                draw.text((L // 2 + 110, y_st), str(va), fill=(255, 255, 255), font=p_st, anchor="lm")
                y_st += 28

    img.save(sortie, "PNG", quality=95)
    return sortie
def extraire_compositions_espn(event_id, code_ligue):
    url = f"{ESPN_BASE}/{code_ligue}/summary?event={event_id}"
    try:
        r = requests.get(url, timeout=12)
        if r.status_code != 200:
            return None
        data = r.json()
        rosters = data.get("rosters") or []
        if len(rosters) < 2:
            return None

        resultat = {}
        for team_roster in rosters:
            cote = team_roster.get("homeAway")
            formation = team_roster.get("formation") or "4-3-3"
            titulaires = []
            for entry in (team_roster.get("roster") or []):
                if entry.get("starter"):
                    ath = entry.get("athlete") or {}
                    nom_court = ath.get("shortName") or ath.get("displayName") or "Joueur"
                    num = str(entry.get("jersey") or "")
                    pos = ((entry.get("position") or {}).get("abbreviation") or "").upper()
                    place = entry.get("formationPlace")
                    titulaires.append({
                        "nom": nom_court.split()[-1][:14],
                        "num": num,
                        "pos": pos,
                        "place": int(place) if str(place).isdigit() else 99
                    })
            titulaires.sort(key=lambda x: x["place"])
            if len(titulaires) >= 11:
                resultat[cote] = {"formation": formation, "joueurs": titulaires[:11]}
        return resultat if ("home" in resultat and "away" in resultat) else None
    except Exception:
        return None

def dessiner_un_terrain(img, draw, x0, y0, w, h, nom_equipe, formation, joueurs, logo_img, couleur_maillot):
    nb_bandes = 8
    bande_h = h / nb_bandes
    for i in range(nb_bandes):
        c = (24, 115, 52) if i % 2 == 0 else (30, 132, 60)
        draw.rectangle([x0, int(y0 + i * bande_h), x0 + w, int(y0 + (i + 1) * bande_h)], fill=c)

    m = 22
    draw.rectangle([x0 + m, y0 + m, x0 + w - m, y0 + h - m], outline=(240, 240, 240), width=3)
    draw.line([(x0 + m, y0 + h // 2), (x0 + w - m, y0 + h // 2)], fill=(240, 240, 240), width=2)
    draw.ellipse([(x0 + w // 2 - 48, y0 + h // 2 - 48), (x0 + w // 2 + 48, y0 + h // 2 + 48)], outline=(240, 240, 240), width=2)
    draw.rectangle([x0 + w // 2 - 110, y0 + m, x0 + w // 2 + 110, y0 + m + 75], outline=(240, 240, 240), width=2)
    draw.rectangle([x0 + w // 2 - 110, y0 + h - m - 75, x0 + w // 2 + 110, y0 + h - m], outline=(240, 240, 240), width=2)

    p_titre = charger_police(24, True)
    p_form = charger_police(19, True)
    draw.rectangle([x0, y0 - 52, x0 + w, y0], fill=(15, 23, 42))
    draw.text((x0 + 18, y0 - 26), nom_equipe[:20], fill=(255, 255, 255), font=p_titre, anchor="lm")
    draw.text((x0 + w - 18, y0 - 26), formation, fill=(250, 204, 21), font=p_form, anchor="rm")

    if logo_img:
        lg = logo_img.copy()
        lg.thumbnail((64, 64), Image.Resampling.LANCZOS)
        img.paste(lg, (x0 + 14, y0 + h - lg.height - 14), lg)

    lignes_tactiques = [int(x) for x in re.findall(r'\d+', formation)]
    if sum(lignes_tactiques) != 10:
        lignes_tactiques = [4, 3, 3]

    groupes = [[joueurs[0]]]
    idx = 1
    for nb in lignes_tactiques:
        groupes.append(joueurs[idx:idx + nb])
        idx += nb

    p_num = charger_police(20, True)
    p_nom = charger_police(16, True)
    nb_lignes = len(groupes)

    for li, grp in enumerate(groupes):
        ratio_y = 0.88 - (li / max(1, nb_lignes - 1)) * 0.74
        cy = int(y0 + ratio_y * h)
        count = len(grp)
        for ji, j in enumerate(grp):
            cx = int(x0 + ((ji + 1) / (count + 1)) * w)
            draw.ellipse([(cx - 24, cy - 24), (cx + 24, cy + 24)], fill=couleur_maillot, outline=(250, 204, 21), width=3)
            draw.text((cx, cy), j["num"] or "•", fill=(255, 255, 255), font=p_num, anchor="mm")
            nom_j = j["nom"]
            bbox = draw.textbbox((0, 0), nom_j, font=p_nom)
            tw = (bbox[2] - bbox[0]) + 14
            draw.rounded_rectangle([cx - tw // 2, cy + 27, cx + tw // 2, cy + 48], radius=6, fill=(10, 15, 28))
            draw.text((cx, cy + 37), nom_j, fill=(255, 255, 255), font=p_nom, anchor="mm")

def generer_visuel_formations(comp_nom, dom_nom, ext_nom, logo_dom_url, logo_ext_url, compos, sortie="formations_hd.png"):
    L, H = 1400, 880
    img = Image.new("RGB", (L, H), (11, 17, 32))
    draw = ImageDraw.Draw(img)

    draw.rectangle([0, 0, L, 115], fill=(15, 23, 55))
    p_top = charger_police(34, True)
    p_sub = charger_police(22, False)
    draw.text((L // 2, 42), "COMPOSITIONS OFFICIELLES • COUP D'ENVOI", fill=(250, 204, 21), font=p_top, anchor="mm")
    draw.text((L // 2, 84), f"{comp_nom.upper()} — {dom_nom} vs {ext_nom}", fill=(226, 232, 240), font=p_sub, anchor="mm")

    logo_d = telecharger_logo(logo_dom_url, (85, 85))
    logo_e = telecharger_logo(logo_ext_url, (85, 85))
    if logo_d:
        img.paste(logo_d, (45, 15), logo_d)
    if logo_e:
        img.paste(logo_e, (L - 45 - logo_e.width, 15), logo_e)

    dessiner_un_terrain(img, draw, 40, 185, 635, 655, dom_nom, compos["home"]["formation"], compos["home"]["joueurs"], logo_d, (29, 78, 216))
    dessiner_un_terrain(img, draw, 725, 185, 635, 655, ext_nom, compos["away"]["formation"], compos["away"]["joueurs"], logo_e, (185, 28, 28))

    img.save(sortie, "PNG", quality=95)
    return sortie

def generer_visuel_programme(matchs_jour, date_fr, sortie="programme_hd.png"):
    nb = min(len(matchs_jour), 8)
    L = 1200
    H = 220 + nb * 115
    img = Image.new("RGB", (L, H), (13, 19, 36))
    draw = ImageDraw.Draw(img)

    draw.rectangle([0, 0, L, 130], fill=(23, 37, 84))
    p_titre = charger_police(38, True)
    p_date = charger_police(22, False)
    draw.text((L // 2, 46), "PROGRAMME FOOT DU JOUR • LIVE SPORT TV", fill=(250, 204, 21), font=p_titre, anchor="mm")
    draw.text((L // 2, 92), f"{date_fr} • Coup d'envoi des matchs", fill=(226, 232, 240), font=p_date, anchor="mm")

    p_comp = charger_police(16, True)
    p_team = charger_police(24, True)
    p_heure = charger_police(26, True)

    y = 155
    for m in matchs_jour[:8]:
        draw.rounded_rectangle([45, y, L - 45, y + 96], radius=14, fill=(30, 41, 59), outline=(51, 65, 85), width=2)
        draw.text((L // 2, y + 18), m["comp"].upper(), fill=(148, 163, 184), font=p_comp, anchor="mm")

        ld = telecharger_logo(m["logo_dom"], (64, 64))
        le = telecharger_logo(m["logo_ext"], (64, 64))
        if ld:
            img.paste(ld, (70, y + 20), ld)
        if le:
            img.paste(le, (L - 70 - le.width, y + 20), le)

        draw.text((L // 2 - 115, y + 58), m["dom"][:19], fill=(255, 255, 255), font=p_team, anchor="rm")
        draw.rounded_rectangle([L // 2 - 85, y + 36, L // 2 + 85, y + 80], radius=10, fill=(220, 38, 38))
        draw.text((L // 2, y + 58), m["heure_match"], fill=(255, 255, 255), font=p_heure, anchor="mm")
        draw.text((L // 2 + 115, y + 58), m["ext"][:19], fill=(255, 255, 255), font=p_team, anchor="lm")
        y += 112

    p_foot = charger_police(18, True)
    draw.text((L // 2, H - 30), "Suivez tous les matchs en direct vidéo sur la page Live Sport TV", fill=(250, 204, 21), font=p_foot, anchor="mm")
    img.save(sortie, "PNG", quality=95)
    return sortie
def formater_heure_locale_stade(event, comp, code_ligue):
    date_iso = event.get("date") or ""
    try:
        dt_utc = datetime.fromisoformat(date_iso.replace("Z", "+00:00"))
    except Exception:
        return "À venir", None

    venue = comp.get("venue") or {}
    pays = ((venue.get("address") or {}).get("country") or "").strip().lower()
    tz_name = FUSEAUX_PAYS.get(pays)

    if not tz_name:
        prefixe = (code_ligue.split(".")[0] or "").lower()
        mapping_ligue = {
            "eng": "Europe/London", "sco": "Europe/London", "por": "Europe/Lisbon",
            "fra": "Europe/Paris", "esp": "Europe/Madrid", "ita": "Europe/Rome",
            "ger": "Europe/Berlin", "ned": "Europe/Amsterdam", "bel": "Europe/Brussels",
            "tur": "Europe/Istanbul", "gre": "Europe/Athens", "sau": "Asia/Riyadh",
            "bra": "America/Sao_Paulo", "arg": "America/Argentina/Buenos_Aires",
            "mex": "America/Mexico_City", "usa": "America/New_York"
        }
        tz_name = mapping_ligue.get(prefixe, "Europe/Paris")

    try:
        dt_local = dt_utc.astimezone(ZoneInfo(tz_name))
    except Exception:
        dt_local = dt_utc
    return dt_local.strftime("%Hh%M"), dt_utc

def executer_robot_visuels():
    heure_mada = maintenant_mada()
    dates_a_verifier = [
        (heure_mada - timedelta(days=1)).strftime("%Y%m%d"),
        heure_mada.strftime("%Y%m%d")
    ]
    date_cle = heure_mada.strftime("%Y-%m-%d")
    print(f"=== Robot 4 Visuels HD [{heure_mada.strftime('%Y-%m-%d %H:%M:%S')}] ===")

    memoire = json.load(open(FICHIER_MEMOIRE, "r", encoding="utf-8")) if os.path.exists(FICHIER_MEMOIRE) else {}
    memoire.setdefault("programmes_publies", [])
    memoire.setdefault("matchs", {})
    changements = False
    posts_ce_cycle = 0
    stop_spam = False

    matchs_a_venir = []
    events = []
    seen_ids = set()

    for d_str in dates_a_verifier:
        url = f"{ESPN_BASE}/all/scoreboard?dates={d_str}"
        try:
            r = requests.get(url, timeout=15)
            if r.status_code != 200:
                continue
            for ev in (r.json().get("events") or []):
                eid = str(ev.get("id") or "")
                if eid and eid not in seen_ids:
                    seen_ids.add(eid)
                    events.append(ev)
        except Exception as e:
            print(f"Erreur réseau ESPN ({d_str}) : {e}")

    for event in events:
        if stop_spam:
            break

        event_id = str(event.get("id") or "")
        mid = f"espn_{event_id}"
        comp = (event.get("competitions") or [{}])[0]

        code_ligue = (
            (event.get("league") or {}).get("slug")
            or (comp.get("league") or {}).get("slug")
            or (event.get("season") or {}).get("slug")
            or "all"
        )
        nom_comp = (
            (event.get("league") or {}).get("name")
            or (comp.get("league") or {}).get("name")
            or code_ligue.replace("-", " ").replace(".", " ").title()
        )
        if nom_comp.lower() in ("all", "football", "soccer", ""):
            nom_comp = "Football"

        if not competition_est_autorisee(nom_comp, code_ligue):
            continue

        tag = "#" + "".join(c for c in nom_comp.upper() if c.isalnum())
        if len(tag) <= 1:
            tag = "#FOOTBALL"

        status_obj = comp.get("status") or event.get("status") or {}
        type_st = status_obj.get("type") or {}
        state = (type_st.get("state") or "").lower()
        detail_st = (type_st.get("shortDetail") or "").upper()
        clock_display = status_obj.get("displayClock") or detail_st

        competitors = comp.get("competitors") or []
        home_c = next((c for c in competitors if c.get("homeAway") == "home"), {})
        away_c = next((c for c in competitors if c.get("homeAway") == "away"), {})
        home_team = home_c.get("team") or {}
        away_team = away_c.get("team") or {}
        home_id = str(home_team.get("id") or "")
        away_id = str(away_team.get("id") or "")

        dom_nom = home_team.get("displayName") or home_team.get("name") or "Équipe A"
        ext_nom = away_team.get("displayName") or away_team.get("name") or "Équipe B"
        logo_dom = home_team.get("logo") or ""
        logo_ext = away_team.get("logo") or ""

        if state == "pre":
            h_str, dt_u = formater_heure_locale_stade(event, comp, code_ligue)
            if dt_u and 0 <= (dt_u - datetime.now(timezone.utc)).total_seconds() <= 86400:
                matchs_a_venir.append({
                    "comp": nom_comp,
                    "tag": tag,
                    "dom": dom_nom,
                    "ext": ext_nom,
                    "logo_dom": logo_dom,
                    "logo_ext": logo_ext,
                    "heure_match": h_str,
                    "dt": dt_u
                })
            continue

        if state != "in":
            continue
        s_dom = int(home_c.get("score") or 0)
        s_ext = int(away_c.get("score") or 0)
        est_mi_temps = ("HT" in detail_st) or ("HALFTIME" in (type_st.get("name") or "").upper())
        minute_match = extraire_minute(clock_display)
        statut_img = "MI-TEMPS" if est_mi_temps else (clock_display or "DIRECT")

        if mid not in memoire["matchs"]:
            memoire["matchs"][mid] = {"lineup": False, "ht": False, "goals": [], "seen_at": {}}
            changements = True
        etat = memoire["matchs"][mid]
        etat.setdefault("lineup", False)
        etat.setdefault("ht", False)
        etat.setdefault("goals", [])
        etat.setdefault("seen_at", {})

        if not etat["lineup"]:
            if "kickoff_time" not in etat["seen_at"]:
                etat["seen_at"]["kickoff_time"] = heure_mada.isoformat()
                changements = True
            if evenement_est_frais(0, minute_match, etat["seen_at"]["kickoff_time"]):
                if posts_ce_cycle < MAX_POSTS_PAR_RUN:
                    compos = extraire_compositions_espn(event_id, code_ligue)
                    if compos:
                        if posts_ce_cycle > 0:
                            time.sleep(random.randint(30, 50))
                        img_path = generer_visuel_formations(nom_comp, dom_nom, ext_nom, logo_dom, logo_ext, compos)
                        legende_ko = (
                            f"⚔️ COUP D'ENVOI & COMPOSITIONS | {tag}\n"
                            f"🏟️ {dom_nom.upper()} vs {ext_nom.upper()}\n"
                            f"📋 {compos['home']['formation']} vs {compos['away']['formation']}\n"
                            f"🚩Live Direct {DIESE}LiveSportTV"
                        )
                        res = publier_photo_facebook(img_path, legende_ko)
                        if res == "OK":
                            etat["lineup"] = True
                            changements = True
                            posts_ce_cycle += 1
                        elif res == "SPAM_LIMIT":
                            stop_spam = True
            else:
                etat["lineup"] = True
                changements = True

        details = comp.get("details") or []
        buts_dom_img, buts_ext_img = [], []
        nouveaux_buts = []
        rouges_dom, rouges_ext = 0, 0

        for idx, ev in enumerate(details):
            ev_type_txt = ((ev.get("type") or {}).get("text") or "").lower()
            team_ev_id = str((ev.get("team") or {}).get("id") or "")
            if bool(ev.get("redCard")) or ("red card" in ev_type_txt):
                if team_ev_id == home_id:
                    rouges_dom += 1
                else:
                    rouges_ext += 1
                continue

            if not ev.get("scoringPlay"):
                continue

            is_own_goal = bool(ev.get("ownGoal")) or ("own goal" in ev_type_txt)
            is_penalty = bool(ev.get("penaltyKick")) or ("penalty" in ev_type_txt)
            clock_ev = ((ev.get("clock") or {}).get("displayValue") or "").strip()
            minute_ev = extraire_minute(clock_ev)

            athletes = ev.get("athletesInvolved") or []
            buteur_complet = (athletes[0].get("displayName") or "Buteur").strip() if len(athletes) >= 1 else "Buteur"
            buteur_court = (athletes[0].get("shortName") or buteur_complet).strip() if len(athletes) >= 1 else "Buteur"
            passeur = (athletes[1].get("displayName") or "").strip() if len(athletes) >= 2 else ""

            suffixe = " (Pen.)" if is_penalty else (" (CSC)" if is_own_goal else "")
            ligne_img = f"{buteur_court} {clock_ev}{suffixe}".strip()
            if team_ev_id == home_id:
                buts_dom_img.append(ligne_img)
            else:
                buts_ext_img.append(ligne_img)

            nom_famille = buteur_complet.split()[-1].upper()
            cle_goal = f"g_{nom_famille}_{s_dom}_{s_ext}"
            nouveaux_buts.append({
                "cle": cle_goal,
                "buteur_tag": nom_famille,
                "passeur": passeur,
                "minute": minute_ev,
                "is_penalty": is_penalty,
                "is_own_goal": is_own_goal
            })

        stats_match = None
        besoin_visuel_score = (
            any(b["cle"] not in etat["goals"] for b in nouveaux_buts)
            or (est_mi_temps and not etat["ht"])
        )
        if besoin_visuel_score and posts_ce_cycle < MAX_POSTS_PAR_RUN and not stop_spam:
            stats_match = extraire_stats_espn(event_id, code_ligue, home_id, away_id)

        for b in nouveaux_buts:
            if stop_spam:
                break
            if b["cle"] not in etat["seen_at"]:
                etat["seen_at"][b["cle"]] = heure_mada.isoformat()
                changements = True
            if b["cle"] not in etat["goals"]:
                if not evenement_est_frais(b["minute"], minute_match, etat["seen_at"][b["cle"]]):
                    print(f"[Ignoré > {RETARD_MAX_MINUTES} min] Visuel but {b['buteur_tag']}")
                    etat["goals"].append(b["cle"])
                    changements = True
                    continue

                if posts_ce_cycle >= MAX_POSTS_PAR_RUN:
                    break
                if posts_ce_cycle > 0:
                    time.sleep(random.randint(30, 50))

                img_score = generer_visuel_score(
                    dom_nom, ext_nom, s_dom, s_ext, statut_img,
                    logo_dom, logo_ext, buts_dom_img, buts_ext_img,
                    stats=stats_match, rouges_dom=rouges_dom, rouges_ext=rouges_ext
                )
                ligne_assist = f"🎯Assist {b['passeur']}\n" if (b["passeur"] and not b["is_own_goal"] and not b["is_penalty"]) else ""
                legende_but = (
                    f"⚽Goal for {b['buteur_tag']} | {tag}\n"
                    f"{ligne_assist}"
                    f"🚩Live Direct {DIESE}LiveSportTV"
                )
                res = publier_photo_facebook(img_score, legende_but)
                if res == "OK":
                    etat["goals"].append(b["cle"])
                    changements = True
                    posts_ce_cycle += 1
                elif res == "SPAM_LIMIT":
                    stop_spam = True

        if est_mi_temps and not etat["ht"] and not stop_spam:
            if "ht_time" not in etat["seen_at"]:
                etat["seen_at"]["ht_time"] = heure_mada.isoformat()
                changements = True
            if evenement_est_frais(None, None, etat["seen_at"]["ht_time"]):
                if posts_ce_cycle < MAX_POSTS_PAR_RUN:
                    if posts_ce_cycle > 0:
                        time.sleep(random.randint(30, 50))
                    img_ht = generer_visuel_score(
                        dom_nom, ext_nom, s_dom, s_ext, "MI-TEMPS",
                        logo_dom, logo_ext, buts_dom_img, buts_ext_img,
                        stats=stats_match, rouges_dom=rouges_dom, rouges_ext=rouges_ext
                    )
                    legende_ht = (
                        f"⏸️ MI-TEMPS : {dom_nom.upper()} {s_dom}-{s_ext} {ext_nom.upper()} | {tag}\n"
                        f"🚩Live Direct {DIESE}LiveSportTV"
                    )
                    res = publier_photo_facebook(img_ht, legende_ht)
                    if res == "OK":
                        etat["ht"] = True
                        changements = True
                        posts_ce_cycle += 1
                    elif res == "SPAM_LIMIT":
                        stop_spam = True
            else:
                etat["ht"] = True
                changements = True

    if matchs_a_venir and date_cle not in memoire["programmes_publies"] and posts_ce_cycle < MAX_POSTS_PAR_RUN and not stop_spam:
        matchs_a_venir.sort(key=lambda x: x["dt"])
        img_prog = generer_visuel_programme(matchs_a_venir, date_cle)
        lignes_txt = [f"⏰ {m['heure_match']} — {m['dom']} vs {m['ext']} ({m['tag']})" for m in matchs_a_venir[:8]]
        legende_prog = (
            f"📅 GRANDS MATCHS DU JOUR ({date_cle})\n\n"
            + "\n".join(lignes_txt)
            + f"\n\n🚩Live Direct {DIESE}LiveSportTV {DIESE}Football"
        )
        if publier_photo_facebook(img_prog, legende_prog) == "OK":
            memoire["programmes_publies"].append(date_cle)
            changements = True

        matchs_en_cours = sum(1 for e in events if ((e.get("competitions") or [{}])[0].get("status") or e.get("status") or {}).get("type", {}).get("state", "").lower() == "in")
    print(f"📊 Bilan Robot 4 : {len(events)} matchs analysés | {len(matchs_a_venir)} à venir (24h) | {matchs_en_cours} en direct | {posts_ce_cycle} publié(s).")

    if len(memoire["matchs"]) > 150:
        cles = list(memoire["matchs"].keys())[-150:]
        memoire["matchs"] = {k: memoire["matchs"][k] for k in cles}
        changements = True

    if changements:
        with open(FICHIER_MEMOIRE, "w", encoding="utf-8") as f:
            json.dump(memoire, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    executer_robot_visuels()
