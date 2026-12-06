"""Flask application for the AI-Based Customer Review Sentiment Analyzer.

Run with:  python app.py   then open http://127.0.0.1:5000
"""

import math
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

import joblib
from flask import Flask, jsonify, render_template, request

from text_utils import clean_text

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database" / "reviews.db"
MODEL_PATH = BASE_DIR / "models" / "sentiment_model.pkl"

SENTIMENTS = ["Positive", "Negative", "Neutral"]
MIN_REVIEW_LENGTH = 3
MAX_REVIEW_LENGTH = 2000

app = Flask(__name__)


# --------------------------------------------------------------------------
# Machine learning model
# --------------------------------------------------------------------------
def load_model():
    """Load the trained pipeline (TF-IDF + Logistic Regression) from disk."""
    if not MODEL_PATH.exists():
        print("WARNING: models/sentiment_model.pkl not found. "
              "Run 'python train_model.py' first.")
        return None
    return joblib.load(MODEL_PATH)


model = load_model()


def predict_sentiment(text):
    """Predict the sentiment of one review using the real trained model."""
    cleaned = clean_text(text)
    if not cleaned:
        raise ValueError("Please enter a review that contains words (letters).")

    probabilities = model.predict_proba([cleaned])[0]
    best_index = int(probabilities.argmax())

    return {
        "sentiment": str(model.classes_[best_index]),
        "confidence": round(float(probabilities[best_index]) * 100, 2),
        "probabilities": {
            str(label): round(float(p) * 100, 2)
            for label, p in zip(model.classes_, probabilities)
        },
    }


