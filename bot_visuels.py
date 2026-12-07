import os, re, io, json, requests
from datetime import datetime, timezone, timedelta
from PIL import Image, ImageDraw, ImageFont

FB_PAGE_ID = os.environ.get("FB_PAGE_ID")
FB_PAGE_TOKEN = os.environ.get("FB_PAGE_TOKEN")

FICHIER_MEMOIRE = "visuels_vus.json"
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
        return False
    try:
        with open(chemin_image, "rb") as img_file:
            r = requests.post(
                f"{GRAPH_URL}/{FB_PAGE_ID}/photos",
                data={"caption": legende, "access_token": FB_PAGE_TOKEN},
                files={"source": img_file},
                timeout=25
            )
        print(f"[{maintenant_mada().strftime('%H:%M:%S')} Mada] Photo FB ({r.status_code}) : {r.text[:90]}")
        return r.status_code == 200
    except Exception as e:
        print(f"Erreur publication photo FB : {e}")
        return False
def generer_visuel_score(dom_nom, ext_nom, s_dom, s_ext, statut_txt, logo_dom_url, logo_ext_url, buts_dom, buts_ext, sortie="score_hd.png"):
    L, H = 1200, 520
    img = Image.new("RGB", (L, H), (28, 22, 24))
    draw = ImageDraw.Draw(img)

    # Dégradé horizontal élégant bordeaux sombre -> vert forêt sombre (comme votre modèle)
    for x in range(L):
        ratio = x / L
        r = int(58 * (1 - ratio) + 34 * ratio)
        g = int(34 * (1 - ratio) + 46 * ratio)
        b = int(38 * (1 - ratio) + 34 * ratio)
        draw.line([(x, 0), (x, H)], fill=(r, g, b))

    # Bandeau supérieur discret Live Sport TV
    p_badge = charger_police(18, True)
    draw.text((L // 2, 24), "LIVE SPORT TV • DIRECT", fill=(210, 210, 210), font=p_badge, anchor="mm")

    # Logos officiels HD
    logo_d = telecharger_logo(logo_dom_url, (145, 145))
    logo_e = telecharger_logo(logo_ext_url, (145, 145))
    if logo_d:
        img.paste(logo_d, (215 - logo_d.width // 2, 115 - logo_d.height // 2), logo_d)
    if logo_e:
        img.paste(logo_e, (985 - logo_e.width // 2, 115 - logo_e.height // 2), logo_e)

    # Score géant et chronomètre au centre
    p_score = charger_police(76, True)
    p_chrono = charger_police(30, True)
    p_equipe = charger_police(30, True)
    p_buteur = charger_police(24, False)

    draw.text((L // 2, 105), f"{s_dom} - {s_ext}", fill=(255, 255, 255), font=p_score, anchor="mm")
    draw.text((L // 2, 168), statut_txt, fill=(235, 110, 110), font=p_chrono, anchor="mm")

    # Noms des équipes sous les logos
    draw.text((215, 220), dom_nom[:22], fill=(255, 255, 255), font=p_equipe, anchor="mm")
    draw.text((985, 220), ext_nom[:22], fill=(255, 255, 255), font=p_equipe, anchor="mm")

    # Icône ballon vert au centre des buteurs
    draw.ellipse([(L // 2 - 16, 272), (L // 2 + 16, 304)], fill=(46, 204, 113))
    draw.ellipse([(L // 2 - 7, 281), (L // 2 + 7, 295)], fill=(25, 35, 25))

    # Liste complète des buteurs précédents et actuels (jusqu'à 5 lignes visibles + compteur)
    def dessiner_buteurs(liste, x_pos, align):
        y = 288
        for item in liste[:4]:
            draw.text((x_pos, y), item, fill=(225, 225, 225), font=p_buteur, anchor=align)
            y += 40
        if len(liste) > 4:
            draw.text((x_pos, y), f"+{len(liste) - 4} goals", fill=(180, 180, 180), font=p_buteur, anchor=align)

    dessiner_buteurs(buts_dom, L // 2 - 42, "rm")
    dessiner_buteurs(buts_ext, L // 2 + 42, "lm")

    img.save(sortie, "PNG", quality=95)
    return sortie
def extraire_compositions_espn(event_id, code_ligue):
    """Récupère les 11 titulaires et schémas tactiques depuis le résumé officiel ESPN."""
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
    """Dessine un terrain vert pro en perspective légère avec les 11 titulaires placés par ligne."""
    # Pelouse verte dégradée avec bandes horizontales
    nb_bandes = 8
    bande_h = h / nb_bandes
    for i in range(nb_bandes):
        c = (24, 115, 52) if i % 2 == 0 else (30, 132, 60)
        draw.rectangle([x0, int(y0 + i * bande_h), x0 + w, int(y0 + (i + 1) * bande_h)], fill=c)

    # Lignes blanches du terrain
    m = 22
    draw.rectangle([x0 + m, y0 + m, x0 + w - m, y0 + h - m], outline=(240, 240, 240), width=3)
    draw.line([(x0 + m, y0 + h // 2), (x0 + w - m, y0 + h // 2)], fill=(240, 240, 240), width=2)
    draw.ellipse([(x0 + w // 2 - 48, y0 + h // 2 - 48), (x0 + w // 2 + 48, y0 + h // 2 + 48)], outline=(240, 240, 240), width=2)
    # Surfaces de réparation haut et bas
    draw.rectangle([x0 + w // 2 - 110, y0 + m, x0 + w // 2 + 110, y0 + m + 75], outline=(240, 240, 240), width=2)
    draw.rectangle([x0 + w // 2 - 110, y0 + h - m - 75, x0 + w // 2 + 110, y0 + h - m], outline=(240, 240, 240), width=2)

    # En-tête équipe + formation + logo en bas à gauche du terrain
    p_titre = charger_police(24, True)
    p_form = charger_police(19, True)
    draw.rectangle([x0, y0 - 52, x0 + w, y0], fill=(15, 23, 42))
    draw.text((x0 + 18, y0 - 26), nom_equipe[:20], fill=(255, 255, 255), font=p_titre, anchor="lm")
    draw.text((x0 + w - 18, y0 - 26), formation, fill=(250, 204, 21), font=p_form, anchor="rm")

    if logo_img:
        lg = logo_img.copy()
        lg.thumbnail((64, 64), Image.Resampling.LANCZOS)
        img.paste(lg, (x0 + 14, y0 + h - lg.height - 14), lg)

    # Découpage tactique des 11 joueurs (Gardien en bas + lignes de champ vers le haut)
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
        # li=0 (Gardien) en bas du terrain -> li=max (Attaquants) en haut
        ratio_y = 0.88 - (li / max(1, nb_lignes - 1)) * 0.74
        cy = int(y0 + ratio_y * h)
        count = len(grp)
        for ji, j in enumerate(grp):
            cx = int(x0 + ((ji + 1) / (count + 1)) * w)
            # Cercle maillot avec bordure dorée/blanche (inspiré de votre design)
            draw.ellipse([(cx - 24, cy - 24), (cx + 24, cy + 24)], fill=couleur_maillot, outline=(250, 204, 21), width=3)
            draw.text((cx, cy), j["num"] or "•", fill=(255, 255, 255), font=p_num, anchor="mm")
            # Cartouche sombre sous le joueur pour le nom lisible
            nom_j = j["nom"]
            bbox = draw.textbbox((0, 0), nom_j, font=p_nom)
            tw = (bbox[2] - bbox[0]) + 14
            draw.rounded_rectangle([cx - tw // 2, cy + 27, cx + tw // 2, cy + 48], radius=6, fill=(10, 15, 28))
            draw.text((cx, cy + 37), nom_j, fill=(255, 255, 255), font=p_nom, anchor="mm")

def generer_visuel_formations(comp_nom, dom_nom, ext_nom, logo_dom_url, logo_ext_url, compos, sortie="formations_hd.png"):
    L, H = 1400, 880
    img = Image.new("RGB", (L, H), (11, 17, 32))
    draw = ImageDraw.Draw(img)

    # Bandeau supérieur bleu nuit Live Sport TV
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

    # Deux terrains côte à côte (Domicile à gauche, Extérieur à droite)
    dessiner_un_terrain(
        img, draw, 40, 185, 635, 655,
        dom_nom, compos["home"]["formation"], compos["home"]["joueurs"],
        logo_d, (29, 78, 216)
    )
    dessiner_un_terrain(
        img, draw, 725, 185, 635, 655,
        ext_nom, compos["away"]["formation"], compos["away"]["joueurs"],
        logo_e, (185, 28, 28)
    )

    img.save(sortie, "PNG", quality=95)
    return sortie

def generer_visuel_programme(matchs_jour, date_fr, sortie="programme_hd.png"):
    """Génère l'affiche HD des matchs à venir du jour avec logos officiels et heures Madagascar."""
    nb = min(len(matchs_jour), 8)
    L = 1200
    H = 220 + nb * 115
    img = Image.new("RGB", (L, H), (13, 19, 36))
    draw = ImageDraw.Draw(img)

    draw.rectangle([0, 0, L, 130], fill=(23, 37, 84))
    p_titre = charger_police(38, True)
    p_date = charger_police(22, False)
    draw.text((L // 2, 46), "PROGRAMME FOOT DU JOUR • LIVE SPORT TV", fill=(250, 204, 21), font=p_titre, anchor="mm")
    draw.text((L // 2, 92), f"{date_fr} • Heures locales Madagascar (UTC+3)", fill=(226, 232, 240), font=p_date, anchor="mm")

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
        draw.text((L // 2, y + 58), m["heure_mada"], fill=(255, 255, 255), font=p_heure, anchor="mm")
        draw.text((L // 2 + 115, y + 58), m["ext"][:19], fill=(255, 255, 255), font=p_team, anchor="lm")
        y += 112

    p_foot = charger_police(18, True)
    draw.text((L // 2, H - 30), "Suivez tous les matchs en direct vidéo sur la page Live Sport TV", fill=(250, 204, 21), font=p_foot, anchor="mm")
    img.save(sortie, "PNG", quality=95)
    return sortie

def formater_heure_mada(date_iso):
    try:
        dt_utc = datetime.fromisoformat(date_iso.replace("Z", "+00:00"))
        dt_mada = dt_utc.astimezone(TZ_MADA)
        return dt_mada.strftime("%Hh%M"), dt_mada
    except Exception:
        return "À venir", None

def executer_robot_visuels():
    heure_mada = maintenant_mada()
    date_espn = heure_mada.strftime("%Y%m%d")
    date_cle = heure_mada.strftime("%Y-%m-%d")
    print(f"=== Robot 4 Visuels HD [{heure_mada.strftime('%Y-%m-%d %H:%M:%S')} Madagascar] ===")

    memoire = json.load(open(FICHIER_MEMOIRE, "r", encoding="utf-8")) if os.path.exists(FICHIER_MEMOIRE) else {}
    memoire.setdefault("programmes_publies", [])
    memoire.setdefault("matchs", {})
    changements = False

    matchs_a_venir = []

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
            event_id = str(event.get("id") or "")
            mid = f"espn_{event_id}"
            comp = (event.get("competitions") or [{}])[0]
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

            dom_nom = home_team.get("displayName") or home_team.get("name") or "Équipe A"
            ext_nom = away_team.get("displayName") or away_team.get("name") or "Équipe B"
            logo_dom = home_team.get("logo") or ""
            logo_ext = away_team.get("logo") or ""

            if state == "pre":
                h_str, dt_m = formater_heure_mada(event.get("date") or "")
                matchs_a_venir.append({
                    "comp": nom_comp,
                    "tag": tag,
                    "dom": dom_nom,
                    "ext": ext_nom,
                    "logo_dom": logo_dom,
                    "logo_ext": logo_ext,
                    "heure_mada": h_str,
                    "dt": dt_m or heure_mada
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
                    compos = extraire_compositions_espn(event_id, code_ligue)
                    if compos:
                        img_path = generer_visuel_formations(nom_comp, dom_nom, ext_nom, logo_dom, logo_ext, compos)
                        legende_ko = (
                            f"⚔️ COUP D'ENVOI & COMPOSITIONS | {tag}\n"
                            f"🏟️ {dom_nom.upper()} vs {ext_nom.upper()}\n"
                            f"📋 {compos['home']['formation']} vs {compos['away']['formation']}\n"
                            f"🚩Live Direct {DIESE}LiveSportTV"
                        )
                        if publier_photo_facebook(img_path, legende_ko):
                            etat["lineup"] = True
                            changements = True
                else:
                    etat["lineup"] = True
                    changements = True

            details = comp.get("details") or []
            buts_dom_img, buts_ext_img = [], []
            nouveaux_buts = []

            for idx, ev in enumerate(details):
                if not ev.get("scoringPlay"):
                    continue
                ev_type_txt = ((ev.get("type") or {}).get("text") or "").lower()
                is_own_goal = bool(ev.get("ownGoal")) or ("own goal" in ev_type_txt)
                is_penalty = bool(ev.get("penaltyKick")) or ("penalty" in ev_type_txt)
                clock_ev = ((ev.get("clock") or {}).get("displayValue") or "").strip()
                minute_ev = extraire_minute(clock_ev)
                team_ev_id = str((ev.get("team") or {}).get("id") or "")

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
                cle_goal = f"g_{idx}_{nom_famille}_{minute_ev}"
                nouveaux_buts.append({
                    "cle": cle_goal,
                    "buteur_tag": nom_famille,
                    "passeur": passeur,
                    "minute": minute_ev,
                    "is_penalty": is_penalty,
                    "is_own_goal": is_own_goal
                })

            for b in nouveaux_buts:
                if b["cle"] not in etat["seen_at"]:
                    etat["seen_at"][b["cle"]] = heure_mada.isoformat()
                    changements = True
                if b["cle"] not in etat["goals"]:
                    if not evenement_est_frais(b["minute"], minute_match, etat["seen_at"][b["cle"]]):
                        print(f"[Ignoré > {RETARD_MAX_MINUTES} min] Visuel but {b['buteur_tag']}")
                        etat["goals"].append(b["cle"])
                        changements = True
                        continue

                    img_score = generer_visuel_score(
                        dom_nom, ext_nom, s_dom, s_ext, statut_img,
                        logo_dom, logo_ext, buts_dom_img, buts_ext_img
                    )
                    ligne_assist = f"🎯Assist {b['passeur']}\n" if (b["passeur"] and not b["is_own_goal"] and not b["is_penalty"]) else ""
                    legende_but = (
                        f"⚽Goal for {b['buteur_tag']} | {tag}\n"
                        f"{ligne_assist}"
                        f"🚩Live Direct {DIESE}LiveSportTV"
                    )
                    if publier_photo_facebook(img_score, legende_but):
                        etat["goals"].append(b["cle"])
                        changements = True

            if est_mi_temps and not etat["ht"]:
                if "ht_time" not in etat["seen_at"]:
                    etat["seen_at"]["ht_time"] = heure_mada.isoformat()
                    changements = True
                if evenement_est_frais(None, None, etat["seen_at"]["ht_time"]):
                    img_ht = generer_visuel_score(
                        dom_nom, ext_nom, s_dom, s_ext, "MI-TEMPS",
                        logo_dom, logo_ext, buts_dom_img, buts_ext_img
                    )
                    legende_ht = (
                        f"⏸️ MI-TEMPS : {dom_nom.upper()} {s_dom}-{s_ext} {ext_nom.upper()} | {tag}\n"
                        f"🚩Live Direct {DIESE}LiveSportTV"
                    )
                    if publier_photo_facebook(img_ht, legende_ht):
                        etat["ht"] = True
                        changements = True
                else:
                    etat["ht"] = True
                    changements = True

    if matchs_a_venir and date_cle not in memoire["programmes_publies"]:
        matchs_a_venir.sort(key=lambda x: x["dt"])
        img_prog = generer_visuel_programme(matchs_a_venir, date_cle)
        lignes_txt = [f"⏰ {m['heure_mada']} — {m['dom']} vs {m['ext']} ({m['tag']})" for m in matchs_a_venir[:8]]
        legende_prog = (
            f"📅 GRANDS MATCHS DU JOUR ({date_cle}) | Heures Madagascar\n\n"
            + "\n".join(lignes_txt)
            + f"\n\n🚩Live Direct {DIESE}LiveSportTV {DIESE}Football"
        )
        if publier_photo_facebook(img_prog, legende_prog):
            memoire["programmes_publies"].append(date_cle)
            changements = True

    if len(memoire["matchs"]) > 120:
        cles = list(memoire["matchs"].keys())[-120:]
        memoire["matchs"] = {k: memoire["matchs"][k] for k in cles}
        changements = True

    if changements:
        with open(FICHIER_MEMOIRE, "w", encoding="utf-8") as f:
            json.dump(memoire, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    executer_robot_visuels()
                  details = comp.get("details") or []
            buts_dom_img, buts_ext_img = [], []
            nouveaux_buts = []

            for idx, ev in enumerate(details):
                if not ev.get("scoringPlay"):
                    continue
                ev_type_txt = ((ev.get("type") or {}).get("text") or "").lower()
                is_own_goal = bool(ev.get("ownGoal")) or ("own goal" in ev_type_txt)
                is_penalty = bool(ev.get("penaltyKick")) or ("penalty" in ev_type_txt)
                clock_ev = ((ev.get("clock") or {}).get("displayValue") or "").strip()
                minute_ev = extraire_minute(clock_ev)
                team_ev_id = str((ev.get("team") or {}).get("id") or "")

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
                cle_goal = f"g_{idx}_{nom_famille}_{minute_ev}"
                nouveaux_buts.append({
                    "cle": cle_goal,
                    "buteur_tag": nom_famille,
                    "passeur": passeur,
                    "minute": minute_ev,
                    "is_penalty": is_penalty,
                    "is_own_goal": is_own_goal
                })

            for b in nouveaux_buts:
                if b["cle"] not in etat["seen_at"]:
                    etat["seen_at"][b["cle"]] = heure_mada.isoformat()
                    changements = True
                if b["cle"] not in etat["goals"]:
                    if not evenement_est_frais(b["minute"], minute_match, etat["seen_at"][b["cle"]]):
                        print(f"[Ignoré > {RETARD_MAX_MINUTES} min] Visuel but {b['buteur_tag']}")
                        etat["goals"].append(b["cle"])
                        changements = True
                        continue

                    img_score = generer_visuel_score(
                        dom_nom, ext_nom, s_dom, s_ext, statut_img,
                        logo_dom, logo_ext, buts_dom_img, buts_ext_img
                    )
                    ligne_assist = f"🎯Assist {b['passeur']}\n" if (b["passeur"] and not b["is_own_goal"] and not b["is_penalty"]) else ""
                    legende_but = (
                        f"⚽Goal for {b['buteur_tag']} | {tag}\n"
                        f"{ligne_assist}"
                        f"🚩Live Direct {DIESE}LiveSportTV"
                    )
                    if publier_photo_facebook(img_score, legende_but):
                        etat["goals"].append(b["cle"])
                        changements = True

            if est_mi_temps and not etat["ht"]:
                if "ht_time" not in etat["seen_at"]:
                    etat["seen_at"]["ht_time"] = heure_mada.isoformat()
                    changements = True
                if evenement_est_frais(None, None, etat["seen_at"]["ht_time"]):
                    img_ht = generer_visuel_score(
                        dom_nom, ext_nom, s_dom, s_ext, "MI-TEMPS",
                        logo_dom, logo_ext, buts_dom_img, buts_ext_img
                    )
                    legende_ht = (
                        f"⏸️ MI-TEMPS : {dom_nom.upper()} {s_dom}-{s_ext} {ext_nom.upper()} | {tag}\n"
                        f"🚩Live Direct {DIESE}LiveSportTV"
                    )
                    if publier_photo_facebook(img_ht, legende_ht):
                        etat["ht"] = True
                        changements = True
                else:
                    etat["ht"] = True
                    changements = True

    if matchs_a_venir and date_cle not in memoire["programmes_publies"]:
        matchs_a_venir.sort(key=lambda x: x["dt"])
        img_prog = generer_visuel_programme(matchs_a_venir, date_cle)
        lignes_txt = [f"⏰ {m['heure_mada']} — {m['dom']} vs {m['ext']} ({m['tag']})" for m in matchs_a_venir[:8]]
        legende_prog = (
            f"📅 GRANDS MATCHS DU JOUR ({date_cle}) | Heures Madagascar\n\n"
            + "\n".join(lignes_txt)
            + f"\n\n🚩Live Direct {DIESE}LiveSportTV {DIESE}Football"
        )
        if publier_photo_facebook(img_prog, legende_prog):
            memoire["programmes_publies"].append(date_cle)
            changements = True

    if len(memoire["matchs"]) > 120:
        cles = list(memoire["matchs"].keys())[-120:]
        memoire["matchs"] = {k: memoire["matchs"][k] for k in cles}
        changements = True

    if changements:
        with open(FICHIER_MEMOIRE, "w", encoding="utf-8") as f:
            json.dump(memoire, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    executer_robot_visuels()
