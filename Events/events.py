

import hashlib
import importlib.util
import io
import json
import os
import time

from datetime import datetime, time as clock_time
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops


# ============================================================
# ALLGEMEINE EINSTELLUNGEN
# ============================================================

ROOT = Path(__file__).resolve().parent
STATE_FILE = ROOT / "events_message.json"

API = "https://discord.com/api/v10"
TIMEZONE = ZoneInfo("Europe/Berlin")
DEFAULT_EVENT_TIME = clock_time(9, 0)

WIDTH = 1200
ROW_HEIGHT = 88

TITLE_FONT_SIZE = 48
NAME_FONT_SIZE = 36
DATE_FONT_SIZE = 30
STATUS_FONT_SIZE = 31

ATTENDANCE_TITLE_SIZE = 48
ATTENDANCE_NAME_SIZE = 36
ATTENDANCE_DATE_SIZE = 30
ATTENDANCE_STATUS_SIZE = STATUS_FONT_SIZE

BACKGROUND = (35, 39, 47)
NAME_COLOR = "#F5F7FB"
DATE_COLOR = "#C5CAD4"
STARTED_COLOR = "#83D9AC"
UPCOMING_COLOR = "#F29B72"


# ============================================================
# BEREICHSMODULE
# ============================================================

CATEGORIES = (
    {
        "key": "anwesenheitslisten",
        "title": "Anwesenheitslisten",
        "module": "Anwesenheit/anwesenheitslisten.py",
        "banner": "Anwesenheit/anwesenheitslisten.png",
        "color": 0x25A9A6,
    },
    {
        "key": "daeva_paesse",
        "title": "Daeva-Pässe",
        "module": "Daeva-Pass/daeva_pässe.py",
        "banner": "Daeva-Pass/daeva_pässe.png",
        "color": 0x279B59,
    },
    {
        "key": "ingame_events",
        "title": "Ingame-Events",
        "module": "In-Game/ingame.py",
        "banner": "In-Game/ingame_events.png",
        "color": 0x2779BB,
    },
    {
        "key": "community_events",
        "title": "Community-Events",
        "module": "Community/community.py",
        "banner": "Community/community_events.png",
        "color": 0xB83B91,
    },
    {
        "key": "twitch_drops",
        "title": "Twitch Drops",
        "module": "Twitch/twitch.py",
        "banner": "Twitch/twitch_drops.png",
        "color": 0x8953CF,
    },
    {
        "key": "geschenkcodes",
        "title": "Gutscheincodes",
        "module": "Gutschein/gutscheincodes.py",
        "banner": "Gutschein/gutscheincodes.png",
        "color": 0x9299A3,
    },
)

HALLOWEEN_MODULE = "Halloween/halloween.py"

HELPER_CATEGORIES = (
    ("Halloween", "halloween_2026", "🎃"),
    ("Anwesenheitslisten", "anwesenheitslisten", "📅"),
    ("Daeva-Pässe", "daeva_paesse", "📘"),
    ("Ingame-Events", "ingame_events", "⚔️"),
    ("Community-Events", "community_events", "🎉"),
    ("Twitch Drops", "twitch_drops", "🎁"),
    ("Gutscheincodes", "geschenkcodes", "🎟️"),
)

HALLOWEEN_END = "2026-11-04T09:00:00+01:00"


# ============================================================
# MODULE LADEN
# ============================================================

def load_module(relative_path, name):
    path = ROOT / relative_path

    if not path.is_file():
        raise FileNotFoundError(
            f"Bereichsmodul fehlt: {relative_path}"
        )

    spec = importlib.util.spec_from_file_location(name, path)

    if spec is None or spec.loader is None:
        raise RuntimeError(
            f"Modul kann nicht geladen werden: {path}"
        )

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_events(category):
    module = load_module(
        category["module"],
        "nyerk24_" + category["key"],
    )

    events = getattr(module, "EVENTS", None)

    if events is None:
        raise RuntimeError(
            f"{category['module']} enthält keine EVENTS"
        )

    if not isinstance(events, (list, tuple)):
        raise TypeError(
            f"EVENTS muss eine Liste oder ein Tupel sein: "
            f"{category['module']}"
        )

    return list(events)


# ============================================================
# ZEITBERECHNUNG
# ============================================================

