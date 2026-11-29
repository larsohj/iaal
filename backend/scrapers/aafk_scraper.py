import json
import re
from datetime import datetime

from backend.models import EventData
from backend.scrapers.base import BaseScraper

AAFK_URL = "https://aafk.ticketco.events"

# Norske dag- og månedsnavn for parsing
MONTHS_NO = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4,
    "mai": 5, "jun": 6, "jul": 7, "aug": 8,
    "sep": 9, "okt": 10, "nov": 11, "des": 12,
    "januar": 1, "februar": 2, "mars": 3, "april": 4,
    "juni": 6, "juli": 7, "august": 8,
    "september": 9, "oktober": 10, "november": 11, "desember": 12,
}

# Titler som ikke er kamper
SKIP_TITLES = {"sesongkort", "tango", "plastkort", "nettbutikk", "abonnement"}


class AafkScraper(BaseScraper):
    source_name = "aafk"

    def scrape(self) -> list[EventData]:
        resp = self._get(AAFK_URL)
        match = re.search(r'"page"\s*:\s*(?=\{)', resp.text)
        if not match:
            return []
        page, _ = json.JSONDecoder().raw_decode(resp.text, match.end())

        events = []
        seen_ids = set()

        # Hero-event (øverst, annet datoformat)
        hero = self._event(page.get("hero"), hero=True)
        if hero:
            events.append(hero)

        # Item-events (med location-felt)
        listings = [page.get("next"), *page.get("upcoming", []), *page.get("items", []),
                    *page.get("highlighted", [])]
        for listing in listings:
            event = self._event(listing)
            if event is None or event.source_id in seen_ids:
                continue
            if hero and event.source_id == hero.source_id:
                hero.url = hero.url or event.url
                if event.start_at is None:
                    continue
                # Kamplisten har eksplisitt årstall, toppoppslaget har bare dag og måned.
                hero.start_at = event.start_at
            else:
                events.append(event)
            seen_ids.add(event.source_id)

        self.logger.info(f"Hentet {len(events)} kamper fra AaFK")
        return events

    def _event(self, row: dict | None, *, hero: bool = False) -> EventData | None:
        if not row or not row.get("id") or not row.get("startAt"):
            return None
        title = (row.get("title") or "").strip()
        if not title or self._should_skip(title):
            return None
        parse_date = self._parse_hero_date if hero else self._parse_item_date
        return EventData(
            source="aafk",
            source_id=f"aafk-{row['id']}",
            title=title,
            start_at=parse_date(row["startAt"]),
            location_name=row.get("location") or "Color Line Stadion",
            city="Ålesund",
            price_text=row.get("minPrice") or None,
            is_free=False,
            image_url=row.get("image") or None,
            url=row.get("detailsUrl") or row.get("purchaseUrl") or None,
            tags=["fotball"],
        )

    @staticmethod
    def _should_skip(title: str) -> bool:
        return any(k in title.lower() for k in SKIP_TITLES)

    @staticmethod
    def _parse_hero_date(raw: str) -> str | None:
        """Parse '07 april 19:00' → ISO 8601. Antar inneværende år."""
        match = re.match(r"(\d{1,2})\s+(\w+)\s+(\d{1,2}):(\d{2})", raw)
        if not match:
            return None
        day = int(match.group(1))
        month = MONTHS_NO.get(match.group(2).lower().rstrip("."))
        if not month:
            return None
        hour, minute = int(match.group(3)), int(match.group(4))
        year = datetime.now().year
        try:
            return datetime(year, month, day, hour, minute).isoformat()
        except ValueError:
            return None

    @staticmethod
    def _parse_item_date(raw: str) -> str | None:
        """Parse 'søndag, 12 apr. 2026, 17:00' → ISO 8601."""
        match = re.search(r"(\d{1,2})\s+(\w+?)\.?\s+(\d{4}),?\s+(\d{1,2}):(\d{2})", raw)
        if not match:
            return None
        day = int(match.group(1))
        month = MONTHS_NO.get(match.group(2).lower().rstrip("."))
        if not month:
            return None
        year = int(match.group(3))
        hour, minute = int(match.group(4)), int(match.group(5))
        try:
            return datetime(year, month, day, hour, minute).isoformat()
        except ValueError:
            return None
