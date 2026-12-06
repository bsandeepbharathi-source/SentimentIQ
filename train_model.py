"""Train the sentiment classifier and save it to models/sentiment_model.pkl

Pipeline:  clean text -> TF-IDF (unigrams + bigrams) -> Logistic Regression
Run with:  python train_model.py
"""

from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from text_utils import clean_text

BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR / "dataset" / "reviews.csv"
MODEL_PATH = BASE_DIR / "models" / "sentiment_model.pkl"
LABELS = ["Negative", "Neutral", "Positive"]

SAMPLE_REVIEWS = [
    "This product is amazing. I really love its quality.",
    "The product is very disappointing. I regret buying it.",
    "The product arrived yesterday. It is available in three colors.",
]


def load_dataset():
    """Read the CSV, validate it and clean the review text."""
    if not DATASET_PATH.exists():
        raise SystemExit(
            "dataset/reviews.csv not found. Run 'python generate_dataset.py' first."
        )

    df = pd.read_csv(DATASET_PATH)
    missing = {"review_text", "sentiment"} - set(df.columns)
    if missing:
        raise SystemExit(f"The dataset is missing required columns: {sorted(missing)}")

    df = df.dropna(subset=["review_text", "sentiment"]).copy()
    df["sentiment"] = df["sentiment"].astype(str).str.strip().str.capitalize()
    df = df[df["sentiment"].isin(LABELS)]
    df["clean_text"] = df["review_text"].apply(clean_text)
    df = df[df["clean_text"] != ""]
    return df.reset_index(drop=True)


def split_dataset(df):
    """Use the dataset's own train/test split if present, else split 80/20."""
    if "split" in df.columns and set(df["split"].unique()) >= {"train", "test"}:
        print("Using the predefined train/test split from the dataset "
              "(test sentences are never seen during training).")
        train_df = df[df["split"] == "train"]
        test_df = df[df["split"] == "test"]
    else:
        print("Creating a stratified 80/20 train/test split.")
        train_df, test_df = train_test_split(
            df, test_size=0.2, random_state=42, stratify=df["sentiment"]
        )
    return train_df, test_df


def build_pipeline():
    """TF-IDF features + Logistic Regression in a single object."""
    return Pipeline([
        ("tfidf", TfidfVectorizer(
            ngram_range=(1, 2),                       # single words and word pairs
            token_pattern=r"[a-z]+(?:'[a-z]+)*",      # keeps words like "don't"
            sublinear_tf=True,
        )),
        ("clf", LogisticRegression(
            max_iter=1000,
            C=3.0,
            class_weight="balanced",
        )),
    ])


def main():
    df = load_dataset()
    print(f"\nLoaded {len(df)} labelled reviews.")
    print(df["sentiment"].value_counts().to_string())

    train_df, test_df = split_dataset(df)
    print(f"\nTraining samples: {len(train_df)} | Testing samples: {len(test_df)}")

    model = build_pipeline()
    model.fit(train_df["clean_text"], train_df["sentiment"])

    predictions = model.predict(test_df["clean_text"])
    accuracy = accuracy_score(test_df["sentiment"], predictions)

    print("\n" + "=" * 55)
    print(f"TEST ACCURACY: {accuracy * 100:.2f}%")
    print("=" * 55)
    print("\nClassification report (precision / recall / F1-score):\n")
    print(classification_report(test_df["sentiment"], predictions, labels=LABELS, digits=3))

    matrix = confusion_matrix(test_df["sentiment"], predictions, labels=LABELS)
    print("Confusion matrix (rows = actual, columns = predicted):\n")
    print(pd.DataFrame(
        matrix,
        index=[f"actual {label}" for label in LABELS],
        columns=[f"pred {label}" for label in LABELS],
    ).to_string())

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    print(f"\nModel saved to: {MODEL_PATH}")

    print("\nQuick check on the three sample reviews:")
    for review in SAMPLE_REVIEWS:
        probabilities = model.predict_proba([clean_text(review)])[0]
        best = probabilities.argmax()
        print(f"  [{model.classes_[best]:<8} {probabilities[best] * 100:5.1f}%]  {review}")

    print("\nNote: these numbers come from a small SAMPLE dataset. "
          "Real-world accuracy will be lower. Evaluate again with a real dataset.")


if __name__ == "__main__":
    main()
