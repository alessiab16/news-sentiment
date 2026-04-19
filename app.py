import logging # V3 NEW — Python's built-in logging module, no install needed
from flask import Flask, render_template, request, jsonify, redirect, url_for 
# V3 NEW — jsonify converts Python dicts to JSON responses; redirect + url_for used for favourites
import feedparser
from urllib.parse import quote
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from database import init_db, save_articles, load_articles, cleanup_old_articles, add_favorite, remove_favorite, get_favorites # V2 NEW — import the database functions
# implemented in database.py
# V3 NEW — also import cleanup_old_articles, add_favorite, remove_favorite, get_favorites


# V3 NEW — initialise the logger file. 
# configure logging: timestamps + log level + message, written to the console
# given the priority of loggers is debug >> info >>warning >> error.level=logging.INFO means
# i want so see from INFO level and above (so basically all of them except debug)
logging.basicConfig( level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

logger = logging.getLogger(__name__) # __name__ is the module name — helps identify where a log came from
#  creates a logger named after the file it's in >> If you have  multiple files all logging, each message would be tagged with which file it
#   came from so you know where it originated.


app = Flask(__name__)
analyzer = SentimentIntensityAnalyzer()# loads VADER and creates the analyser object once when the app starts. 
# Then every time you need to score a headline you call it via score = analyzer.polarity_scores(text)["compound"]

init_db() # V2 NEW — creates the database table when the app starts (does nothing if it already exists)

deleted = cleanup_old_articles() # V3 NEW — delete articles older than 7 days every time the app starts
logger.info(f"Startup cleanup: removed {deleted} old articles from the database") # V3 NEW - LOGGING

# PYTHON
def fetch_headlines(query): #UNCHANGED #This function's job is: take a search word, go to Google News, and come back with a list of headlines.
    url = f"https://news.google.com/rss/search?q={quote(query + ' finance')}&hl=en-US&gl=US&ceid=US:en"
    feed = feedparser.parse(url)
    articles = []#array of dictionaries will store the titles
#       [ {"title": "Apple beats earnings", "url": "https://..."}, .....
#       {"title": "Oil prices drop", "url": "https://..."},  ]
    for entry in feed.entries[:25]:#take latest 25 news articles
        title = entry.title
        if " - " in title:
            title = title.rsplit(" - ", 1)[0].strip() #split at -, take the first part (the actual headline, not the source name)
        articles.append({
            "title": title,
            "url": entry.link,
        })
    return articles

# PYTHON
def get_sentiment(text):#UNCHANGED #input is headline
    score = analyzer.polarity_scores(text)["compound"]
    # takes a single string and returns a score for it. It doesn't know about the articles list at all.
    # `compound` = the single overall score combining all the individual word scores.

    # classify the numerical score between +ve/-ve/neutral
    if score >= 0.05:
        label = "positive"
    elif score <= -0.05:
        label = "negative"
    else:
        label = "neutral"

    return {"score": round(score, 4), "label": label}
# Returns a dictionary with the rounded score and the label.





# FLASK
@app.route("/") # V3 NEW — now passes the list of saved favourites to the template
def home():
    favorites = get_favorites() # V3 NEW — load saved favourites from the database
    return render_template("index.html", favorites=favorites) # V3 NEW — pass them to index.html so they can be displayed #load HTML stuff

# FLASK
@app.route("/search")#"when a user visits /search in the browser, run the function directly below me."
def search():
    q = request.args.get("q", "").strip()
    if not q:
        return render_template("index.html", error="Please enter a company name.")

    q = q.lower() # V3 NEW — normalise to lowercase so "Apple" and "apple" hit the same cache entry

    articles = load_articles(q) # V2 NEW — check the database first
    cached = bool(articles)     # V2 NEW — True if we got results from the database, False if not

    logger.info(f"Search: q='{q}' cached={cached}") # V3 NEW — log every search so we can see what's being looked up
    # Every time someone searches via the browser. Tells you what they searched (q) and whether it was served from the cache or fetched fresh from
    # Google News. Useful for seeing usage patterns.
    # eg if i seach amazon for the 2nd time: "INFO Search: q='amazon' cached=True'

    if not cached:
        # nothing in the database for this query — fetch fresh from Google News
        try: # V3 NEW — wrap the network call in a try/except so a Google News outage doesn't crash the app
            articles = fetch_headlines(q)
        except Exception as e:
            logger.error(f"Failed to fetch headlines for '{q}': {e}") # V3 NEW — log the error with details
            return render_template("index.html", error="Could not fetch news right now. Please try again.")
            # return the user to the home page with a friendly message instead of a crash

        for article in articles:
            sentiment = get_sentiment(article["title"])
            article["score"] = sentiment["score"]
            article["label"] = sentiment["label"]
        save_articles(q, articles) # V2 NEW — save the fresh results to the database

    logger.info(f"Returning {len(articles)} articles for '{q}'") # V3 NEW. 
    # Tells you how many articles the search actually found. If this keeps saying 0 you know something is wrong with the feed.

    counts = {"positive": 0, "negative": 0, "neutral": 0}
    for article in articles:
        counts[article["label"]] += 1

    favorites = get_favorites() # V3 NEW — load favourites so the results page can show add/remove button
    is_favorite = q in favorites # V3 NEW — True if this query is already saved, False if not

    return render_template("results.html", query=q, articles=articles, counts=counts, cached=cached, is_favorite=is_favorite) # V2 NEW — pass cached to the template; V3 NEW — also pass is_favorite

# NOW instead of building an HTML page, it just sends back JSON.
@app.route("/api/search") # V3 NEW — returns JSON instead of HTML, so other programs can use this app as a data source
# @app.route("/api/search", methods=["GET"])  # same thing, just explicit
def api_search(): ## pretty much the same as  def search(): above  just returning JSON though
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify({"error": "Please enter a company name."}), 400
        # 400 is the HTTP status code for "Bad Request" — tells the caller they sent invalid input

    q = q.lower() # V3 NEW — same normalisation as the HTML route

    articles = load_articles(q) # check the database first, same as the HTML route
    cached = bool(articles)     # True if we got results from the database, False if not

    logger.info(f"API search: q='{q}' cached={cached}") # V3 NEW

    if not cached:
        # nothing in the database — fetch fresh from Google News
        try: # V3 NEW — catch network errors and return a clean JSON error instead of a crash
            articles = fetch_headlines(q)
        except Exception as e:
            logger.error(f"API: Failed to fetch headlines for '{q}': {e}") # V3 NEW
            return jsonify({"error": "Could not fetch news right now. Please try again."}), 503
            # 503 is "Service Unavailable" — tells the caller the upstream source failed

        for article in articles:
            sentiment = get_sentiment(article["title"])
            article["score"] = sentiment["score"]
            article["label"] = sentiment["label"]
        save_articles(q, articles)

    counts = {"positive": 0, "negative": 0, "neutral": 0}
    for article in articles:
        counts[article["label"]] += 1

    return jsonify({
        "query": q,
        "cached": cached,       # tells the caller whether this came from the database or was freshly fetched
        "counts": counts,       # sentiment breakdown: how many positive, negative, neutral
        "articles": articles    # the full list of articles with title, url, score, label
    })
    # jsonify() converts the Python dictionary into a proper JSON HTTP response
    # a caller can use it like this:
    # import requests
    # response = requests.get("http://localhost:5002/api/search?q=Apple")
    # data = response.json()

@app.route("/favorite/add", methods=["POST"]) # V3 NEW — saves a query to favourites
# methods=["POST"] — this route only accepts POST requests (form submissions), not GET (page loads)
def favorite_add():
    q = request.form.get("query", "").strip().lower() # get the query from the form, normalise it
    if q:
        add_favorite(q)
        logger.info(f"Favourite added: '{q}'") # V3 NEW
    return redirect(url_for("search", q=q))
    # redirect back to the results page for this query after saving
    # url_for("search", q=q) builds the URL /search?q=apple so we don't hardcode it


@app.route("/favorite/remove", methods=["POST"]) # V3 NEW — removes a query from favourites
def favorite_remove():
    q = request.form.get("query", "").strip().lower()
    if q:
        remove_favorite(q)
        logger.info(f"Favourite removed: '{q}'") # V3 NEW
    return redirect(request.referrer or url_for("home"))
    # redirect back to wherever the user came from (results page or home page)
    # request.referrer is the URL of the page that submitted the form
    # fall back to home if referrer is not available


# FLASK
if __name__ == "__main__":
    app.run(debug=True, port=5002)
