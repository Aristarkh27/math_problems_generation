"""Loading the trained model and running it."""

import re
from pathlib import Path

import joblib
from sklearn.pipeline import Pipeline

from app.schemas import ModelInfo, TopicProbability

_CYRILLIC = re.compile(r"[\u0400-\u04ff]")
NON_ENGLISH_WARNING = (
    "The model was trained on English problems; predictions for Russian text are unreliable."
)


class TopicClassifier:
    def __init__(self, pipeline: Pipeline, info: ModelInfo) -> None:
        self._pipeline = pipeline
        self.info = info

    @classmethod
    def load(cls, directory: Path) -> "TopicClassifier":
        # joblib uses pickle: only load artifacts produced by our own ml/train.py
        pipeline = joblib.load(directory / "topic_classifier.joblib")
        info = ModelInfo.model_validate_json((directory / "metadata.json").read_bytes())
        return cls(pipeline, info)

    def predict(self, text: str) -> list[TopicProbability]:
        """Return every topic with its probability, most likely first."""
        probabilities = self._pipeline.predict_proba([text])[0]
        ranked = sorted(
            zip(self._pipeline.classes_, probabilities, strict=True), key=lambda p: -p[1]
        )
        return [TopicProbability(topic=str(t), probability=float(p)) for t, p in ranked]

    @staticmethod
    def warning_for(text: str) -> str | None:
        return NON_ENGLISH_WARNING if _CYRILLIC.search(text) else None
