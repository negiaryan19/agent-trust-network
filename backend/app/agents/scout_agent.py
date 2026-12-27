"""Scout — Requirement understanding via TF-IDF cosine similarity."""

from sklearn.feature_extraction.text import TfidfVectorizer

from ..core.policy import STOP_WORDS
from ..services.scheduling import DATA
from .base_agent import BaseAgent

ACTIVITIES = DATA["activities"]
VECTOR = TfidfVectorizer(stop_words=STOP_WORDS)
INDEX = VECTOR.fit_transform(a["text"] for a in ACTIVITIES)


def match_activity(text: str, vectorizer: TfidfVectorizer, matrix, activities: list[dict]):
    scores = (matrix @ vectorizer.transform([text]).T).toarray().ravel()
    score_map = {
        activities[i]["id"]: round(float(scores[i]), 4)
        for i in range(len(activities))
    }
    top = float(max(scores)) if len(scores) else 0.0
    if top <= 0.0:
        return None, score_map, "No approved activity matched. Specify robotics or microscopy."
    close = [i for i, v in enumerate(scores) if v > 0 and (top - float(v)) < 0.05]
    if len(close) != 1:
        return (
            None,
            score_map,
            "Request is ambiguous across multiple activities. Specify robotics or microscopy.",
        )
    return activities[close[0]], score_map, None


def interpret(req: dict) -> dict:
    activity, all_scores, error = match_activity(
        req["text"], VECTOR, INDEX, ACTIVITIES
    )
    if not activity:
        return {
            "status": "NEEDS_CLARIFICATION",
            "reason": error or "Specify robotics or microscopy.",
            "all_scores": all_scores,
        }
    return {
        "activity": activity["id"],
        "requires": activity["requires"],
        "seats": req["seats"],
        "allowed": req["allowed"],
        "similarity": all_scores[activity["id"]],
        "all_scores": all_scores,
        "next": "schedule",
    }


class ScoutAgent(BaseAgent):
    handler_name = "scout"
    capability = "interpret"

    def run(self, payload: dict) -> dict:
        return interpret(payload)
