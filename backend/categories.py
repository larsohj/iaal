"""Hovedkategorier for arrangementsfilen. Kildenes egne tags beholdes."""

import re
import unicodedata

from bs4 import BeautifulSoup

TAGS_BY_CATEGORY = {
    "kino": (
        "action", "animasjon", "barnefilm", "biografi", "dokumentar", "drama",
        "eventyr", "familiefilm", "fantasy", "komedie", "krim", "musikkfilm",
        "romantikk", "sci-fi", "skrekkfilm", "sort komedie", "superheltfilm",
        "thriller", "imax", "isense", "luxe",
    ),
    "konsert": (
        "jazz", "klassisk", "populaermusikk", "populærmusikk", "julekonsert",
        "folkemusikk", "musikk", "rock", "pop", "metal", "hip-hop/rap", "country",
        "blues", "folk", "r&b", "reggae", "dance/electronic",
    ),
    "kultur": (
        "teater", "dans", "kunst", "foredrag", "historie", "litteratur",
        "forestilling", "scenekunst", "museum", "utstilling",
    ),
    "sport": ("fotball", "friluftsliv", "tur", "kyst", "natur", "yoga"),
    "barn": ("familie",),
    "humor": ("standup", "stand-up", "comedy"),
}
CATEGORY_BY_TAG = {
    tag: category for category, tags in TAGS_BY_CATEGORY.items() for tag in (category, *tags)
}

TICKETMASTER_SEGMENTS = {"music": "konsert", "sports": "sport", "arts & theatre": "kultur"}
TITLE_RULES = {
    "kino": r"\b(?:\w*filmklubb(?:en)?|filmvisning(?:en)?|kinovisning(?:en)?)\b",
    "konsert": r"\b(?:\w*konsert\w*|\w*jazz|musikkfestival)\b|^ålesund live\b",
    "kultur": (
        r"\b(?:\w*utstilling\w*|\w*foredrag|\w*museum(?:et)?|\w*show|"
        r"bokkino|samlesing|\w*verkst[ae]d|(?:språk|strikke)kaf[eéè]|\w*dans|\w*teater|"
        r"leksehjelp|\w*quiz|ballett|omvisning|\w*mark(?:ed|nad)|panelsamtale|strikkehelg)\b"
    ),
    "sport": (
        r"\b(?:\w*trim|\w*klatring|fotball|\w*svømming|\w*padling|\w*bowling|"
        r"naturmøteplass(?:en)?|\w*friluftsliv|minigolf|biljard|utetrening|\w*skøyter|"
        r"\w*topptur\w*|(?:tirsdags|onsdags|nisse|segl)tur|tur (?:til|fra)|open hall|kom og tren)\b|^stikk ut\b"
    ),
    "humor": r"\b(?:stand[ -]?up\w*|humor(?:galla|show|kveld)?)\b",
}
TITLE_RULES = {category: re.compile(pattern) for category, pattern in TITLE_RULES.items()}
TIKKIO_DESCRIPTION_RULES = {
    "konsert": re.compile(
        r"\b(?:konsertstart|(?:årets|ny|nytt|sin|sitt|ei|ein|en) [\w -]{0,45}"
        r"(?:konsert|musikkfestival)|inviter\w* til [\w -]{0,45}konsert)\b"
    ),
    "humor": re.compile(r"\b(?:ny(?:tt)? [\w -]{0,35}stand[ -]?up\w*|stand[ -]?upshow)\b"),
}
CHILD_TITLE = re.compile(
    r"\b(?:for barn\b|\w*barnehag\w*|\w*familieverkst[ae]d|lesestund|bokkino|"
    r"babysong|babysang|babyomvisning|barnekor|søndagsskole|søndagsskule|"
    r"påskeeggjakt|kids|åpen gård)\b"
)
YOUNG_AUDIENCES = {"children", "teenager", "family"}
SOURCE_CATEGORIES = {"aafk": "sport", "bibliotek": "kultur", "viti": "kultur"}


def category_ids(event: dict) -> list[str]:
    """Klassifiser én kildeoppføring før den eventuelt slås sammen med andre."""
    source = event.get("source")
    if source == "odeon":
        return ["kino"]

    categories = dict.fromkeys(
        key for key in event.get("category_ids") or () if key in TAGS_BY_CATEGORY
    )
    for tag in event.get("tags") or ():
        key = CATEGORY_BY_TAG.get(unicodedata.normalize("NFKC", tag).strip().casefold())
        if key:
            categories.setdefault(key, None)

    title = unicodedata.normalize("NFKC", event.get("title") or "").casefold().strip()
    if not (categories.keys() - {"barn"}):
        inferred = [key for key, pattern in TITLE_RULES.items() if pattern.search(title)]
        # «Standupshow» er humor selv om ordet også matcher «show».
        if "humor" in inferred and "kultur" in inferred:
            inferred.remove("kultur")
        categories.update(dict.fromkeys(inferred))
        if source == "tikkio" and not inferred and event.get("description"):
            text = BeautifulSoup(event["description"], "html.parser").get_text(" ").casefold()
            description = " ".join(text.split())
            for key, pattern in TIKKIO_DESCRIPTION_RULES.items():
                if pattern.search(description):
                    categories.setdefault(key, None)

    if key := SOURCE_CATEGORIES.get(source):
        categories.setdefault(key, None)

    audiences = set(event.get("age_groups") or ())
    if (CHILD_TITLE.search(title)
            or (source == "friskus" and audiences <= YOUNG_AUDIENCES
                and audiences & {"children", "family"})):
        categories.setdefault("barn", None)

    return list(categories)


def apply_categories(events: list[dict]) -> list[dict]:
    return [dict(event, category_ids=category_ids(event)) for event in events]
