import pytest

from backend.categories import category_ids


@pytest.mark.parametrize(("event", "expected"), [
    ({"source": "aafk"}, ["sport"]),
    ({"source": "bibliotek", "title": "Samlesing"}, ["kultur"]),
    ({"source": "bypatrioten", "title": "Ålesund Filmklubb"}, ["kino"]),
    ({"source": "bypatrioten", "title": "Bokkino på Moa bibliotek"}, ["kultur", "barn"]),
    ({"source": "friskus", "tags": ["friluftsliv", "tur"]}, ["sport"]),
    ({"source": "friskus", "title": "LHL – Krakketrim", "age_groups": ["pensioner"]}, ["sport"]),
    ({"source": "friskus", "title": "Hobbyverkstad for barn"}, ["kultur", "barn"]),
    ({"source": "friskus", "title": "Aktivitet", "age_groups": ["children", "family"]}, ["barn"]),
    ({"source": "friskus", "title": "Frivillig for Stikk UT!"}, []),
    ({"source": "friskus", "title": "Sosialt treff", "age_groups": ["children", "family", "senior"]}, []),
    ({"source": "odeon", "tags": ["historie"]}, ["kino"]),
    ({"source": "odeon"}, ["kino"]),
    ({"source": "parken", "tags": ["Musikk", "få billetter igjen"]}, ["konsert"]),
    ({"source": "parken", "tags": ["annet", "utsolgt"]}, []),
    ({"source": "ticketmaster", "tags": [" ROCK "]}, ["konsert"]),
    ({"source": "tikkio", "title": "Standupshow"}, ["humor"]),
    ({"source": "tikkio", "title": "Til deg som venter",
      "description": "<p><strong>Konsertstart</strong> 18:00</p>"}, ["konsert"]),
    ({"source": "tikkio", "title": "Romjulsfest", "description": "<p>God mat og god musikk</p>"}, []),
    ({"source": "viti", "tags": ["kunst"]}, ["kultur"]),
    ({"source": "viti", "title": "Open gard"}, ["kultur"]),
])
def test_assigns_main_categories_from_source_metadata_and_clear_signals(event, expected):
    assert category_ids(event) == expected
