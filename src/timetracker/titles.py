"""Window title cleanup and exclusion. The rules apply to every application."""
import re
import unicodedata

MAX_LENGTH = 300
# Unread and notification counters at the start of a title, such as "(3) ".
COUNTER = re.compile(r"^[\(\[]\s*\d[\d,.]*\+?\s*[\)\]]\s*")
# The window manager appends " <2>" to windows with identical titles.
DUPLICATE_SUFFIX = re.compile(r"\s<\d+>$")
SPINNER_PUNCTUATION = "•·∙◦*"
# Variation selectors and the joiner left behind by a removed emoji.
INVISIBLE = "\ufe0e\ufe0f\u200d"


def _is_braille(character):
    return 0x2800 <= ord(character) <= 0x28FF


def normalize(title):
    """Removes progress spinners, status symbols and counters."""
    text = "".join(" " if unicodedata.category(c) == "Cc" else c for c in str(title))
    # Braille patterns are used almost exclusively as terminal spinners.
    text = "".join(c for c in text if not _is_braille(c))
    while True:
        text = text.strip()
        if not text:
            break
        first = text[0]
        # "Other symbol" covers spinner glyphs and status icons. Characters such
        # as "~", "$" and "+" belong to paths and commands, so they stay.
        if unicodedata.category(first) == "So" or first in SPINNER_PUNCTUATION or first in INVISIBLE:
            text = text[1:]
            continue
        match = COUNTER.match(text)
        if match:
            text = text[match.end():]
            continue
        break
    text = DUPLICATE_SUFFIX.sub("", text)
    return " ".join(text.split())[:MAX_LENGTH]


# Separators that stand between a window title and the app's name at its end.
APP_SEPARATORS = (" \u2014 ", " \u2013 ", " - ")


def without_app(title, app):
    """A window title without the app's name at its end, for display.

    The result is empty for a title that only names the app.
    """
    name = app.casefold()
    if not title or not name:
        return title
    if title.casefold() == name:
        return ""
    for separator in APP_SEPARATORS:
        head, found, tail = title.rpartition(separator)
        last = tail.casefold().strip()
        # "Mozilla Firefox" names the app "Firefox", as does "Firefox Web Browser".
        if found and (last == name or last.endswith(" " + name) or last.split()[-1:] == name.split()[:1]):
            return head.rstrip()
    return title


def skeleton(title):
    """The letters of a title. Titles that differ only in numbers or symbols match."""
    return "".join(c for c in title.casefold() if c.isalpha())


def is_excluded(phrases, title, app, app_id=""):
    haystacks = (title.casefold(), app.casefold(), app_id.casefold())
    return any(phrase.casefold() in text for phrase in phrases if phrase for text in haystacks)
