# V3 Manual — What's New
This manual only covers what is new in V3. Everything else is the same as V2 — refer to the V2 manual below for that.

V3 adds: logging, error handling, query normalisation, database cleanup, a JSON API endpoint, a favourites feature, a sentiment chart, article filter buttons, and automated tests.

---

## Logging (`app.py`)

```python
import logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)
```
**What:** Prints timestamped messages to the console whenever something notable happens — a search, a cache hit, an error.
**Why:** Without logging, if something breaks in production you have no record of what happened or when. `logging.INFO` means we see INFO, WARNING, and ERROR messages. `__name__` identifies which file the log came from.

Used throughout `app.py`:
```python
logger.info(f"Search: q='{q}' cached={cached}")
logger.error(f"Failed to fetch headlines for '{q}': {e}")
logger.info(f"Startup cleanup: removed {deleted} old articles from the database")
```

---

## Error handling (`app.py`)

```python
try:
    articles = fetch_headlines(q)
except Exception as e:
    logger.error(f"Failed to fetch headlines for '{q}': {e}")
    return render_template("index.html", error="Could not fetch news right now. Please try again.")
```
**What:** Wraps the Google News network call in a try/except block.
**Why:** Without this, if Google News is down or the network times out, Flask returns an ugly 500 crash page. Now it catches the error, logs it, and shows the user a friendly message instead.

The API route does the same but returns JSON with a 503 status code (Service Unavailable) instead of rendering a template.

---

## Query normalisation (`app.py`)

```python
q = q.lower()
```
**What:** Converts the search query to lowercase before looking it up in the database.
**Why:** Without this, "Apple", "apple", and "APPLE" are treated as three different queries — each triggers a separate Google News fetch and stores its own set of rows. Normalising to lowercase means they all share the same cache entry.

---

## Database cleanup (`database.py` + `app.py`)

```python
def cleanup_old_articles(max_age_days=7):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "DELETE FROM articles WHERE datetime(fetched_at) < datetime('now', ?)",
        (f"-{max_age_days} days",)
    )
    deleted = conn.execute("SELECT changes()").fetchone()[0]
    conn.commit()
    conn.close()
    return deleted
```
**What:** Deletes any article row that was fetched more than 7 days ago. Called once on startup in `app.py`.
**Why:** Without cleanup, every search permanently adds rows. After a week of use the database has thousands of stale articles, wasting storage and slowing queries down. `SELECT changes()` returns how many rows were just deleted so we can log it.

---

## JSON API endpoint (`app.py`)

```python
@app.route("/api/search")
def api_search():
    ...
    return jsonify({"query": q, "cached": cached, "counts": counts, "articles": articles})
```
**What:** A second search route that returns JSON instead of an HTML page.
**Why:** The `/search` route is for browsers. The `/api/search` route is for other programs — a script, a dashboard, a mobile app — that want the raw data. `jsonify()` converts a Python dictionary into a proper JSON HTTP response.

Example of how another script would call it:
```python
import requests
response = requests.get("http://localhost:5002/api/search?q=Apple")
data = response.json()
```

---

## Favourites (`database.py`, `app.py`, `index.html`, `results.html`)

### New table in `database.py`
```python
CREATE TABLE IF NOT EXISTS favorites (
    query TEXT PRIMARY KEY
)
```
One row per saved favourite. `PRIMARY KEY` on a text column means duplicates are automatically rejected.

### New functions in `database.py`
```python
def add_favorite(query)     # INSERT OR IGNORE — silently does nothing if already saved
def remove_favorite(query)  # DELETE the row for this query
def get_favorites()         # returns a sorted list of all saved queries e.g. ["apple", "tesla"]
```

### New routes in `app.py`
```python
@app.route("/favorite/add", methods=["POST"])
@app.route("/favorite/remove", methods=["POST"])
```
Both accept a form POST with a hidden `query` field, update the database, then redirect the user back to where they came from. `methods=["POST"]` means these routes cannot be accessed by typing a URL in the browser — only by submitting a form.

### In `index.html`
A Favourites section appears below the search form if any favourites are saved. Each name is a clickable link that runs the search, with an × button to remove it.

### In `results.html`
A "☆ Save to Favourites" button appears in the results header. Once saved it changes to "★ Saved" with a Remove option.

---

## Sentiment chart (`results.html`)

```html
<canvas id="sentimentChart"></canvas>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
```
**What:** A doughnut chart showing the proportion of positive, neutral, and negative articles.
**Why:** The three summary cards already showed counts — the chart makes the overall sentiment balance easier to read at a glance. Chart.js is loaded from a CDN (one script tag, nothing to install). The data comes directly from the `counts` variable passed by Flask.

The tooltip shows both the raw count and the percentage:
```javascript
label: function(ctx) {
    const total = ctx.dataset.data.reduce((a, b) => a + b, 0);
    const pct = total > 0 ? Math.round((ctx.parsed / total) * 100) : 0;
    return ` ${ctx.label}: ${ctx.parsed} (${pct}%)`;
}
```

