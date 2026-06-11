from __future__ import annotations

from dataclasses import dataclass

from .parser import TrainStatus


@dataclass(frozen=True)
class StatusChange:
    change_type: str
    current: TrainStatus | None
    previous: TrainStatus | None


POSITIVE_KEYWORDS = ("有座", "可訂", "尚有", "available")
NEGATIVE_KEYWORDS = ("無座", "售完", "額滿", "unavailable")


def _score_status(text: str) -> int:
    normalized = text.lower()
    if any(keyword.lower() in normalized for keyword in POSITIVE_KEYWORDS):
        return 1
    if any(keyword.lower() in normalized for keyword in NEGATIVE_KEYWORDS):
        return -1
    return 0


def diff_statuses(
    previous: list[TrainStatus], current: list[TrainStatus]
) -> list[StatusChange]:
    previous_by_key = {item.identity: item for item in previous}
    current_by_key = {item.identity: item for item in current}
    changes: list[StatusChange] = []

    for key, current_item in current_by_key.items():
        previous_item = previous_by_key.get(key)
        if previous_item is None:
            changes.append(StatusChange("new", current_item, None))
            continue

        if previous_item.status_text != current_item.status_text:
            prev_score = _score_status(previous_item.status_text)
            curr_score = _score_status(current_item.status_text)
            if curr_score > prev_score:
                change_type = "improved"
            elif curr_score < prev_score:
                change_type = "worsened"
            else:
                change_type = "changed"
            changes.append(StatusChange(change_type, current_item, previous_item))

    for key, previous_item in previous_by_key.items():
        if key not in current_by_key:
            changes.append(StatusChange("removed", None, previous_item))

    return changes
