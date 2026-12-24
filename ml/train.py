"""Train the topic classifier served by the API (the improved model from ML_file.ipynb, section 7).

Usage: python -m ml.train
Downloads GSM8K and MATH, trains on the train split, evaluates on test,
writes artifacts/topic_classifier.joblib and artifacts/metadata.json.
"""

import json
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.pipeline import FeatureUnion, Pipeline

from app.ml_features import tokenize_math

DATA = Path("data")
ARTIFACTS = Path("artifacts")
VERSION = "1.0.0"
GSM = "https://raw.githubusercontent.com/openai/grade-school-math/master/grade_school_math/data"
MATH = "https://media.githubusercontent.com/media/openai/prm800k/main/prm800k/math_splits"


def load(split: str) -> tuple[list[str], list[str]]:
    texts: list[str] = []
    topics: list[str] = []
    seen: set[tuple[str, str]] = set()
    for source, url in (("gsm8k", GSM), ("math", MATH)):
        path = DATA / f"{source}_{split}.jsonl"
        if not path.exists():
            DATA.mkdir(exist_ok=True)
            urllib.request.urlretrieve(f"{url}/{split}.jsonl", path)
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            text = row["question"] if source == "gsm8k" else row["problem"]
            key = (source, text.strip().lower())
            if key in seen:
                continue
            seen.add(key)
            texts.append(text)
            topics.append("Word problems" if source == "gsm8k" else row["subject"])
    return texts, topics


def build_pipeline() -> Pipeline:
    words = TfidfVectorizer(
        tokenizer=tokenize_math,
        token_pattern=None,
        lowercase=False,
        ngram_range=(1, 4),
        min_df=2,
        sublinear_tf=True,
        dtype=np.float32,
    )
    chars = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(2, 5),
        min_df=3,
        max_features=200_000,
        sublinear_tf=True,
        dtype=np.float32,
    )
    return Pipeline(
        [
            ("features", FeatureUnion([("words", words), ("chars", chars)])),
            ("classifier", LogisticRegression(C=50, max_iter=3000)),
        ]
    )


def main() -> None:
    train_x, train_y = load("train")
    test_x, test_y = load("test")
    model = build_pipeline().fit(train_x, train_y)
    # float32 halves the file; predictions are checked after the conversion
    classifier = model.named_steps["classifier"]
    classifier.coef_ = classifier.coef_.astype(np.float32)
    predicted = model.predict(test_x)

    ARTIFACTS.mkdir(exist_ok=True)
    joblib.dump(model, ARTIFACTS / "topic_classifier.joblib", compress=("xz", 6))
    metadata = {
        "name": "tfidf-logreg",
        "version": VERSION,
        "description": "TF-IDF (word 1-4-grams + character 2-5-grams) + logistic regression",
        "topics": [str(c) for c in model.classes_],
        "metrics": {
            "macro_f1": round(float(f1_score(test_y, predicted, average="macro")), 4),
            "accuracy": round(float(accuracy_score(test_y, predicted)), 4),
        },
        "train_size": len(train_x),
        "test_size": len(test_x),
        "sklearn_version": sklearn.__version__,
        "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    (ARTIFACTS / "metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(metadata, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
