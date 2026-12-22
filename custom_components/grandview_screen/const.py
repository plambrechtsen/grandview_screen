"""Constants for the Grandview Projector Screen integration."""

from datetime import timedelta

DOMAIN = "grandview_screen"

# Same interval the screen's own web page uses.
SCAN_INTERVAL = timedelta(seconds=5)