def parse_datetime(value):
    raw = str(value)
    parsed = datetime.fromisoformat(raw)

    if parsed.tzinfo is None:
        if "T" not in raw and " " not in raw:
            parsed = datetime.combine(
                parsed.date(),
                DEFAULT_EVENT_TIME,
            )

        parsed = parsed.replace(tzinfo=TIMEZONE)

    return parsed.astimezone(TIMEZONE)


def start_time(event):
    return parse_datetime(event["start"])


def end_time(event):
    if not event.get("end"):
        return datetime(9998, 12, 31, tzinfo=TIMEZONE)
    return parse_datetime(event["end"])


def event_status(event, now=None):
    now = now or datetime.now(TIMEZONE)

    # Offizielle Endzeiten bleiben in den Daten und in der Anzeige erhalten.
    # Ein Ende um 08:59 wird beim gemeinsamen 09:00-Lauf ausgeblendet.
    end = end_time(event)
    if end.hour == 8 and end.minute == 59 and end.second == 0:
        end = end.replace(hour=9, minute=0)
    if now >= end:
        return None

    if now < start_time(event):
        return "KOMMEND"

    return "GESTARTET"


def sorted_events(events):
    now = datetime.now(TIMEZONE)

    started = []
    upcoming = []

    for event in events:
        status = event_status(event, now)

        if status == "GESTARTET":
            started.append(event)
        elif status == "KOMMEND":
            upcoming.append(event)

    started.sort(
        key=lambda event: (
            end_time(event).timestamp(),
            -start_time(event).timestamp(),
        )
    )

    upcoming.sort(key=start_time)

    return started + upcoming


# ============================================================
# SCHRIFTEN UND BILDER
# ============================================================

def font(size, bold=True):
    filename = (
        "DejaVuSans-Bold.ttf"
        if bold else "DejaVuSans.ttf"
    )

    return ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/" + filename,
        size,
    )


def ellipsize(draw, value, max_width, text_font):
    """Kürzt nur den angezeigten Text, nie die Schriftgröße."""
    value = str(value)

    if draw.textbbox((0, 0), value, font=text_font)[2] <= max_width:
        return value

    ellipsis = "…"

    while value and draw.textbbox(
        (0, 0), value + ellipsis, font=text_font
    )[2] > max_width:
        value = value[:-1]

    return value.rstrip() + ellipsis if value else ellipsis


def image_to_png(image):
    output = io.BytesIO()

    image.convert("RGB").save(
        output,
        format="PNG",
        optimize=True,
    )

    return output.getvalue()


# ============================================================
# EVENTNAMEN
# ============================================================

def display_name(event):
    name = str(event["name"])

    replacements = {
        "Transcendence Dungeon Leaderboard":
            "Transcendence Leaderboard",
        "Süßes oder Saures!":
            "Süßes oder Saures",
    }

    return replacements.get(name, name)


# ============================================================
# EVENTZEILEN ZEICHNEN
# ============================================================

def event_date_range(event):
    """Kompakter Datumsbereich ohne Uhrzeit in der Übersicht."""
    start = start_time(event)
    if not event.get("end"):
        return f"Seit {start:%d.%m.}"
    end = end_time(event)
    return f"{start:%d.%m.}–{end:%d.%m.}"


def explicit_start_label(event):
    """Nur eine ausdrücklich hinterlegte Startuhrzeit anzeigen."""
    raw = str(event["start"])
    if "T" not in raw and " " not in raw:
        return None
    if event.get("maintenance"):
        return None
    return f"Start: {start_time(event):%H:%M} Uhr"


