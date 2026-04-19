# V3 NEW — automated tests for the app
# run from the V3 folder with: pytest tests/
#
# pytest is a testing library — it finds any function starting with test_ and runs it.
# If the function raises an error or an assertion fails, the test fails.
# If it completes without errors, the test passes.

import pytest
from app import app, get_sentiment # import the Flask app and the sentiment function directly


# ── Sentiment function tests ──────────────────────────────────────────────────
# These test get_sentiment() in isolation — no network, no database needed.

def test_sentiment_positive():
    # a clearly positive headline should return label "positive" and a score >= 0.05
    result = get_sentiment("Stock surges to record high on strong earnings beat")
    assert result["label"] == "positive"
    assert result["score"] >= 0.05

def test_sentiment_negative():
    # a clearly negative headline should return label "negative" and a score <= -0.05
    result = get_sentiment("Company crashes amid fraud scandal and bankruptcy fears")
    assert result["label"] == "negative"
    assert result["score"] <= -0.05

def test_sentiment_neutral():
    # a bland headline should return label "neutral"
    result = get_sentiment("Company files quarterly report with regulators")
    assert result["label"] == "neutral"

def test_sentiment_score_range():
    # the compound score must always be between -1 and +1 (VADER's documented range)
    result = get_sentiment("some headline")
    assert -1.0 <= result["score"] <= 1.0

def test_sentiment_returns_score_and_label():
    # the function must always return both keys
    result = get_sentiment("anything")
    assert "score" in result
    assert "label" in result


# ── Flask route tests ─────────────────────────────────────────────────────────
# These test the HTTP endpoints — does the app respond correctly to requests?
# app.test_client() simulates a browser without actually starting a server.

@pytest.fixture
def client():
    # pytest fixture — sets up the test client once and shares it across tests in this file
    app.config["TESTING"] = True # puts Flask in test mode — errors surface properly instead of being swallowed
    with app.test_client() as client:
        yield client # yield hands the client to each test, then cleans up after

def test_home_page_loads(client):
    # GET / should return a 200 OK
    response = client.get("/")
    assert response.status_code == 200

def test_search_empty_query_returns_200(client):
    # an empty search should return the home page with an error message, not crash
    response = client.get("/search?q=")
    assert response.status_code == 200 # 200 because we render index.html with an error, not a crash

def test_api_empty_query_returns_400(client):
    # the API route should return 400 Bad Request for an empty query
    response = client.get("/api/search?q=")
    assert response.status_code == 400
    data = response.get_json() # parse the JSON response body
    assert "error" in data # the response should contain an error key

def test_api_returns_json(client):
    # the /api/search route must always return JSON content type
    response = client.get("/api/search?q=")
    assert response.content_type == "application/json"
