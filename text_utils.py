"""Text cleaning shared by train_model.py and app.py.

Using ONE cleaning function in both places guarantees that the text the model
sees during prediction is processed exactly like the text it was trained on.
"""

import re

URL_PATTERN = re.compile(r"https?://\S+|www\.\S+")
HTML_PATTERN = re.compile(r"<[^>]+>")
NON_LETTER_PATTERN = re.compile(r"[^a-z\s']")
SPACE_PATTERN = re.compile(r"\s+")


def clean_text(text):
    """Return a cleaned, lowercase version of a review.

    Steps:
      1. lowercase
      2. remove URLs and HTML tags
      3. normalise curly apostrophes
      4. keep only letters, spaces and apostrophes
      5. collapse repeated spaces

    Stop words are deliberately NOT removed, because words like "not" and
    "never" completely change the sentiment of a sentence.
    """
    if not isinstance(text, str):
        return ""
    text = text.lower()
    text = URL_PATTERN.sub(" ", text)
    text = HTML_PATTERN.sub(" ", text)
    text = text.replace("’", "'")
    text = NON_LETTER_PATTERN.sub(" ", text)
    text = SPACE_PATTERN.sub(" ", text).strip()
    return text
