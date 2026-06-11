from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class TrainStatus:
    train_no: str
    train_type: str
    departure_time: str
    arrival_time: str
    duration: str
    status_text: str

    @property
    def identity(self) -> tuple[str, str, str]:
        return (self.train_no, self.departure_time, self.arrival_time)

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


def parse_result_rows(rows: list[dict[str, str]]) -> list[TrainStatus]:
    """Normalize already-extracted TRA table rows into TrainStatus records."""
    statuses: list[TrainStatus] = []
    for row in rows:
        statuses.append(
            TrainStatus(
                train_no=row.get("train_no", "").strip(),
                train_type=row.get("train_type", "").strip(),
                departure_time=row.get("departure_time", "").strip(),
                arrival_time=row.get("arrival_time", "").strip(),
                duration=row.get("duration", "").strip(),
                status_text=row.get("status_text", "").strip(),
            )
        )
    return statuses
