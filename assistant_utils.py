"""Date/time helpers, validation and logging."""
import logging
import re
from datetime import datetime

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
log = logging.getLogger("assistant")  # console only, so no speech is saved to disk


class AssistantError(Exception):
    """An error with a message that is safe to show to the user."""


def current_time():
    return datetime.now().strftime("The time is %I:%M %p.")


def current_date():
    return datetime.now().strftime("Today is %A, %d %B %Y.")


def clean_text(text):
    """Lowercase, drop punctuation (keeping dots in web addresses), trim spaces."""
    text = re.sub(r"[^a-z0-9.'+# ]", " ", str(text).lower())
    return " ".join(text.split()).strip(". ")[:200]