def draw_events(image, events, top, attendance=False, category_key=None):
    draw = ImageDraw.Draw(image)
    now = datetime.now(TIMEZONE)
    name_font = font(32 if category_key == "geschenkcodes" else NAME_FONT_SIZE)
    date_font = font(DATE_FONT_SIZE, bold=False)
    status_font = font(STATUS_FONT_SIZE)
    start_font = font(24, bold=False)

    date_x = 610

    for index, event in enumerate(events):
        y0 = top + index * ROW_HEIGHT
        y1 = y0 + ROW_HEIGHT - 1
        center = y0 + ROW_HEIGHT // 2
        color = (35, 39, 47) if index % 2 == 0 else (33, 37, 45)
        draw.rectangle((0, y0, WIDTH - 1, y1), fill=color)
        if index:
            draw.line((28, y0, WIDTH - 28, y0), fill=(62, 69, 80), width=1)

        status = event_status(event, now)
        if status is None:
            continue

        # Eventnamen und bisherige Kürzung bleiben unverändert.
        shown_name = ellipsize(draw, display_name(event), 505, name_font)
        draw.text((30, center), shown_name, font=name_font, anchor="lm", fill=NAME_COLOR)

        # Feste Startzeit nur anzeigen, solange das Event noch kommend ist.
        start_label = explicit_start_label(event) if status == "KOMMEND" else None
        date_y = center - 16 if start_label else center
        draw.text((date_x, date_y), event_date_range(event),
                  font=date_font, anchor="lm", fill=DATE_COLOR)
        if start_label:
            draw.text((date_x, center + 19), start_label,
                      font=start_font, anchor="lm", fill=DATE_COLOR)

        status_color = STARTED_COLOR if status == "GESTARTET" else UPCOMING_COLOR
        draw.text((1170, center), status, font=status_font, anchor="rm", fill=status_color)


# ============================================================
# KATEGORIE-ÜBERSCHRIFTEN
# ============================================================

TITLE_EFFECT_COLORS = {
    "anwesenheitslisten": (49, 133, 147),
    "daeva_paesse": (39, 155, 89),
    "ingame_events": (35, 105, 182),
    "community_events": (181, 48, 126),
    "twitch_drops": (111, 58, 184),
    "geschenkcodes": (137, 149, 163),
}


def blend_color(a, b, fraction):
    return tuple(
        round(x * (1 - fraction) + y * fraction)
        for x, y in zip(a, b)
    )


