"""Research topic monitoring and new-paper alerting module."""

from scholarloop.monitor.store import SQLiteWatchStore, WatchStore, make_topic_id
from scholarloop.monitor.watcher import ResearchMonitor, TopicWatcher, WatchCheckResult

__all__ = [
    "ResearchMonitor",
    "SQLiteWatchStore",
    "TopicWatcher",
    "WatchCheckResult",
    "WatchStore",
    "make_topic_id",
]
