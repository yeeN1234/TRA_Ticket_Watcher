from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NotificationResult:
    success: bool
    error_message: str = ""


class Notifier:
    async def send(self, message: str) -> NotificationResult:
        return NotificationResult(success=True)
