"""Monitor module interface for independent team implementation."""

from __future__ import annotations

from typing import Protocol

from scholarloop.schemas import Paper, WatchTopic


class TopicWatcher(Protocol):
    """Contract for monitoring research topics for newly published papers."""

    def check_topic(self, topic: WatchTopic) -> list[Paper]:
        """Return papers matching `topic` that have not yet been seen."""
        ...