def draw_category_title(image, category, center_y):
    key = category["key"]
    title_font = font(TITLE_FONT_SIZE)
    title = category["title"]

    accent = TITLE_EFFECT_COLORS.get(
        key, (140, 165, 190)
    )

    accent_strength = (
        0.72 if key == "anwesenheitslisten" else 0.78
    )

    mask = Image.new("L", image.size, 0)

    ImageDraw.Draw(mask).text(
        (WIDTH // 2, center_y),
        title,
        font=title_font,
        anchor="mm",
        fill=255,
    )

    bounds = mask.getbbox()

    if bounds is None:
        return

    x0, y0, x1, y1 = bounds
    letter_height = max(1, y1 - y0 - 1)

    face = Image.new(
        "RGB", image.size, (250, 252, 254)
    )

    face_draw = ImageDraw.Draw(face)

    for y in range(y0, y1):
        t = (y - y0) / letter_height

        if t < 0.34:
            color = blend_color(
                (253, 254, 255),
                (228, 240, 243),
                t / 0.34,
            )
        elif t < 0.72:
            color = blend_color(
                (228, 240, 243),
                blend_color(
                    (228, 240, 243),
                    accent,
                    0.32,
                ),
                (t - 0.34) / 0.38,
            )
        else:
            color = blend_color(
                blend_color(
                    (228, 240, 243),
                    accent,
                    0.32,
                ),
                blend_color(
                    (228, 240, 243),
                    accent,
                    accent_strength,
                ),
                (t - 0.72) / 0.28,
            )

        if key != "anwesenheitslisten" and t >= 0.72:
            taper = (t - 0.72) / 0.28

            color = blend_color(
                color,
                (227, 224, 235),
                0.36 * taper * taper,
            )

        face_draw.line(
            (x0, y, x1, y),
            fill=color,
        )

    image.paste(face, (0, 0), mask)

    upper = Image.new("L", image.size, 0)
    upper.paste(mask, (0, -1))

    upper_edge = ImageChops.subtract(
        mask, upper
    ).point(lambda p: round(p * 0.22))

    highlight = Image.new(
        "RGBA",
        image.size,
        (255, 255, 255, 0),
    )

    highlight.putalpha(upper_edge)
    image.paste(highlight, (0, 0), highlight)

    line_y = min(image.height - 16, y1 + 9)

    half_width = min(
        245,
        max(150, (x1 - x0) // 2 + 32),
    )

    glow = Image.new(
        "RGBA",
        image.size,
        (0, 0, 0, 0),
    )

    gd = ImageDraw.Draw(glow)

    for dx in range(-half_width, half_width + 1):
        t = 1 - abs(dx) / half_width
        fade = t * t * (3 - 2 * t)
        x = WIDTH // 2 + dx

        gd.point(
            (x, line_y),
            fill=(
                *blend_color(
                    accent,
                    (216, 238, 242),
                    0.55,
                ),
                round(205 * fade),
            ),
        )

        gd.point(
            (x, line_y + 1),
            fill=(*accent, round(115 * fade)),
        )

        for depth in range(2, 17):
            alpha = round(
                29 * fade *
                ((17 - depth) / 15) ** 2
            )

            if alpha:
                gd.point(
                    (x, line_y + depth),
                    fill=(*accent, alpha),
                )

    image.paste(glow, (0, 0), glow)

    soft = Image.new(
        "RGBA",
        image.size,
        (*accent, 0),
    )

    alpha = glow.getchannel("A").filter(
        ImageFilter.GaussianBlur(3.0)
    )

    alpha = alpha.point(
        lambda p: round(p * 0.12)
    )

    soft.putalpha(alpha)
    image.paste(soft, (0, 0), soft)


# ============================================================
# KATEGORIEBANNER
# ============================================================

def create_category_image(category, events):
    events = sorted_events(events)

    banner_path = ROOT / category["banner"]

    with Image.open(banner_path) as source:
        banner = source.convert("RGB")

    if banner.width != WIDTH:
        raise RuntimeError(
            f"Banner muss {WIDTH} Pixel breit sein: "
            f"{banner_path}"
        )

    banner_height = banner.height

    if banner_height < 65:
        raise RuntimeError(
            f"Banner zu niedrig: {banner_path}"
        )

    header_height = banner_height + 45
    height = header_height + max(1, len(events)) * ROW_HEIGHT
    if category["key"] == "geschenkcodes":
        height += 58

    image = Image.new(
        "RGB",
        (WIDTH, height),
        BACKGROUND,
    )

    image.paste(banner, (0, 0))
    draw = ImageDraw.Draw(image)

    edge_colors = [
        banner.getpixel((x, banner_height - 1))
        for x in range(WIDTH)
    ]

    for y in range(banner_height, header_height):
        progress = (
            (y - banner_height + 1) / 45
        ) ** 0.72

        for x in range(WIDTH):
            source = edge_colors[x]

            color = tuple(
                round(
                    source[channel] * (1 - progress)
                    + BACKGROUND[channel] * progress
                )
                for channel in range(3)
            )

            draw.point(
                (x, y),
                fill=color,
            )

    draw_category_title(
        image,
        category,
        banner_height // 2,
    )

    if events:
        draw_events(
            image,
            events,
            header_height,
            attendance=(
                category["key"] == "anwesenheitslisten"
            ),
            category_key=category["key"],
        )
    else:
        # Auch leere Kategorien behalten ihren Banner und eine Statuszeile.
        draw.rectangle((0, header_height, WIDTH - 1, height - 1), fill=BACKGROUND)
        draw.text(
            (WIDTH // 2, header_height + ROW_HEIGHT // 2),
            "– Keine –",
            font=font(30, bold=False),
            anchor="mm",
            fill=DATE_COLOR,
        )

    if category["key"] == "geschenkcodes":
        draw = ImageDraw.Draw(image)
        draw.text(
            (WIDTH // 2, height - 29),
            "Einstellungen → Sonstiges → Konto → Gutscheincode eingeben",
            font=font(25, bold=False),
            anchor="mm",
            fill=DATE_COLOR,
        )

    return image_to_png(image)


# ============================================================
# ALLGEMEINER HINWEIS UNTER DER GESAMTEN EVENTÜBERSICHT
# ============================================================

def create_overview_note():
    image = Image.new("RGB", (WIDTH, 112), BACKGROUND)
    draw = ImageDraw.Draw(image)
    note_font = font(29, bold=False)
    lines = (
        "Events beginnen und enden standardmäßig mit der wöchentlichen",
        "Serverwartung, sofern keine abweichenden Uhrzeiten angegeben sind.",
    )
    for y, line in zip((34, 75), lines):
        draw.text((WIDTH // 2, y), line, font=note_font,
                  anchor="mm", fill="#C8CDD6")
    return image_to_png(image)


# ============================================================
# HALLOWEEN
# ============================================================

def halloween_banner():
    halloween = load_module(
        HALLOWEEN_MODULE,
        "nyerk24_halloween",
    )

    data = halloween.banner(
        halloween.status()
    )

    with Image.open(io.BytesIO(data)) as image:
        if image.size != (1200, 220):
            raise RuntimeError(
                "Halloween-Banner muss 1200x220 sein"
            )

        return image_to_png(
            image.convert("RGB")
        )


# ============================================================
# GESAMTÜBERSICHT
# ============================================================

def prepare_overview():
    images = []
    embeds = []

    # Halloween bleibt als Vorlage erhalten, wird nach dem Ende ausgeblendet.
    halloween_visible = datetime.now(TIMEZONE) < parse_datetime(HALLOWEEN_END)
    if halloween_visible:
        images.append(("00_halloween.png", halloween_banner()))
        embeds.append({
            "color": 0xFF7100,
            "image": {"url": "attachment://00_halloween.png"},
        })

    for index, category in enumerate(
        CATEGORIES, start=1
    ):
        module_path = ROOT / category["module"]
        banner_path = ROOT / category["banner"]

        if category["key"] != "anwesenheitslisten":
            if not module_path.is_file():
                print(
                    f"Überspringe {category['title']}: "
                    f"Modul fehlt ({category['module']})"
                )
                continue

            if not banner_path.is_file():
                print(
                    f"Überspringe {category['title']}: "
                    f"Banner fehlt ({category['banner']})"
                )
                continue

        events = load_events(category)

        filename = (
            f"{index:02d}_{category['key']}.png"
        )

        data = create_category_image(
            category,
            events,
        )

        images.append(
            (filename, data)
        )

        embeds.append({
            "color": category["color"],
            "image": {
                "url": f"attachment://{filename}"
            },
        })

        print(
            f"{category['title']}: "
            f"{len(sorted_events(events))} "
            "sichtbare Events"
        )

    # Eigenständiger Hinweis nach ALLEN Kategorien, nicht im Twitch-Banner.
    note_filename = "99_allgemeiner_hinweis.png"
    images.append((note_filename, create_overview_note()))
    embeds.append({
        "color": 0x555B66,
        "image": {"url": f"attachment://{note_filename}"},
    })

    return images, embeds


# ============================================================
# ÄNDERUNGEN ERKENNEN
# ============================================================

def overview_hash(images, embeds):
    digest = hashlib.sha256()

    for filename, data in images:
        digest.update(
            filename.encode("utf-8")
        )
        digest.update(data)

    digest.update(
        json.dumps(
            embeds,
            sort_keys=True,
        ).encode("utf-8")
    )

    return digest.hexdigest()


# ============================================================
# STATUSDATEI
# ============================================================

def load_state():
    if not STATE_FILE.exists():
        return {}

    state = json.loads(
        STATE_FILE.read_text(encoding="utf-8")
    )

    if not isinstance(state, dict):
        raise RuntimeError(
            "Ungültige events_message.json"
        )

    return state


def save_state(state):
    temporary = STATE_FILE.with_suffix(".tmp")

    temporary.write_text(
        json.dumps(
            state,
            ensure_ascii=False,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )

    temporary.replace(STATE_FILE)


# ============================================================
# DISCORD API
# ============================================================

def api_request(method, url, session=None, **kwargs):
    client = session or requests
    kwargs.setdefault("timeout", 60)

    for attempt in range(10):
        response = client.request(
            method,
            url,
            **kwargs,
        )

        if response.status_code == 429:
            if attempt == 9:
                return response

            try:
                delay = float(
                    response.json().get(
                        "retry_after", 1
                    )
                )
            except (ValueError, TypeError):
                delay = 1

            time.sleep(
                max(0.5, delay + 0.3)
            )
            continue

        if response.status_code in (
            500, 502, 503, 504
        ):
            if method.upper() == "POST":
                raise RuntimeError(
                    "Discord-Fehler beim POST. "
                    "Vor erneutem Start prüfen, "
                    "ob eine Nachricht erstellt wurde."
                )

            if attempt == 9:
                return response

            time.sleep(
                min(2 ** attempt, 15)
            )
            continue

        return response

    raise RuntimeError(
        "Discord-Anfrage fehlgeschlagen"
    )


def checked(response, label):
    if not response.ok:
        raise RuntimeError(
            f"{label}: HTTP {response.status_code}: "
            f"{response.text[:800]}"
        )

    return (
        response.json()
        if response.content
        else {}
    )


# ============================================================
# EVENT HELPER
# ============================================================

def visible_helper_categories():
    """Nur Kategorien mit mindestens einem laufenden oder kommenden Event."""
    visible = []
    for label, value, emoji in HELPER_CATEGORIES:
        if value == "halloween_2026":
            if datetime.now(TIMEZONE) < parse_datetime(HALLOWEEN_END):
                visible.append((label, value, emoji))
            continue

        category = next((item for item in CATEGORIES if item["key"] == value), None)
        if category is None:
            continue
        if not (ROOT / category["module"]).is_file():
            continue
        if sorted_events(load_events(category)):
            visible.append((label, value, emoji))
    return visible


def helper_payload():
    categories = visible_helper_categories()
    if not categories:
        return {
            "content": "",
            "embeds": [{
                "title": "Nyerk24 · Event Helper",
                "description": "Aktuell sind keine Events verfügbar.",
                "color": 0xD6B05E,
            }],
            "components": [],
            "allowed_mentions": {"parse": []},
        }
    return {
        "content": "",
        "embeds": [{
            "title": "Nyerk24 · Event Helper",
            "description": (
                "Hier findest du die Belohnungen "
                "zu den jeweiligen Events."
            ),
            "color": 0xD6B05E,
        }],
        "components": [{
            "type": 1,
            "components": [{
                "type": 3,
                "custom_id": "event:menu:category",
                "placeholder": "Eventkategorie auswählen",
                "min_values": 1,
                "max_values": 1,
                "options": [
                    {
                        "label": label,
                        "value": value,
                        "emoji": {"name": emoji},
                    }
                    for label, value, emoji
                    in categories
                ],
            }],
        }],
        "allowed_mentions": {
            "parse": []
        },
    }


def helper_candidates(state):
    candidates = []

    records = [
        state.get(
            "overview_v6", {}
        ).get("helper_message_id"),

        state.get(
            "overview_v2", {}
        ).get("helper", {}).get("message_id"),

        state.get(
            "halloween_2026", {}
        ).get("helper_message_id"),
    ]

    for value in records:
        if value and str(value) not in candidates:
            candidates.append(
                str(value)
            )

    return candidates


def ensure_helper(
    bot,
    channel_id,
    state,
    overview_message_id,
):
    try:
        me = checked(
            api_request(
                "GET",
                f"{API}/users/@me",
                session=bot,
            ),
            "Bot prüfen",
        )

        bot_id = str(me["id"])

        for message_id in helper_candidates(state):
            response = api_request(
                "GET",
                (
                    f"{API}/channels/{channel_id}"
                    f"/messages/{message_id}"
                ),
                session=bot,
            )

            if response.status_code in (403, 404):
                continue

            message = checked(
                response,
                "Helper prüfen",
            )

            if str(
                message.get(
                    "author", {}
                ).get("id", "")
            ) != bot_id:
                continue

            if int(message_id) < int(overview_message_id):
                continue

            # Bestehenden Helper aktualisieren:
            # neuer Text, goldene Farbe, gleiche Auswahl.
            response = api_request(
                "PATCH",
                (
                    f"{API}/channels/{channel_id}"
                    f"/messages/{message_id}"
                ),
                session=bot,
                json=helper_payload(),
            )

            if not response.ok:
                print(
                    "WARNUNG: Helper-Update:",
                    response.status_code,
                    response.text[:300],
                )
                continue

            state.setdefault(
                "overview_v6", {}
            )["helper_message_id"] = message_id

            save_state(state)

            print(
                "Bestehender Helper:",
                message_id,
            )
            return

        response = api_request(
            "POST",
            (
                f"{API}/channels/{channel_id}"
                "/messages"
            ),
            session=bot,
            json=helper_payload(),
        )

        if response.status_code == 403:
            print(
                "FEHLER: Helper HTTP 403:",
                response.text,
            )
            return

        message = checked(
            response,
            "Helper veröffentlichen",
        )

        old_helper_ids = helper_candidates(state)

        for old_id in old_helper_ids:
            if old_id == str(message["id"]):
                continue

            old_response = api_request(
                "GET",
                (
                    f"{API}/channels/{channel_id}"
                    f"/messages/{old_id}"
                ),
                session=bot,
            )

            if not old_response.ok:
                continue

            old_message = old_response.json()

            if str(
                old_message.get(
                    "author", {}
                ).get("id", "")
            ) != bot_id:
                continue

            old_component_ids = [
                component.get("custom_id")
                for row in old_message.get(
                    "components", []
                )
                for component in row.get(
                    "components", []
                )
            ]

            if "event:menu:category" in old_component_ids:
                api_request(
                    "DELETE",
                    (
                        f"{API}/channels/{channel_id}"
                        f"/messages/{old_id}"
                    ),
                    session=bot,
                )

        state.setdefault(
            "overview_v6", {}
        )["helper_message_id"] = str(
            message["id"]
        )

        save_state(state)

        print(
            "Neuer Helper:",
            message["id"],
        )

    except Exception as error:
        print(
            "WARNUNG: Helper:",
            error,
        )


# ============================================================
# DISCORD-SYNCHRONISIERUNG
# ============================================================

def main():
    state = load_state()

    webhook = (
        os.environ["EVENTS_WEBHOOK"]
        .strip()
        .split("?", 1)[0]
        .rstrip("/")
    )

    bot = requests.Session()

    bot.headers["Authorization"] = (
        "Bot " + os.environ["DISCORD_BOT"].strip()
    )

    webhook_info = checked(
        api_request(
            "GET",
            webhook,
        ),
        "Webhook prüfen",
    )

    channel_id = str(
        webhook_info["channel_id"]
    )

    webhook_id = str(
        webhook_info["id"]
    )

    images, embeds = prepare_overview()
    digest = overview_hash(images, embeds)

    record = state.setdefault(
        "overview_v6", {}
    )

    message_id = str(
        record.get("message_id") or ""
    )

    needs_update = True

    if message_id:
        response = api_request(
            "GET",
            (
                f"{API}/channels/{channel_id}"
                f"/messages/{message_id}"
            ),
            session=bot,
        )

        if response.status_code == 404:
            raise RuntimeError(
                "Gespeicherte Eventübersicht "
                "nicht gefunden. "
                "Kein automatischer Doppelpost."
            )

        message = checked(
            response,
            "Übersicht prüfen",
        )

        if str(
            message.get("webhook_id") or ""
        ) != webhook_id:
            raise RuntimeError(
                "Nachricht gehört nicht "
                "zum erwarteten Webhook."
            )

        needs_update = (
            record.get("hash") != digest
        )

    if needs_update:
        payload = {
            "content": "",
            "embeds": embeds,
            "allowed_mentions": {
                "parse": []
            },
            "attachments": [
                {
                    "id": index,
                    "filename": filename,
                }
                for index, (filename, _)
                in enumerate(images)
            ],
        }

        multipart = {
            "payload_json": (
                None,
                json.dumps(
                    payload,
                    ensure_ascii=False,
                ),
            )
        }

        for index, (filename, data) in enumerate(images):
            multipart[f"files[{index}]"] = (
                filename,
                data,
                "image/png",
            )

        if message_id:
            response = api_request(
                "PATCH",
                f"{webhook}/messages/{message_id}",
                files=multipart,
                timeout=120,
            )
        else:
            response = api_request(
                "POST",
                webhook,
                params={"wait": "true"},
                files=multipart,
                timeout=120,
            )

        message = checked(
            response,
            "Übersicht veröffentlichen",
        )

        record["message_id"] = str(
            message["id"]
        )

        record["hash"] = digest

        save_state(state)

        print(
            "Übersicht aktualisiert:",
            message["id"],
        )

    else:
        print(
            "Übersicht unverändert."
        )

    ensure_helper(
        bot,
        channel_id,
        state,
        record["message_id"],
    )

    print(
        "Events-Synchronisierung abgeschlossen."
    )


# ============================================================
# START
# ============================================================

if __name__ == "__main__":
    main()
