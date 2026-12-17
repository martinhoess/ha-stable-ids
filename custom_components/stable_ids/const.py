"""Konstanten für stable_ids."""

from datetime import timedelta

DOMAIN = "stable_ids"
STORAGE_KEY = DOMAIN
STORAGE_VERSION = 1

CHECK_INTERVAL = timedelta(hours=24)
WATCH_INTERVAL = timedelta(days=7)
WATCH_URL = (
    "https://api.github.com/repos/home-assistant/feature-requests/discussions/5460"
)
WATCH_LINK = "https://github.com/home-assistant/feature-requests/discussions/5460"

REASON_NEW = "new"
REASON_SHORT_NAME = "short_name"
REASON_AREA = "area"
REASON_UNDO = "undo"

ISSUE_SHORT_NAME = "short_name"
ISSUE_WATCH = "watch_5460"
