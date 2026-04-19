import sqlite3 # built into Python, no install needed
from datetime import datetime

DB_PATH = "news.db" # the database will be saved as a file called news.db in the same folder

def init_db():
    # creates the table if it doesn't exist yet — called once when the app starts
    conn = sqlite3.connect(DB_PATH) # open (or create) the database file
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
    """) # each row in this table is one article from one search
    conn.execute("""
        CREATE TABLE IF NOT EXISTS favorites (
            query TEXT PRIMARY KEY
        )
    """) # V3 NEW — one row per saved favourite; PRIMARY KEY means duplicates are rejected automatically
    conn.commit() # save the changes
    conn.close()  # close the connection
    # connect, execute, commit, close


def add_favorite(query): # V3 NEW — saves a query to the favourites table
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT OR IGNORE INTO favorites (query) VALUES (?)", (query,)
        # INSERT OR IGNORE — if the query is already saved, do nothing instead of raising an error
    )
    conn.commit()
    conn.close()
def remove_favorite(query): # V3 NEW — removes a query from the favourites table
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM favorites WHERE query = ?", (query,))
    conn.commit()
    conn.close()
def get_favorites(): # V3 NEW — returns all saved favourites as a list of strings
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT query FROM favorites ORDER BY query ASC").fetchall()
    # ORDER BY query ASC — alphabetical order so the list looks consistent
    conn.close()
    return [row["query"] for row in rows] # return a plain list of strings e.g. ["apple", "tesla"]

def save_articles(query, articles):
    # saves a list of articles to the database after a fresh fetch
    conn = sqlite3.connect(DB_PATH)# >> opens file
    fetched_at = datetime.utcnow().isoformat() # timestamp so we know when they were fetched.
    #`datetime.utcnow().isoformat()` — records the exact time the articles were fetched,
    #  as a string like `"2026-02-28T10:00:00"`.
    for article in articles:#go thru each article in array
        conn.execute(
            "INSERT INTO articles (query, title, url, score, label, fetched_at) VALUES (?, ?, ?, ?, ?, ?)",
            (query, article["title"], article["url"], article["score"], article["label"], fetched_at)
        )
# conn.execute — adds a new row to the table. The `?` placeholders are filled in by the second argument
# (the tuple) ie title, url etc.
# Using `?` instead of an f-string protects against SQL injection — never put user input directly into a
# SQL string.

    conn.commit() #save
    conn.close() #close the connection


# def load_articles(query, max_age_minutes=60):
# Looks up articles for this query that were fetched in the last 60 minutes.
# Returns them as a list of dictionaries — the same format `fetch_headlines` returns, so the rest of `app.py` doesn't need to change.
# `conn.row_factory = sqlite3.Row` — makes database rows behave like dictionaries so can access values by name (`row["title"]`) instead of by index (`row[0]`).
# `WHERE query = ?` — only get rows matching the search term.
# `AND datetime(fetched_at) > datetime('now', ?)` — only get rows fetched within the last 60 minutes. If they're older, we ignore them and fetch fresh.
# `[dict(row) for row in rows]` — converts each database row into a plain Python dictionary.


def load_articles(query, max_age_minutes=60):
    # looks for articles in the database for this query fetched in the last 60 minutes
    # if found, returns them so we don't need to fetch from Google News again
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row # makes rows behave like dictionaries
    rows = conn.execute("""
        SELECT title, url, score, label, fetched_at
        FROM articles
        WHERE query = ?
        AND datetime(fetched_at) > datetime('now', ?)
        ORDER BY fetched_at DESC
    """, (query, f"-{max_age_minutes} minutes")).fetchall()
    conn.close()
    return [dict(row) for row in rows] # convert each row into a plain dictionary


def cleanup_old_articles(max_age_days=7): # V3 NEW — removes stale articles so the database doesn't grow forever
    # deletes any article that was fetched more than 7 days ago
    # without this, every search permanently adds rows and the database keeps growing
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "DELETE FROM articles WHERE datetime(fetched_at) < datetime('now', ?)", #fetched_at is the column w the time
        (f"-{max_age_days} days",)
        # same pattern as load_articles but in reverse — delete rows OLDER than the cutoff
    )
    deleted = conn.execute("SELECT changes()").fetchone()[0] # how many rows were just deleted - for logging purposes
    # the DELETE statement in SQL doesn't tell you how many rows it deleted — it just deletes them silently.
    # SELECT changes() is a SQLite built-in that says "how many rows did the last operation affect?" 
    # So immediately after the DELETE, you call it to get that number.
    # to print out how many rows we deleted (this is implemented in main)
    conn.commit()
    conn.close()
    return deleted # return the count so the caller (app.py) can log it
