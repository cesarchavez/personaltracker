# Personal tracker

A Flask dashboard for tracking daily habits and journaling notes, with a themed carousel and world view.

The app is meant to be used to to track personal habits, the trackers can be configured (most parts of the app can be easily changed and there is an small admin page to manage some of them) and all the information is stored locally on a sqlite database to ensure privacy.

It also relays on several JS libraries like jquery, bootstrap, pell and lightbox.

## Features
- Daily featured entry from `static/texts/text.xml`, with a filtered carousel
- Default fallback images (`default.png`, `default1.png`, etc.) with a matching `_prem` fallback
- Reset button rotates the featured entry and fallback default image
- Tracker titles configurable via `/wadmin`
- Habit tracking for tracker 1 / tracker 2 with calendars and inline edits
- Journal notes with weather/location capture and collapsible entries
- Daily checklist with automatic logging and admin-configurable items
- World view map with continent-based markers
- Day, night, and 80s themes (admin selectable)
- Font selection (Roboto, Oswald, Macondo) via `/wadmin`
- Login protection via Flask-Login

## Requirements
- Python 3.10+
- Flask
- Flask-Login
- Gunicorn

## Setup
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run
```bash
python app.py
```
Open `http://127.0.0.1:5000/`.

## Run with Gunicorn
```bash
gunicorn app:app
```

## Deploy with Gunicorn (production)
```bash
gunicorn app:app --bind 0.0.0.0:8000 --workers 2 --threads 4
```
Set these environment variables in production:
- `FLASK_SECRET_KEY` for session security

If you use a platform like Heroku or Railway, the `Procfile` includes:
```
web: gunicorn app:app
```

## Create a user
```bash
python -c "from app import create_user; create_user('admin', 'changeme')"
```

## Update a user password
```bash
python -c "import sqlite3; from werkzeug.security import generate_password_hash; conn=sqlite3.connect('trackerdata.db'); conn.execute('UPDATE users SET pwd=? WHERE user=?',(generate_password_hash('newpass'),'admin')); conn.commit(); conn.close()"
```

## Add another user
```bash
python -c "from app import create_user; create_user('alice', 'newpass')"
```

## Notes
- Images go in `static/images`.
- Optional default fallback images use `default.png`, `default1.png`, `default2.png`, etc. 
- Text entries are defined in `static/texts/text.xml`.
- The SQLite database is created at `trackerdata.db` in the project root.
- Deleting `trackerdata.db` resets all data and users; the app will recreate empty tables on next startup.
- Admin configuration lives at `/wadmin` (XML entries, checklist items, and titles).
- Theme and font preferences are saved in `data/theme.json` and `data/font.json`.

## Libraries
- Flask: web framework and routing
- Flask-Login: user session management
- Bootstrap: layout and UI components
- jQuery: dependency for Lightbox2
- Lightbox2: image lightbox for gallery views
- Pell: WYSIWYG editor for journal notes
