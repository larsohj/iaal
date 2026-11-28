from backend.deduplicate import deduplicate_events


def test_uses_library_listing_and_does_not_merge_distinct_venues():
    base = {"start_at": "2026-12-01T17:00:00", "title": "Samlesing", "city": "Ålesund"}
    events = [
        {**base, "source": "friskus", "location_name": "Ålesund bibliotek, lokalsamlinga"},
        {**base, "source": "bypatrioten", "location_name": "Ålesund bibliotek"},
        {**base, "source": "bibliotek", "location_name": "Ålesund bibliotek", "source_id": "bibliotek-1"},
        {**base, "source": "bibliotek", "location_name": "Moa bibliotek", "source_id": "bibliotek-2"},
    ]
    result = deduplicate_events(events, [])
    assert [e["source_id"] for e in result] == ["bibliotek-1", "bibliotek-2"]


def test_general_venue_cannot_merge_showings_in_two_rooms():
    base = {"start_at": "2026-11-28T13:00:00", "title": "Konsert", "city": "Ålesund"}
    events = [
        {**base, "source": "parken", "location_name": "Parken kulturhus – Hovedscene"},
        {**base, "source": "friskus", "location_name": "Parken kulturhus"},
        {**base, "source": "parken", "location_name": "Parken kulturhus – Foajeen"},
    ]
    assert deduplicate_events(events, []) == events


def test_keeps_date_only_and_distinct_instants_on_daylight_saving_transition():
    base = {"title": "Konsert", "city": "Ålesund", "location_name": "Parken kulturhus"}
    events = [
        {**base, "source": "parken", "start_at": "2026-10-25T02:30:00+02:00"},
        {**base, "source": "friskus", "start_at": "2026-10-25T02:30:00+01:00"},
        {**base, "source": "tikkio", "start_at": "2026-10-25T02:30:00"},
        {**base, "source": "parken", "start_at": "2026-10-25"},
        {**base, "source": "friskus", "start_at": "2026-10-25"},
    ]
    assert deduplicate_events(events, []) == events


def test_borgund_shared_ticket_preserves_other_showings():
    from backend.deduplicate import BORGUND_LISTINGS, BORGUND_TICKET, deduplicate_events

    rows = [dict(source=source, source_id=identifier, title=source, city="Ålesund",
                 start_at="2026-11-29T12:00:00", location_name=source)
            for source, identifier in sorted(BORGUND_LISTINGS)]
    other = dict(rows[0], start_at="2026-11-29T15:00:00")
    merged, later = deduplicate_events([*rows, other], [])
    assert merged["url"] == BORGUND_TICKET
    assert merged["location_name"] == "Borgund Dyreklubb"
    assert later == other


def test_terminalen_shared_ticket_preserves_other_performances():
    from backend.deduplicate import ZUGLY_TICKET, deduplicate_events

    ticket = dict(source="tikkio", source_id="tikkio-1e75d740dadf41bd664c56ec5448fa41",
                  title="Zugly // Terminalen", start_at="2026-11-28T19:00:00",
                  end_at="2026-11-28T23:00:00", location_name="Terminalen")
    calendar = dict(ticket, source="bypatrioten", source_id="bypatrioten-34811-2026-11-28",
                    title="Zugly – Support: Daufødt", end_at="2026-11-28T21:00:00")
    later = dict(calendar, start_at="2026-11-28T20:00:00")
    merged, separate = deduplicate_events([calendar, ticket, later], [])
    assert (merged["url"], merged["location_name"], merged["end_at"]) == (
        ZUGLY_TICKET, "Terminalen Byscene", ticket["end_at"])
    assert separate == later
