"""Names and numbers used in more than one place."""

from datetime import timedelta
import logging

DOMAIN = "tvguideapi"
LOGGER = logging.getLogger(__package__)

CONF_CHANNELS = "channels"

# The guide is read this often, this far ahead. A failed read is tried again sooner.
EVERY = timedelta(hours=3)
AGAIN = timedelta(minutes=10)
AHEAD = timedelta(days=2)
