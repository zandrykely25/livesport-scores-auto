import os
import time
import json
import math
import random
import requests
from io import BytesIO
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# --- CONFIGURATION ---
FB_PAGE_ID = os.environ.get("FB_PAGE_ID")
FB_PAGE_TOKEN = os.environ.get("FB_PAGE_TOKEN")
MEMOIRE_FILE = "scores_vus.json"
LOGO_PAGE_FILE = "logo.png"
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

# --- CHARGEMENT POLICES & IMAGES ---
def get_font(size, bold=True):
    chemins = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in chemins:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def telecharger_logo(url, size=(160, 160)):
    if not url:
        return None
    try:
        r = requests.get(url, timeout=10)
        if r.status_code == 200:
            img = Image.open(BytesIO(r.content)).convert("RGBA")
            img.thumbnail(size, Image.Resampling.LANCZOS)
            return img
    except Exception:
        pass
    return None

# --- ARRIÈRE-PLAN THÉMATIQUE + FILIGRANE DIAGONAL LIVE SPORT TV ---
def creer_fond_thematique(W, H, nom_competition):
    comp_lower = nom_competition.lower()

    if "champions league" in comp_lower or "uefa champions" in comp_lower:
        c1, c2, accent = (8, 16, 48), (20, 45, 115), (0, 210, 255)
        theme = "ucl"
    elif "europa league" in comp_lower:
        c1, c2, accent = (25, 12, 5), (75, 30, 8), (255, 115, 0)
        theme = "uel"
    elif "premier league" in comp_lower:
        c1, c2, accent = (32, 4, 42), (65, 10, 85), (0, 255, 135)
        theme = "epl"
    elif "laliga" in comp_lower or "la liga" in comp_lower:
        c1, c2, accent = (38, 8, 12), (90, 18, 25), (255, 75, 75)
        theme = "laliga"
    elif "serie a" in comp_lower:
        c1, c2, accent = (5, 25, 55), (12, 65, 130), (50, 180, 255)
        theme = "seriea"
    elif "bundesliga" in comp_lower:
        c1, c2, accent = (35, 5, 8), (85, 12, 18), (235, 25, 45)
        theme = "bundesliga"
    elif "ligue 1" in comp_lower:
        c1, c2, accent = (8, 22, 42), (18, 52, 95), (205, 250, 50)
        theme = "ligue1"
    elif "world cup" in comp_lower or "euro" in comp_lower or "can" in comp_lower or "africa cup" in comp_lower:
        c1, c2, accent = (35, 26, 6), (85, 62, 12), (255, 215, 0)
        theme = "trophy"
    else:
        c1, c2, accent = (12, 22, 34), (24, 48, 72), (0, 230, 140)
        theme = "stadium"

    base = Image.new("RGBA", (W, H), c1)
    draw = ImageDraw.Draw(base)
    for y in range(H):
        ratio = y / H
        r = int(c1[0] * (1 - ratio) + c2[0] * ratio)
        g = int(c1[1] * (1 - ratio) + c2[1] * ratio)
        b = int(c1[2] * (1 - ratio) + c2[2] * ratio)
        draw.line([(0, y), (W, y)], fill=(r, g, b, 255))

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    odraw.ellipse([W//2 - 420, 120, W//2 + 420, 960], fill=(accent[0], accent[1], accent[2], 24))

    if theme == "ucl":
        random.seed(42)
        for _ in range(18):
            cx = random.randint(80, W - 80)
            cy = random.randint(80, H - 80)
            rad = random.randint(25, 65)
            pts = []
            for i in range(10):
                angle = i * math.pi / 5 - math.pi / 2
                r_curr = rad if i % 2 == 0 else rad * 0.42
                pts.append((cx + r_curr * math.cos(angle), cy + r_curr * math.sin(angle)))
            odraw.polygon(pts, outline=(255, 255, 255, 28), fill=(accent[0], accent[1], accent[2], 14))
    else:
        odraw.rectangle([60, 60, W - 60, H - 60], outline=(255, 255, 255, 22), width=3)
        odraw.line([(60, H // 2), (W - 60, H // 2)], fill=(255, 255, 255, 20), width=3)
        odraw.ellipse([W//2 - 220, H//2 - 220, W//2 + 220, H//2 + 220], outline=(accent[0], accent[1], accent[2], 35), width=4)

    # Motif diagonal répété "LIVE SPORT TV" partout en arrière-plan
    diag_layer = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(diag_layer)
    f_repeat = get_font(34, bold=True)
    f_big_diag = get_font(96, bold=True)

    for y_pos in range(0, H * 2, 130):
        offset = 185 if (y_pos // 130) % 2 == 1 else 0
        for x_pos in range(-200, W * 2, 380):
            ddraw.text(
                (x_pos + offset, y_pos),
                "LIVE SPORT TV",
                font=f_repeat,
                fill=(255, 255, 255, 42),
                anchor="mm"
            )

    # Grande signature diagonale centrale "LIVE SPORT TV" bien visible
    ddraw.text((W, H), "LIVE SPORT TV", font=f_big_diag, fill=(accent[0], accent[1], accent[2], 68), anchor="mm")

    diag_rotated = diag_layer.rotate(32, resample=Image.Resampling.BICUBIC)
    crop_x = (diag_rotated.width - W) // 2
    crop_y = (diag_rotated.height - H) // 2
    diag_cropped = diag_rotated.crop((crop_x, crop_y, crop_x + W, crop_y + H))

    # Logo de la page en filigrane doux au centre si logo.png est présent dans le dépôt
    if os.path.exists(LOGO_PAGE_FILE):
        try:
            page_logo = Image.open(LOGO_PAGE_FILE).convert("RGBA")
            page_logo.thumbnail((420, 420), Image.Resampling.LANCZOS)
            r_l, g_l, b_l, a_l = page_logo.split()
            a_l = a_l.point(lambda p_val: int(p_val * 0.16))
            page_logo = Image.merge("RGBA", (r_l, g_l, b_l, a_l))
            overlay.paste(page_logo, ((W - page_logo.width) // 2, (H - page_logo.height) // 2), page_logo)
        except Exception:
            pass

    img = Image.alpha_composite(base, overlay)
    img = Image.alpha_composite(img, diag_cropped)
    return img.convert("RGB"), accent
    # --- EXTRACTION STATISTIQUES & BUTEURS ESPN ---
def extraire_donnees_match(event_id, league_slug, event_summary_data):
    p = chr(46)
    url = f"https://site{p}api{p}espn{p}com/apis/site/v2/sports/soccer/{league_slug}/summary?event={event_id}"
    try:
        r = requests.get(url, timeout=12)
        data = r.json()
    except Exception:
        data = {}

    comp = event_summary_data.get("competitions", [{}])[0]
    competitors = comp.get("competitors", [])
    home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0] if competitors else {})
    away = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1] if len(competitors) > 1 else {})

    header_league = data.get("header", {}).get("league", {})
    nom_competition = (
        header_league.get("name")
        or header_league.get("abbreviation")
        or event_summary_data.get("league", {}).get("name")
        or comp.get("league", {}).get("name")
        or league_slug.replace("-", " ").replace(chr(46), " ").title()
    )
    if nom_competition.lower() in ("all", "football", "soccer", ""):
        nom_competition = "Football"

    home_id = home.get("id")
    away_id = away.get("id")

    buteurs_home = []
    buteurs_away = []
    rouges_home = 0
    rouges_away = 0
    jaunes_home = 0
    jaunes_away = 0

    details = data.get("keyEvents", []) or comp.get("details", [])
    for ev in details:
        type_txt = str(ev.get("type", {}).get("text", "")).lower()
        clock = ev.get("clock", {}).get("displayValue", "")
        team_id = str(ev.get("team", {}).get("id", ""))
        participants = ev.get("participants") or ev.get("athletesInvolved") or []
        joueur = ""
        if participants:
            p0 = participants[0]
            joueur = (
                p0.get("athlete", {}).get("shortName")
                or p0.get("shortName")
                or p0.get("displayName")
                or ""
            )

        if "goal" in type_txt or "penalty - scored" in type_txt or "own goal" in type_txt:
            mention = f"{joueur} {clock}".strip()
            if "own goal" in type_txt:
                mention += " (CSC)"
            elif "penalty" in type_txt:
                mention += " (P)"
            if team_id == str(home_id):
                buteurs_home.append(mention)
            elif team_id == str(away_id):
                buteurs_away.append(mention)
        elif "red card" in type_txt:
            if team_id == str(home_id):
                rouges_home += 1
            elif team_id == str(away_id):
                rouges_away += 1
        elif "yellow card" in type_txt:
            if team_id == str(home_id):
                jaunes_home += 1
            elif team_id == str(away_id):
                jaunes_away += 1

    stats = {
        "poss_h": "-", "poss_a": "-",
        "shots_h": "-", "shots_a": "-",
        "yellow_h": str(jaunes_home), "yellow_a": str(jaunes_away),
        "red_h": str(rouges_home), "red_a": str(rouges_away),
    }

    teams_stats = data.get("boxscore", {}).get("teams", [])
    for ts in teams_stats:
        tid = str(ts.get("team", {}).get("id", ""))
        is_home = (tid == str(home_id))
        for st in ts.get("statistics", []):
            sname = st.get("name", "").lower()
            sval = str(st.get("displayValue", "-"))
            if "possession" in sname:
                stats["poss_h" if is_home else "poss_a"] = sval if "%" in sval else f"{sval}%"
            elif sname in ("totalshots", "shots", "shotsontarget"):
                if sname in ("totalshots", "shots") or stats["shots_h" if is_home else "shots_a"] == "-":
                    stats["shots_h" if is_home else "shots_a"] = sval
            elif "yellowcards" in sname:
                stats["yellow_h" if is_home else "yellow_a"] = sval
            elif "redcards" in sname:
                stats["red_h" if is_home else "red_a"] = sval

    return {
        "competition": nom_competition,
        "home_name": home.get("team", {}).get("shortDisplayName", home.get("team", {}).get("name", "Domicile")),
        "away_name": away.get("team", {}).get("shortDisplayName", away.get("team", {}).get("name", "Extérieur")),
        "home_logo": home.get("team", {}).get("logo", ""),
        "away_logo": away.get("team", {}).get("logo", ""),
        "home_score": str(home.get("score", "0")),
        "away_score": str(away.get("score", "0")),
        "buteurs_home": buteurs_home,
        "buteurs_away": buteurs_away,
        "stats": stats,
    }
    # --- GÉNÉRATION VISUEL HD (1080x1350) ---
def generer_affiche_score_final(infos, nom_competition):
    W, H = 1080, 1350
    img, accent = creer_fond_thematique(W, H, nom_competition)
    draw = ImageDraw.Draw(img, "RGBA")

    f_comp = get_font(34, bold=True)
    f_badge = get_font(26, bold=True)
    f_team = get_font(38, bold=True)
    f_score = get_font(125, bold=True)
    f_scorer = get_font(25, bold=False)
    f_stat_title = get_font(26, bold=True)
    f_stat_val = get_font(32, bold=True)
    f_footer = get_font(24, bold=True)

    # 1. Bandeau Supérieur Compétition + Badge SCORE FINAL
    draw.rounded_rectangle([80, 45, W - 80, 115], radius=22, fill=(10, 14, 24, 222), outline=accent, width=2)
    draw.text((W // 2, 80), nom_competition.upper(), font=f_comp, fill=(255, 255, 255), anchor="mm")

    draw.rounded_rectangle([W//2 - 170, 135, W//2 + 170, 185], radius=18, fill=accent)
    draw.text((W // 2, 160), "SCORE FINAL", font=f_badge, fill=(10, 15, 25), anchor="mm")

    # 2. Bloc Principal Logos + Score Central
    draw.rounded_rectangle([55, 210, W - 55, 570], radius=30, fill=(10, 16, 28, 220), outline=(255, 255, 255, 55), width=2)

    logo_h = telecharger_logo(infos["home_logo"], (175, 175))
    logo_a = telecharger_logo(infos["away_logo"], (175, 175))

    if logo_h:
        img.paste(logo_h, (220 - logo_h.width // 2, 325 - logo_h.height // 2), logo_h)
    if logo_a:
        img.paste(logo_a, (W - 220 - logo_a.width // 2, 325 - logo_a.height // 2), logo_a)

    draw.text((220, 475), infos["home_name"][:18], font=f_team, fill=(255, 255, 255), anchor="mm")
    draw.text((W - 220, 475), infos["away_name"][:18], font=f_team, fill=(255, 255, 255), anchor="mm")

    score_txt = f"{infos['home_score']} - {infos['away_score']}"
    draw.text((W // 2, 345), score_txt, font=f_score, fill=(255, 255, 255), anchor="mm")
    draw.text((W // 2, 445), "TERMINÉ", font=f_badge, fill=accent, anchor="mm")

    # 3. Zone Buteurs
    y_cursor = 595
    if infos["buteurs_home"] or infos["buteurs_away"]:
        max_b = max(len(infos["buteurs_home"]), len(infos["buteurs_away"]), 1)
        h_box = min(max_b * 36 + 40, 260)
        draw.rounded_rectangle([55, y_cursor, W - 55, y_cursor + h_box], radius=24, fill=(10, 16, 28, 218), outline=(255, 255, 255, 40), width=1)

        for idx, b in enumerate(infos["buteurs_home"][:6]):
            draw.text((90, y_cursor + 28 + idx * 36), f"• {b}", font=f_scorer, fill=(240, 248, 255), anchor="lm")
        for idx, b in enumerate(infos["buteurs_away"][:6]):
            draw.text((W - 90, y_cursor + 28 + idx * 36), f"{b} •", font=f_scorer, fill=(240, 248, 255), anchor="rm")

        y_cursor += h_box + 25

    # 4. Panneau Statistiques Complètes avec vrais cartons Jaunes/Rouges
    st = infos["stats"]
    lignes_stats = [
        ("POSSESSION", st["poss_h"], st["poss_a"], None),
        ("TIRS TOTAUX", st["shots_h"], st["shots_a"], None),
        ("CARTONS JAUNES", st["yellow_h"], st["yellow_a"], (255, 210, 0)),
        ("CARTONS ROUGES", st["red_h"], st["red_a"], (235, 45, 55)),
    ]

    h_stats = len(lignes_stats) * 78 + 45
    draw.rounded_rectangle([55, y_cursor, W - 55, y_cursor + h_stats], radius=28, fill=(10, 15, 26, 224), outline=accent, width=2)

    for i, (label, vh, va, card_color) in enumerate(lignes_stats):
        row_y = y_cursor + 52 + i * 78
        if i > 0:
            draw.line([(95, row_y - 39), (W - 95, row_y - 39)], fill=(255, 255, 255, 25), width=1)

        draw.text((130, row_y), str(vh), font=f_stat_val, fill=(255, 255, 255), anchor="mm")
        draw.text((W // 2, row_y), label, font=f_stat_title, fill=(195, 210, 230), anchor="mm")
        if card_color:
            draw.rounded_rectangle([W//2 + 150, row_y - 14, W//2 + 172, row_y + 14], radius=4, fill=card_color)
        draw.text((W - 130, row_y), str(va), font=f_stat_val, fill=(255, 255, 255), anchor="mm")

    # 5. Signature Live Sport TV + miniature logo.png en bas
    draw.rounded_rectangle([210, H - 92, W - 210, H - 32], radius=20, fill=(10, 14, 24, 232), outline=(255, 255, 255, 55), width=1)
    if os.path.exists(LOGO_PAGE_FILE):
        try:
            mini_logo = Image.open(LOGO_PAGE_FILE).convert("RGBA")
            mini_logo.thumbnail((44, 44), Image.Resampling.LANCZOS)
            img.paste(mini_logo, (232, H - 62 - mini_logo.height // 2), mini_logo)
            draw.text((W // 2 + 22, H - 62), "DIRECT LIVE SPORT TV • RÉSULTATS HD", font=f_footer, fill=accent, anchor="mm")
        except Exception:
            draw.text((W // 2, H - 62), "DIRECT LIVE SPORT TV • RÉSULTATS HD", font=f_footer, fill=accent, anchor="mm")
    else:
        draw.text((W // 2, H - 62), "DIRECT LIVE SPORT TV • RÉSULTATS HD", font=f_footer, fill=accent, anchor="mm")

    output_path = "/tmp/score_final.png"
    img.save(output_path, "PNG", optimize=True)
    return output_path
        # --- PUBLICATION PHOTO FACEBOOK (AVEC COUPE-CIRCUIT ANTI-SPAM) ---
def publier_photo_fb(image_path, legende):
    if not FB_PAGE_ID or not FB_PAGE_TOKEN:
        print("⚠️ Identifiants Facebook manquants.")
        return "ERROR"

    p = chr(46)
    url = f"https://graph{p}facebook{p}com/v19{p}0/{FB_PAGE_ID}/photos"
    try:
        with open(image_path, "rb") as img_file:
            resp = requests.post(
                url,
                data={"caption": legende, "access_token": FB_PAGE_TOKEN},
                files={"source": img_file},
                timeout=25
            )
        if resp.status_code == 200:
            print(f"✅ Photo publiée avec succès : {legende.splitlines()[0]}")
            return "OK"
        else:
            print(f"❌ Erreur Facebook ({resp.status_code}) : {resp.text}")
            if "368" in resp.text or "spam" in resp.text.lower() or "limit" in resp.text.lower():
                return "SPAM_LIMIT"
            return "ERROR"
    except Exception as e:
        print(f"❌ Exception Facebook : {e}")
        return "ERROR"

# --- BOUCLE PRINCIPALE ESPN (ZÉRO MATCH PASSÉ + INTERVALLE ANTI-SPAM) ---
def main():
    vus = charger_memoire()
    maintenant_mada = datetime.now(TZ_MADA)
    date_str = maintenant_mada.strftime("%Y%m%d")

    nouveaux_publies = 0
    total_termines = 0
    ignores_passes = 0

    # Paramètres stricts anti-spam Facebook
    MAX_POSTS_PAR_RUN = 2          # Maximum 2 photos par exécution (toutes les 5 min)
    FENETRE_MAX_HEURES = 2.75      # 2h45 max depuis le coup d'envoi (= max ~45 min après la fin du match)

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
        status_state = ev.get("status", {}).get("type", {}).get("state", "")
        status_completed = ev.get("status", {}).get("type", {}).get("completed", False)

        # Uniquement les matchs officiellement terminés
        if status_state != "post" and not status_completed:
            continue

        total_termines += 1
        if event_id in vus:
            continue

        # 1. VERROU ZÉRO MATCH PASSÉ : rejeter tout match commencé il y a plus de 2h45
        date_match_str = ev.get("date", "")
        if date_match_str:
            try:
                dt_match = datetime.fromisoformat(date_match_str.replace("Z", "+00:00")).astimezone(TZ_MADA)
                ecart_heures = (maintenant_mada - dt_match).total_seconds() / 3600.0
                if ecart_heures > FENETRE_MAX_HEURES or ecart_heures < 0:
                    vus.add(event_id)
                    sauvegarder_memoire(vus)
                    ignores_passes += 1
                    continue
            except Exception:
                pass

        # 2. PLAFOND DE PUBLICATION PAR CYCLE
        if nouveaux_publies >= MAX_POSTS_PAR_RUN:
            print(f"⏸️ Plafond de {MAX_POSTS_PAR_RUN} publications atteint pour ce cycle (la suite au prochain cycle).")
            break

        # 3. INTERVALLE OBLIGATOIRE EN SECONDES ENTRE 2 PUBLICATIONS
        if nouveaux_publies > 0:
            pause_sec = random.randint(45, 75)
            print(f"⏳ Pause anti-spam de {pause_sec} secondes avant la prochaine publication...")
            time.sleep(pause_sec)

        comp_obj = ev.get("competitions", [{}])[0]
        league_slug = (
            ev.get("league", {}).get("slug")
            or comp_obj.get("league", {}).get("slug")
            or ev.get("season", {}).get("slug")
            or "all"
        )

        infos = extraire_donnees_match(event_id, league_slug, ev)
        nom_competition = infos["competition"]
        img_path = generer_affiche_score_final(infos, nom_competition)

        tag_comp = "#" + "".join(c for c in nom_competition.upper() if c.isalnum())
        legende = (
            f"🏁 FULL TIME: {infos['home_name']} {infos['home_score']} - {infos['away_score']} {infos['away_name']}\n"
            f"🏆 {tag_comp}\n"
            f"📺 Suivez tous les résultats en direct sur #LiveSportTV #Football #Follow"
        )

        statut_fb = publier_photo_fb(img_path, legende)
        if statut_fb == "OK":
            vus.add(event_id)
            sauvegarder_memoire(vus)
            nouveaux_publies += 1
        elif statut_fb == "SPAM_LIMIT":
            print("🛑 Limite anti-spam Facebook détectée : arrêt immédiat du cycle.")
            break

    print(f"📊 Bilan Robot 1 : {total_termines} matchs terminés analysés | {ignores_passes} passés ignorés | {nouveaux_publies} publiés.")

if __name__ == "__main__":
    main()
        
