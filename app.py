from flask import Flask, render_template, url_for, redirect, request, session
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    login_required,
    logout_user,
    current_user,
)
from werkzeug.security import check_password_hash, generate_password_hash
from pathlib import Path
import sqlite3
from datetime import date, datetime
import json
import os
import random
import xml.etree.ElementTree as ET
from datetime import timedelta
import calendar

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret")
login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.init_app(app)

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
DB_PATH = Path("trackerdata.db")
TEXT_XML_PATH = Path("static") / "texts" / "text.xml"
DEFAULT_CHECKLIST_ITEMS = [
    "Did some exercise",
    "Meditated",
    "Streaching",
    "Studied",
    "Read a bit",
]
CHECKLIST_CONFIG_PATH = Path("data") / "checklist.json"
DEFAULT_TITLES = {
    "app_title": "Personal Tracker",
    "tracker1_title": "Days with no drinks",
    "tracker2_title": "Days without using delivery apps",
}
TITLES_CONFIG_PATH = Path("data") / "titles.json"
DEFAULT_DESCRIPTIONS = {
    "tracker1_description": "A tracker to mark days without drinking alcohol drinks.",
    "tracker2_description": "A tracker to mark days without buying food on the delivery apps.",
}
DESCRIPTIONS_CONFIG_PATH = Path("data") / "descriptions.json"
DEFAULT_THEME = "night"
THEME_CONFIG_PATH = Path("data") / "theme.json"
DEFAULT_FONT = "roboto"
FONT_CONFIG_PATH = Path("data") / "font.json"
DEFAULT_VARIANT_SESSION_KEY = "default_variant"
DEFAULT_VARIANT_DATE_KEY = "default_variant_date"


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notracker1 (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                note TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notracker2 (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                note TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                location TEXT NOT NULL,
                notes TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS checklist (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                result TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user TEXT NOT NULL UNIQUE,
                pwd TEXT NOT NULL
            )
            """
        )
        ensure_column(conn, "notracker1", "location", "TEXT")
        ensure_column(conn, "notracker2", "location", "TEXT")
        ensure_column(conn, "notes", "weather", "TEXT")


def ensure_column(conn, table_name, column_name, column_type):
    columns = {row[1] for row in conn.execute(f"PRAGMA table_info({table_name})")}
    if column_name not in columns:
        conn.execute(
            f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}"
        )


init_db()


def add_tracker1_entry(entry_date, note, location):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO notracker1 (date, note, location) VALUES (?, ?, ?)",
            (entry_date, note, location),
        )
        conn.commit()


def add_tracker2_entry(entry_date, note, location):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO notracker2 (date, note, location) VALUES (?, ?, ?)",
            (entry_date, note, location),
        )
        conn.commit()


def get_tracker1_entries():
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        return conn.execute(
            "SELECT id, date, note, location FROM notracker1 ORDER BY date DESC, id DESC"
        ).fetchall()


def get_tracker2_entries():
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        return conn.execute(
            "SELECT id, date, note, location FROM notracker2 ORDER BY date DESC, id DESC"
        ).fetchall()


def add_note_entry(entry_date, location, weather, notes):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO notes (date, location, weather, notes) VALUES (?, ?, ?, ?)",
            (entry_date, location, weather, notes),
        )
        conn.commit()


def get_note_entries():
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        return conn.execute(
            "SELECT id, date, location, weather, notes FROM notes ORDER BY date DESC, id DESC"
        ).fetchall()


def get_entries_by_date_range(table_name, columns, start_date, end_date):
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cols = ", ".join(columns)
        return conn.execute(
            f"SELECT {cols} FROM {table_name} WHERE date BETWEEN ? AND ? ORDER BY date DESC, id DESC",
            (start_date, end_date),
        ).fetchall()


def get_entries_by_date(table_name, columns, selected_date):
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cols = ", ".join(columns)
        return conn.execute(
            f"SELECT {cols} FROM {table_name} WHERE date = ? ORDER BY date DESC, id DESC",
            (selected_date,),
        ).fetchall()


def parse_selected_date(date_value):
    if not date_value:
        return None
    try:
        return datetime.strptime(date_value, "%Y-%m-%d").date()
    except ValueError:
        return None


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        user = get_user_by_username(username)
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for("index"))
        return render_template("login.html", error="Invalid credentials.")
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


def get_locations_from_table(table_name):
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            f"SELECT location FROM {table_name} WHERE location IS NOT NULL AND location != ''"
        ).fetchall()
        return [row[0] for row in rows]


def continent_from_location(location):
    if not location:
        return None
    loc = location.lower()
    continent_keywords = {
        "Americas": [
            "united states",
            "usa",
            "canada",
            "mexico",
            "brazil",
            "argentina",
            "chile",
            "peru",
            "colombia",
            "uruguay",
            "paraguay",
            "bolivia",
            "ecuador",
            "venezuela",
        ],
        "Europe": [
            "united kingdom",
            "uk",
            "england",
            "scotland",
            "wales",
            "ireland",
            "france",
            "germany",
            "italy",
            "spain",
            "portugal",
            "netherlands",
            "belgium",
            "switzerland",
            "austria",
            "sweden",
            "norway",
            "finland",
            "denmark",
            "poland",
            "czech",
            "czechia",
            "greece",
            "romania",
            "bulgaria",
            "hungary",
            "serbia",
            "croatia",
            "slovenia",
            "slovakia",
            "ukraine",
            "russia",
            "turkey",
        ],
        "Africa": [
            "south africa",
            "nigeria",
            "kenya",
            "egypt",
            "morocco",
            "ghana",
            "ethiopia",
            "tanzania",
            "uganda",
            "algeria",
            "tunisia",
        ],
        "Asia": [
            "china",
            "japan",
            "korea",
            "india",
            "pakistan",
            "bangladesh",
            "thailand",
            "vietnam",
            "indonesia",
            "philippines",
            "singapore",
            "malaysia",
            "taiwan",
            "iran",
            "iraq",
            "israel",
            "saudi",
            "united arab emirates",
            "uae",
            "qatar",
        ],
        "Oceania": [
            "australia",
            "new zealand",
        ],
    }
    for continent, keywords in continent_keywords.items():
        if any(keyword in loc for keyword in keywords):
            return continent
    return None


def build_world_markers(locations):
    continent_centers = {
        "Americas": {"x": 23, "y": 52},
        "Europe": {"x": 52, "y": 33},
        "Africa": {"x": 50, "y": 58},
        "Asia": {"x": 72, "y": 42},
        "Oceania": {"x": 84, "y": 73},
    }
    def spiral_offsets(count, spacing):
        offsets = [(0, 0)]
        if count <= 1:
            return offsets
        x = y = 0
        step = 1
        directions = [(1, 0), (0, 1), (-1, 0), (0, -1)]
        dir_index = 0
        while len(offsets) < count:
            for _ in range(2):
                dx, dy = directions[dir_index % 4]
                for _ in range(step):
                    if len(offsets) >= count:
                        break
                    x += dx
                    y += dy
                    offsets.append((x * spacing, y * spacing))
                dir_index += 1
            step += 1
        return offsets

    counts = {key: 0 for key in continent_centers}
    markers = []
    spacing = 10
    offsets_cache = {}
    for location in locations:
        continent = continent_from_location(location)
        if not continent:
            continue
        idx = counts[continent]
        counts[continent] += 1
        if continent not in offsets_cache or idx >= len(offsets_cache[continent]):
            offsets_cache[continent] = spiral_offsets(counts[continent], spacing)
        dx, dy = offsets_cache[continent][idx]
        center = continent_centers[continent]
        markers.append(
            {
                "continent": continent,
                "x": center["x"],
                "y": center["y"],
                "dx": dx,
                "dy": dy,
            }
        )
    return markers


def get_entry_count(table_name):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()
        return row[0] if row else 0


def build_month_calendar(entries, year=None, month=None):
    if year is None or month is None:
        today = date.today()
        year = today.year
        month = today.month
    year = int(year)
    month = int(month)
    month_matrix = calendar.monthcalendar(year, month)
    day_counts = {}
    for entry in entries:
        try:
            entry_date = datetime.strptime(entry["date"], "%Y-%m-%d").date()
        except ValueError:
            continue
        if entry_date.year == year and entry_date.month == month:
            day_counts[entry_date.day] = day_counts.get(entry_date.day, 0) + 1
    return {
        "year": year,
        "month": calendar.month_name[month],
        "month_num": month,
        "weeks": month_matrix,
        "day_counts": day_counts,
    }


def parse_month_year(month_value, year_value):
    try:
        month_num = int(month_value)
        year_num = int(year_value)
    except (TypeError, ValueError):
        return None
    if 1 <= month_num <= 12 and 1900 <= year_num <= 2100:
        return year_num, month_num
    return None


def get_gallery_images(
    name_prefix=None,
    subdir=None,
    suffix=None,
    fallback_variant=None,
    fallback_suffix=None,
):
    images_dir = Path(app.static_folder) / "images"
    if subdir:
        images_dir = images_dir / subdir
    if not images_dir.exists():
        return []

    image_files = [
        f for f in images_dir.iterdir()
        if f.is_file() and f.suffix.lower() in ALLOWED_EXTENSIONS
    ]
    if name_prefix:
        prefix = name_prefix.strip().lower()
        image_files = [f for f in image_files if f.stem.lower().startswith(prefix)]
    if suffix:
        suffix_lower = suffix.lower()
        image_files = [f for f in image_files if f.stem.lower().endswith(suffix_lower)]
    image_files.sort(key=lambda p: p.name.lower())
    if not image_files:
        variant = fallback_variant or get_default_variant()
        fallback_stem = f"{variant}{fallback_suffix or ''}".lower()
        fallback_files = [
            f
            for f in images_dir.iterdir()
            if f.is_file()
            and f.suffix.lower() in ALLOWED_EXTENSIONS
            and f.stem.lower() == fallback_stem
        ]
        if fallback_files:
            fallback_files.sort(key=lambda p: p.name.lower())
            if subdir:
                return [
                    url_for("static", filename=f"images/{subdir}/{fallback_files[0].name}")
                ]
            return [url_for("static", filename=f"images/{fallback_files[0].name}")]
    if subdir:
        return [
            url_for("static", filename=f"images/{subdir}/{f.name}") for f in image_files
        ]
    return [url_for("static", filename=f"images/{f.name}") for f in image_files]


def is_default_variant(stem):
    if not stem.lower().startswith("default"):
        return False
    suffix = stem[7:]
    return suffix == "" or suffix.isdigit()


def get_default_variant():
    today_key = date.today().isoformat()
    cached = session.get(DEFAULT_VARIANT_SESSION_KEY)
    cached_date = session.get(DEFAULT_VARIANT_DATE_KEY)
    if cached and cached_date == today_key:
        return cached
    images_dir = Path(app.static_folder) / "images"
    variants = []
    if images_dir.exists():
        for file in images_dir.iterdir():
            if not file.is_file() or file.suffix.lower() not in ALLOWED_EXTENSIONS:
                continue
            if is_default_variant(file.stem):
                variants.append(file.stem)
    if not variants:
        variants = ["default"]
    choice = random.choice(sorted(set(variants)))
    session[DEFAULT_VARIANT_SESSION_KEY] = choice
    session[DEFAULT_VARIANT_DATE_KEY] = today_key
    return choice


def load_text_entries():
    if not TEXT_XML_PATH.exists():
        return []
    try:
        tree = ET.parse(TEXT_XML_PATH)
    except ET.ParseError:
        return []

    entries = []
    for entry in tree.getroot().findall("Entry"):
        name = (entry.findtext("G") or "").strip()
        motivation = (entry.findtext("MotivationText") or "").strip()
        thoughts = (entry.findtext("GThoughts") or "").strip()
        if name or motivation or thoughts:
            entries.append(
                {
                    "name": name,
                    "motivation": motivation,
                    "thoughts": thoughts,
                }
            )
    return entries


def load_titles():
    if TITLES_CONFIG_PATH.exists():
        try:
            data = json.loads(TITLES_CONFIG_PATH.read_text())
        except json.JSONDecodeError:
            return DEFAULT_TITLES
        if isinstance(data, dict):
            return {**DEFAULT_TITLES, **data}
    return DEFAULT_TITLES


def save_titles(titles):
    TITLES_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    TITLES_CONFIG_PATH.write_text(json.dumps(titles, indent=2))


def load_descriptions():
    if DESCRIPTIONS_CONFIG_PATH.exists():
        try:
            data = json.loads(DESCRIPTIONS_CONFIG_PATH.read_text())
        except json.JSONDecodeError:
            return DEFAULT_DESCRIPTIONS
        if isinstance(data, dict):
            return {**DEFAULT_DESCRIPTIONS, **data}
    return DEFAULT_DESCRIPTIONS


def save_descriptions(descriptions):
    DESCRIPTIONS_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    DESCRIPTIONS_CONFIG_PATH.write_text(json.dumps(descriptions, indent=2))


def load_theme():
    if THEME_CONFIG_PATH.exists():
        try:
            data = json.loads(THEME_CONFIG_PATH.read_text())
        except json.JSONDecodeError:
            return DEFAULT_THEME
        if data in ("day", "night", "80s"):
            return data
    return DEFAULT_THEME


def save_theme(theme_value):
    theme = theme_value if theme_value in ("day", "night", "80s") else DEFAULT_THEME
    THEME_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    THEME_CONFIG_PATH.write_text(json.dumps(theme, indent=2))


def load_font():
    if FONT_CONFIG_PATH.exists():
        try:
            data = json.loads(FONT_CONFIG_PATH.read_text())
        except json.JSONDecodeError:
            return DEFAULT_FONT
        if data in ("roboto", "oswald", "macondo"):
            return data
    return DEFAULT_FONT


def save_font(font_value):
    font = font_value if font_value in ("roboto", "oswald", "macondo") else DEFAULT_FONT
    FONT_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    FONT_CONFIG_PATH.write_text(json.dumps(font, indent=2))


@app.context_processor
def inject_titles():
    return {
        "titles": load_titles(),
        "descriptions": load_descriptions(),
        "theme": load_theme(),
        "font": load_font(),
    }


def load_checklist_items():
    if CHECKLIST_CONFIG_PATH.exists():
        try:
            data = json.loads(CHECKLIST_CONFIG_PATH.read_text())
        except json.JSONDecodeError:
            return DEFAULT_CHECKLIST_ITEMS
        if isinstance(data, list) and all(isinstance(item, str) for item in data):
            return data
    return DEFAULT_CHECKLIST_ITEMS


def save_checklist_items(items):
    CHECKLIST_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CHECKLIST_CONFIG_PATH.write_text(json.dumps(items, indent=2))


def get_featured_entry(text_entries):
    if not text_entries:
        session.pop("featured_name", None)
        session.pop("featured_date", None)
        return {}
    today_key = date.today().isoformat()
    featured_name = session.get("featured_name")
    featured_date = session.get("featured_date")
    if featured_name and featured_date == today_key:
        for entry in text_entries:
            if entry["name"] == featured_name:
                return entry
    featured_entry = random.choice(text_entries)
    session["featured_name"] = featured_entry["name"]
    session["featured_date"] = today_key
    return featured_entry


def get_checklist_state(items):
    today_key = date.today().isoformat()
    if session.get("checklist_date") != today_key:
        session["checklist_date"] = today_key
        session["checklist_state"] = {item: False for item in items}
        session.pop("checklist_logged_date", None)
    state = session.get("checklist_state", {item: False for item in items})
    if set(state.keys()) != set(items):
        updated_state = {item: state.get(item, False) for item in items}
        session["checklist_state"] = updated_state
        state = updated_state
    return state


def set_checklist_state(state):
    session["checklist_state"] = state


def add_checklist_entry(entry_date, result):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO checklist (date, result) VALUES (?, ?)",
            (entry_date, result),
        )
        conn.commit()


class User(UserMixin):
    def __init__(self, user_id, username, password_hash):
        self.id = user_id
        self.username = username
        self.password_hash = password_hash


@login_manager.user_loader
def load_user(user_id):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT id, user, pwd FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if row:
            return User(row[0], row[1], row[2])
    return None


def get_user_by_username(username):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT id, user, pwd FROM users WHERE user = ?",
            (username,),
        ).fetchone()
        if row:
            return User(row[0], row[1], row[2])
    return None


def create_user(username, password):
    password_hash = generate_password_hash(password)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO users (user, pwd) VALUES (?, ?)",
            (username, password_hash),
        )
        conn.commit()


def get_checklist_entries():
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        return conn.execute(
            "SELECT id, date, result FROM checklist ORDER BY date DESC, id DESC"
        ).fetchall()


def has_checklist_entry(entry_date):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT 1 FROM checklist WHERE date = ? LIMIT 1",
            (entry_date,),
        ).fetchone()
        return row is not None


@app.route("/")
@login_required
def index():
    tracker1_total = get_entry_count("notracker1")
    tracker2_total = get_entry_count("notracker2")
    today = date.today().isoformat()
    temperature = os.getenv("CURRENT_TEMPERATURE", "N/A")
    text_entries = load_text_entries()
    featured_entry = get_featured_entry(text_entries)
    name_prefix = featured_entry.get("name") if featured_entry else None
    checklist_items = load_checklist_items()
    checklist_state = get_checklist_state(checklist_items)
    checklist_completed = has_checklist_entry(today)
    if not checklist_completed and checklist_state and all(checklist_state.values()):
        checklist_state = {item: False for item in checklist_items}
        set_checklist_state(checklist_state)
    return render_template(
        "index.html",
        images=get_gallery_images(
            name_prefix=name_prefix,
            fallback_variant=get_default_variant(),
        ),
        tracker1_total=tracker1_total,
        tracker2_total=tracker2_total,
        today=today,
        temperature=temperature,
        featured_entry=featured_entry,
        text_entries_count=len(text_entries),
        checklist_items=checklist_items,
        checklist_state=checklist_state,
        checklist_completed=checklist_completed,
    )


@app.route("/world")
@login_required
def world():
    locations = []
    locations.extend(get_locations_from_table("notracker1"))
    locations.extend(get_locations_from_table("notracker2"))
    locations.extend(get_locations_from_table("notes"))
    markers = build_world_markers(locations)
    return render_template("world.html", markers=markers)


@app.route("/checklist")
@login_required
def checklist():
    all_entries = get_checklist_entries()
    month_year = parse_month_year(request.args.get("month"), request.args.get("year"))
    if month_year:
        year, month = month_year
        calendar_data = build_month_calendar(all_entries, year=year, month=month)
    else:
        calendar_data = build_month_calendar(all_entries)
    selected_date = parse_selected_date(request.args.get("date"))
    if selected_date:
        entries = get_entries_by_date("checklist", ["id", "date", "result"], selected_date.isoformat())
    else:
        entries = all_entries[:5]
    return render_template(
        "checklist.html",
        entries=entries,
        total=len(entries),
        calendar_data=calendar_data,
        selected_date=selected_date,
    )


@app.route("/checklist/update", methods=["POST"])
@login_required
def checklist_update():
    checklist_items = load_checklist_items()
    state = {item: False for item in checklist_items}
    for idx, item in enumerate(checklist_items):
        field_name = f"item_{idx}"
        state[item] = request.form.get(field_name) == "on"
    set_checklist_state(state)
    if all(state.values()):
        today_key = date.today().isoformat()
        if not has_checklist_entry(today_key):
            add_checklist_entry(today_key, "items completed")
            session["checklist_logged_date"] = today_key
    return redirect(url_for("index"))


@app.route("/checklist/delete/<int:entry_id>", methods=["POST"])
@login_required
def checklist_delete(entry_id):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM checklist WHERE id = ?", (entry_id,))
        conn.commit()
    return redirect(url_for("checklist"))


@app.route("/wadmin")
@login_required
def wadmin():
    xml_content = ""
    if TEXT_XML_PATH.exists():
        xml_content = TEXT_XML_PATH.read_text()
    checklist_items = load_checklist_items()
    titles = load_titles()
    descriptions = load_descriptions()
    return render_template(
        "wadmin.html",
        xml_content=xml_content,
        checklist_items=checklist_items,
        titles=titles,
        descriptions=descriptions,
    )


@app.route("/wadmin/xml", methods=["POST"])
@login_required
def wadmin_xml():
    xml_content = request.form.get("xml_content", "").strip()
    if xml_content:
        TEXT_XML_PATH.parent.mkdir(parents=True, exist_ok=True)
        TEXT_XML_PATH.write_text(xml_content)
    return redirect(url_for("wadmin"))


@app.route("/wadmin/checklist", methods=["POST"])
@login_required
def wadmin_checklist():
    raw_items = request.form.get("checklist_items", "")
    items = [line.strip() for line in raw_items.splitlines() if line.strip()]
    if items:
        save_checklist_items(items)
    return redirect(url_for("wadmin"))


@app.route("/wadmin/titles", methods=["POST"])
@login_required
def wadmin_titles():
    app_title = request.form.get("app_title", "").strip() or DEFAULT_TITLES["app_title"]
    tracker1_title = request.form.get("tracker1_title", "").strip() or DEFAULT_TITLES["tracker1_title"]
    tracker2_title = request.form.get("tracker2_title", "").strip() or DEFAULT_TITLES["tracker2_title"]
    save_titles(
        {
            "app_title": app_title,
            "tracker1_title": tracker1_title,
            "tracker2_title": tracker2_title,
        }
    )
    return redirect(url_for("wadmin"))


@app.route("/wadmin/descriptions", methods=["POST"])
@login_required
def wadmin_descriptions():
    tracker1_description = (
        request.form.get("tracker1_description", "").strip()
        or DEFAULT_DESCRIPTIONS["tracker1_description"]
    )
    tracker2_description = (
        request.form.get("tracker2_description", "").strip()
        or DEFAULT_DESCRIPTIONS["tracker2_description"]
    )
    save_descriptions(
        {
            "tracker1_description": tracker1_description,
            "tracker2_description": tracker2_description,
        }
    )
    return redirect(url_for("wadmin"))


@app.route("/wadmin/theme", methods=["POST"])
@login_required
def wadmin_theme():
    theme_value = request.form.get("theme", DEFAULT_THEME)
    save_theme(theme_value)
    return redirect(url_for("wadmin"))


@app.route("/wadmin/font", methods=["POST"])
@login_required
def wadmin_font():
    font_value = request.form.get("font", DEFAULT_FONT)
    save_font(font_value)
    return redirect(url_for("wadmin"))


@app.route("/reset-g")
@login_required
def reset_g():
    session.pop("featured_name", None)
    session.pop("featured_date", None)
    session.pop(DEFAULT_VARIANT_SESSION_KEY, None)
    session.pop(DEFAULT_VARIANT_DATE_KEY, None)
    text_entries = load_text_entries()
    get_featured_entry(text_entries)
    return redirect(request.referrer or url_for("index"))


@app.route("/tracker1")
@login_required
def tracker1():
    all_entries = get_tracker1_entries()
    month_year = parse_month_year(request.args.get("month"), request.args.get("year"))
    if month_year:
        year, month = month_year
        calendar_data = build_month_calendar(all_entries, year=year, month=month)
    else:
        calendar_data = build_month_calendar(all_entries)
    selected_date = parse_selected_date(request.args.get("date"))
    if selected_date:
        entries = get_entries_by_date(
            "notracker1",
            ["id", "date", "note", "location"],
            selected_date.isoformat(),
        )
    else:
        end_date = date.today()
        start_date = end_date - timedelta(days=2)
        entries = get_entries_by_date_range(
            "notracker1",
            ["id", "date", "note", "location"],
            start_date.isoformat(),
            end_date.isoformat(),
        )
    total = len(entries)
    return render_template(
        "tracker1.html",
        entries=entries,
        total=total,
        calendar_data=calendar_data,
        selected_date=selected_date,
    )


@app.route("/tracker1/add", methods=["POST"])
@login_required
def tracker1_add():
    entry_date = date.today().isoformat()
    user_note = request.form.get("note", "").strip()
    note = user_note or f"NoAlc... {entry_date}"
    location = request.form.get("location", "").strip() or "Unknown"
    add_tracker1_entry(entry_date, note, location)
    return redirect(url_for("tracker1"))


@app.route("/tracker1/delete/<int:entry_id>", methods=["POST"])
@login_required
def tracker1_delete(entry_id):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM notracker1 WHERE id = ?", (entry_id,))
        conn.commit()
    return redirect(url_for("tracker1"))


@app.route("/tracker1/update/<int:entry_id>", methods=["POST"])
@login_required
def tracker1_update(entry_id):
    note = request.form.get("note", "").strip()
    if note:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "UPDATE notracker1 SET note = ? WHERE id = ?",
                (note, entry_id),
            )
            conn.commit()
    return redirect(url_for("tracker1"))


@app.route("/tracker2")
@login_required
def tracker2():
    all_entries = get_tracker2_entries()
    month_year = parse_month_year(request.args.get("month"), request.args.get("year"))
    if month_year:
        year, month = month_year
        calendar_data = build_month_calendar(all_entries, year=year, month=month)
    else:
        calendar_data = build_month_calendar(all_entries)
    selected_date = parse_selected_date(request.args.get("date"))
    if selected_date:
        entries = get_entries_by_date(
            "notracker2",
            ["id", "date", "note", "location"],
            selected_date.isoformat(),
        )
    else:
        end_date = date.today()
        start_date = end_date - timedelta(days=2)
        entries = get_entries_by_date_range(
            "notracker2",
            ["id", "date", "note", "location"],
            start_date.isoformat(),
            end_date.isoformat(),
        )
    total = len(entries)
    return render_template(
        "tracker2.html",
        entries=entries,
        total=total,
        calendar_data=calendar_data,
        selected_date=selected_date,
    )


@app.route("/tracker2/add", methods=["POST"])
@login_required
def tracker2_add():
    entry_date = date.today().isoformat()
    user_note = request.form.get("note", "").strip()
    note = user_note or f"NoWolt... {entry_date}"
    location = request.form.get("location", "").strip() or "Unknown"
    add_tracker2_entry(entry_date, note, location)
    return redirect(url_for("tracker2"))


@app.route("/tracker2/delete/<int:entry_id>", methods=["POST"])
@login_required
def tracker2_delete(entry_id):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM notracker2 WHERE id = ?", (entry_id,))
        conn.commit()
    return redirect(url_for("tracker2"))


@app.route("/tracker2/update/<int:entry_id>", methods=["POST"])
@login_required
def tracker2_update(entry_id):
    note = request.form.get("note", "").strip()
    if note:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "UPDATE notracker2 SET note = ? WHERE id = ?",
                (note, entry_id),
            )
            conn.commit()
    return redirect(url_for("tracker2"))


@app.route("/notes")
@login_required
def notes():
    all_entries = get_note_entries()
    month_year = parse_month_year(request.args.get("month"), request.args.get("year"))
    if month_year:
        year, month = month_year
        calendar_data = build_month_calendar(all_entries, year=year, month=month)
    else:
        calendar_data = build_month_calendar(all_entries)
    selected_date = parse_selected_date(request.args.get("date"))
    if selected_date:
        entries = get_entries_by_date(
            "notes",
            ["id", "date", "location", "weather", "notes"],
            selected_date.isoformat(),
        )
    else:
        end_date = date.today()
        start_date = end_date - timedelta(days=2)
        entries = get_entries_by_date_range(
            "notes",
            ["id", "date", "location", "weather", "notes"],
            start_date.isoformat(),
            end_date.isoformat(),
        )
    total = len(entries)
    return render_template(
        "notes.html",
        entries=entries,
        total=total,
        calendar_data=calendar_data,
        selected_date=selected_date,
    )


@app.route("/notes/add", methods=["POST"])
@login_required
def notes_add():
    entry_date = date.today().isoformat()
    location = request.form.get("location", "").strip() or "Unknown"
    notes = request.form.get("notes", "").strip()
    weather = request.form.get("weather", "").strip() or "Unknown"
    if notes:
        add_note_entry(entry_date, location, weather, notes)
    return redirect(url_for("notes"))


@app.route("/notes/update/<int:entry_id>", methods=["POST"])
@login_required
def notes_update(entry_id):
    notes = request.form.get("notes", "").strip()
    if notes:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "UPDATE notes SET notes = ? WHERE id = ?",
                (notes, entry_id),
            )
            conn.commit()
    return redirect(url_for("notes"))


@app.route("/notes/delete/<int:entry_id>", methods=["POST"])
@login_required
def notes_delete(entry_id):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM notes WHERE id = ?", (entry_id,))
        conn.commit()
    return redirect(url_for("notes"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