---

## Filter buttons (`results.html`)

```html
<button class="filter-btn active" onclick="filterArticles('all', this)">All</button>
<button class="filter-btn positive" onclick="filterArticles('positive', this)">Positive</button>
...
```
**What:** Buttons above the article list that show only articles matching a chosen sentiment label.
**Why:** When there are 25 articles, a user interested only in negative news shouldn't have to scroll through all of them. The filter is purely client-side JavaScript — it shows/hides `<li>` elements by their CSS class, so no extra server request is needed.

```javascript
function filterArticles(label, btn) {
    document.querySelectorAll(".article-item").forEach(function(item) {
        if (label === "all" || item.classList.contains(label)) {
            item.style.display = "";    // show
        } else {
            item.style.display = "none"; // hide
        }
    });
}
```

---

## Tests (`tests/test_app.py`)

```python
pytest tests/
```
**What:** 9 automated tests covering the sentiment function and all HTTP routes.
**Why:** Tests verify that the code does what it's supposed to do and catch regressions — if a future change accidentally breaks sentiment scoring or a route, the test fails immediately instead of silently breaking in production.

Tests are split into two groups:
- **Unit tests** — test `get_sentiment()` directly with no network or database needed
- **Route tests** — use Flask's built-in `test_client()` to simulate HTTP requests without starting a real server

```python
def test_sentiment_positive():
    result = get_sentiment("Stock surges to record high on strong earnings beat")
    assert result["label"] == "positive"

def test_api_empty_query_returns_400(client):
    response = client.get("/api/search?q=")
    assert response.status_code == 400
```

---

# V2 Manual — What's New
This manual only covers what is new in V2. Everything else is the same as V1 — refer to the V1 manual for that.
The one new thing in V2 is a **database**. In V1, every search hit Google News and ran VADER from scratch, even if you had just searched the same thing a minute ago. V2 fixes that by saving results to a database and loading them back instead of re-fetching.



---
## `database.py` — the new file

This file handles everything database-related. `app.py` calls its functions but doesn't need to know how they work inside.

```python
import sqlite3
from datetime import datetime
```
`sqlite3` is built into Python — nothing to install. `datetime` is used to record when articles were fetched.

---
```python
DB_PATH = "news.db"
```
The database is just a file. This is its name. It gets created automatically the first time the app runs.

---
## init_db
```python
def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS articles (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            query    TEXT,
            title    TEXT,
            url      TEXT,
            score    REAL,
            label    TEXT,
            fetched_at TEXT
        )
    """)
    conn.commit()
    conn.close()
```
**What:** Creates the `articles` table if it doesn't already exist.
**Why:** Called once when the app starts. `IF NOT EXISTS` means it's safe to call every time — it won't wipe the table if it already has data.

`conn = sqlite3.connect(DB_PATH)` — opens the database file (creates it if it doesn't exist).
'conn.execute' - creates the table if it doesnt exist
`conn.commit()` — saves the changes.
`conn.close()` — closes the connection. Always close when done.
`INTEGER PRIMARY KEY AUTOINCREMENT` — each row gets a unique ID number automatically.


---
## save_articles - see comments in actual script
---

```python
def load_articles(query, max_age_minutes=60):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("""
        SELECT title, url, score, label, fetched_at
        FROM articles
        WHERE query = ?
        AND datetime(fetched_at) > datetime('now', ?)
        ORDER BY fetched_at DESC
    """, (query, f"-{max_age_minutes} minutes")).fetchall()
    conn.close()
    return [dict(row) for row in rows]
```


---

## Changes to `app.py`

Only four lines changed. Everything else is identical to V1.

```python
from database import init_db, save_articles, load_articles
```
Imports the three functions from the new file.

---
```python
init_db()
```
Called once at startup — creates the table if it doesn't exist yet.

---

```python
articles = load_articles(q)
cached = bool(articles)
```
Before fetching anything, check the database. If `load_articles` returns a non-empty list, `cached` is `True` and we skip the Google News fetch entirely. `bool([])` is `False`, `bool([...])` is `True`.

---

```python
save_articles(q, articles)
```
After a fresh fetch and sentiment analysis, save everything to the database so the next search can use it.

---

## Changes to `results.html`

```html
{% if cached %}
  <p class="cached-note">Loaded from cache — results from the last hour.</p>
{% endif %}
```
Shows a small note when results came from the database rather than a fresh fetch. `cached` is the variable passed from Flask — `True` or `False`.

---

## What SQL injection is

SQL injection is when a user types something malicious into a search box that gets interpreted as a SQL command. For example, if the query were put directly into the SQL string:

```python
# DANGEROUS — never do this
f"SELECT * FROM articles WHERE query = '{q}'"
```

A user could type `' OR '1'='1` and get every row in the database. Using `?` placeholders prevents this because the input is always treated as plain data, never as SQL.