# --------------------------------------------------------------------------
# Database helpers (SQLite)
# --------------------------------------------------------------------------
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create the database folder and the reviews table if needed."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(get_connection()) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reviews (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                review_text TEXT    NOT NULL,
                sentiment   TEXT    NOT NULL,
                confidence  REAL    NOT NULL,
                created_at  TEXT    NOT NULL
            )
            """
        )
        conn.commit()


def query_db(sql, params=(), one=False):
    with closing(get_connection()) as conn:
        rows = conn.execute(sql, params).fetchall()
    if one:
        return rows[0] if rows else None
    return rows


def execute_db(sql, params=()):
    """Run INSERT/DELETE. Returns (last inserted id, number of rows changed)."""
    with closing(get_connection()) as conn:
        cursor = conn.execute(sql, params)
        conn.commit()
        return cursor.lastrowid, cursor.rowcount


def row_to_dict(row):
    return {
        "id": row["id"],
        "review_text": row["review_text"],
        "sentiment": row["sentiment"],
        "confidence": row["confidence"],
        "created_at": row["created_at"],
    }


init_db()


# --------------------------------------------------------------------------
# Statistics (always calculated from the database)
# --------------------------------------------------------------------------
def satisfaction_label(net_score, total):
    if total == 0:
        return "No data yet"
    if net_score >= 50:
        return "Excellent"
    if net_score >= 20:
        return "Good"
    if net_score >= -10:
        return "Mixed"
    return "Needs attention"


def build_stats():
    counts = {label: 0 for label in SENTIMENTS}
    for row in query_db("SELECT sentiment, COUNT(*) AS total FROM reviews GROUP BY sentiment"):
        if row["sentiment"] in counts:
            counts[row["sentiment"]] = row["total"]

    total = sum(counts.values())
    percentages = {
        label: round(counts[label] * 100 / total, 1) if total else 0.0
        for label in SENTIMENTS
    }

    avg_row = query_db("SELECT AVG(confidence) AS avg_conf FROM reviews", one=True)
    average_confidence = (
        round(avg_row["avg_conf"], 1) if avg_row and avg_row["avg_conf"] is not None else 0.0
    )

    recent = [
        row_to_dict(row)
        for row in query_db("SELECT * FROM reviews ORDER BY id DESC LIMIT 5")
    ]

    # Last 7 days trend
    today = datetime.now().date()
    days = [(today - timedelta(days=offset)).isoformat() for offset in range(6, -1, -1)]
    trend = {"labels": days, **{label: [0] * 7 for label in SENTIMENTS}}
    trend_rows = query_db(
        """
        SELECT substr(created_at, 1, 10) AS day, sentiment, COUNT(*) AS total
        FROM reviews
        WHERE substr(created_at, 1, 10) >= ?
        GROUP BY day, sentiment
        """,
        (days[0],),
    )
    for row in trend_rows:
        if row["day"] in days and row["sentiment"] in SENTIMENTS:
            trend[row["sentiment"]][days.index(row["day"])] = row["total"]

    net_score = round(percentages["Positive"] - percentages["Negative"], 1)

    return {
        "total": total,
        "counts": counts,
        "percentages": percentages,
        "average_confidence": average_confidence,
        "net_sentiment": net_score,
        "satisfaction_label": satisfaction_label(net_score, total),
        "recent": recent,
        "trend": trend,
    }


# --------------------------------------------------------------------------
# Template helpers
# --------------------------------------------------------------------------
@app.context_processor
def inject_model_status():
    return {"model_loaded": model is not None}


# --------------------------------------------------------------------------
# Page routes
# --------------------------------------------------------------------------
@app.route("/")
def dashboard():
    return render_template("dashboard.html")


@app.route("/analyzer")
def analyzer():
    return render_template("analyzer.html")


@app.route("/history")
def history():
    return render_template("history.html")


@app.route("/analytics")
def analytics():
    return render_template("analytics.html")


# --------------------------------------------------------------------------
# API routes (JSON)
# --------------------------------------------------------------------------
@app.post("/api/analyze")
def api_analyze():
    if model is None:
        return jsonify({"error": "The model file was not found. "
                                 "Run 'python train_model.py' and restart the server."}), 503

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    review = str(data.get("review", "")).strip()

    if not review:
        return jsonify({"error": "Please enter a review before analyzing."}), 400
    if len(review) < MIN_REVIEW_LENGTH:
        return jsonify({"error": f"The review must be at least {MIN_REVIEW_LENGTH} characters long."}), 400
    if len(review) > MAX_REVIEW_LENGTH:
        return jsonify({"error": f"The review must be at most {MAX_REVIEW_LENGTH} characters long."}), 400

    try:
        result = predict_sentiment(review)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    except Exception:
        app.logger.exception("Prediction failed")
        return jsonify({"error": "Prediction failed. Please try again."}), 500

    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        review_id, _ = execute_db(
            "INSERT INTO reviews (review_text, sentiment, confidence, created_at) "
            "VALUES (?, ?, ?, ?)",
            (review, result["sentiment"], result["confidence"], created_at),
        )
    except sqlite3.Error:
        app.logger.exception("Database insert failed")
        return jsonify({"error": "Could not save the review to the database."}), 500

    return jsonify({
        "id": review_id,
        "review_text": review,
        "sentiment": result["sentiment"],
        "confidence": result["confidence"],
        "probabilities": result["probabilities"],
        "created_at": created_at,
    }), 201


@app.get("/api/stats")
def api_stats():
    return jsonify(build_stats())


@app.get("/api/reviews")
def api_reviews():
    search = request.args.get("search", "").strip()
    sentiment = request.args.get("sentiment", "").strip()
    page = max(request.args.get("page", 1, type=int), 1)
    per_page = min(max(request.args.get("per_page", 10, type=int), 1), 50)

    conditions, params = [], []
    if search:
        conditions.append("review_text LIKE ?")
        params.append(f"%{search}%")
    if sentiment in SENTIMENTS:
        conditions.append("sentiment = ?")
        params.append(sentiment)
    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    total = query_db(f"SELECT COUNT(*) AS c FROM reviews {where_sql}", params, one=True)["c"]
    total_pages = max(math.ceil(total / per_page), 1)
    page = min(page, total_pages)
    offset = (page - 1) * per_page

    rows = query_db(
        f"SELECT * FROM reviews {where_sql} ORDER BY id DESC LIMIT ? OFFSET ?",
        params + [per_page, offset],
    )

    return jsonify({
        "reviews": [row_to_dict(row) for row in rows],
        "page": page,
        "per_page": per_page,
        "total": total,
        "total_pages": total_pages,
    })


@app.delete("/api/reviews/<int:review_id>")
def api_delete_review(review_id):
    _, changed = execute_db("DELETE FROM reviews WHERE id = ?", (review_id,))
    if changed == 0:
        return jsonify({"error": "Review not found."}), 404
    return jsonify({"message": "Review deleted.", "id": review_id})


# --------------------------------------------------------------------------
# Error handlers
# --------------------------------------------------------------------------
@app.errorhandler(404)
def not_found(error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Endpoint not found."}), 404
    return render_template("error.html", code=404, title="Page not found",
                           message="The page you are looking for does not exist."), 404


@app.errorhandler(500)
def server_error(error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Internal server error."}), 500
    return render_template("error.html", code=500, title="Something went wrong",
                           message="An unexpected error occurred. Please try again."), 500


if __name__ == "__main__":
    app.run(debug=True)
