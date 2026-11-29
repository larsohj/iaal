"""
Kjør alle scrapers og skriv events.json til docs/.

Brukes av GitHub Actions for å generere statisk data
som serveres via GitHub Pages / jsDelivr.
"""

from collections import defaultdict
from tempfile import NamedTemporaryFile
import json
import logging
import sys
from datetime import datetime, time, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

# Sørg for at prosjektroten (parent av backend/) er i sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.categories import apply_categories
from backend.deduplicate import deduplicate_events
from backend.geography import apply_geography
from backend.scrapers.friskus_scraper import FriskusScraper
from backend.scrapers.viti_scraper import VitiScraper
from backend.scrapers.tikkio_scraper import TikkioScraper
from backend.scrapers.parken_scraper import ParkenScraper
from backend.scrapers.bibliotek_scraper import BibliotekScraper
from backend.scrapers.bypatrioten_scraper import BypatriotenScraper
from backend.scrapers.odeon_scraper import OdeonScraper
from backend.scrapers.ticketmaster_scraper import TicketmasterScraper
from backend.scrapers.aafk_scraper import AafkScraper

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("generate")

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "docs"
OSLO = ZoneInfo("Europe/Oslo")


def run_scrapers() -> tuple[list[dict], list[str]]:
    """Kjør alle scrapers. Returnerer (events_dicts, failed_sources)."""
    scrapers = [
        FriskusScraper(),
        VitiScraper(),
        TikkioScraper(),
        ParkenScraper(),
        BibliotekScraper(),
        BypatriotenScraper(),
        OdeonScraper(),
        TicketmasterScraper(),
        AafkScraper(),
    ]

    all_events = []
    failed = []

    for scraper in scrapers:
        try:
            events = scraper.scrape()
            logger.info(f"{scraper.source_name}: {len(events)} hendelser")
            rows = [event.to_dict() for event in events]
            all_events.extend(rows)
        except Exception as e:
            logger.error(f"{scraper.source_name} feilet: {e}")
            failed.append(scraper.source_name)

    return all_events, failed


def merge_with_existing(new_events: list[dict], failed_sources: list[str]) -> list[dict]:
    """Hent siste tilgjengelige kildedata for kilder som feilet."""
    if not failed_sources:
        return new_events

    snapshot = OUTPUT_DIR.parent / "backend/state/source_events.json"
    if snapshot.exists():
        sources = json.loads(snapshot.read_text(encoding="utf-8"))
        preserved = [row for source in failed_sources for row in sources.get(source, [])]
    else:
        # Før første snapshot er bare de publiserte oppføringene tilgjengelige.
        legacy = OUTPUT_DIR / "events.json"
        rows = json.loads(legacy.read_text(encoding="utf-8"))["events"] if legacy.exists() else []
        preserved = [row for row in rows if row["source"] in failed_sources]

    return new_events + preserved


def save_source_snapshot(events: list[dict]) -> None:
    """Erstatt alle kildegruppene samlet. En tom gruppe har ingen oppføringer."""
    groups = defaultdict(list)
    for event in events:
        groups[event["source"]].append(event)
    snapshot = OUTPUT_DIR.parent / "backend/state/source_events.json"
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=snapshot.parent, delete=False) as tmp:
        temporary = Path(tmp.name)
        try:
            json.dump(groups, tmp, ensure_ascii=False, indent=2)
            tmp.close()
            temporary.replace(snapshot)
        finally:
            temporary.unlink(missing_ok=True)



def normalize_datetime(dt_str: str | None) -> str | None:
    """Behold datoer og skriv tidsfestede arrangementer som lokal tid i Oslo."""
    if not dt_str or len(dt_str) == 10:
        return dt_str
    try:
        value = datetime.fromisoformat(dt_str)
    except ValueError:
        return dt_str
    if value.tzinfo is not None:
        value = value.astimezone(OSLO).replace(tzinfo=None)
    return value.isoformat(timespec="seconds")


def _utc_deadline(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        deadline = datetime.fromisoformat(value)
    except ValueError:
        return None
    if len(value) == 10:
        # En dato uten klokkeslett gjelder hele den lokale dagen.
        deadline = datetime.combine(deadline.date(), time.max)
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=OSLO)
    return deadline.astimezone(timezone.utc)


def filter_past_events(events: list[dict], *, now: datetime | None = None) -> list[dict]:
    """Behold pågående og kommende arrangementer med eller uten tidssone."""
    now = now if now is not None else datetime.now(timezone.utc)
    kept = []
    for event in events:
        start = _utc_deadline(event.get("start_at"))
        end = _utc_deadline(event.get("end_at"))
        deadline = max(start, end) if start is not None and end is not None else end or start
        if deadline is None or deadline >= now:
            kept.append(event)
    if len(kept) < len(events):
        logger.info("Fjernet %d utgåtte hendelser", len(events) - len(kept))
    return kept


def normalize_events(events: list[dict]) -> list[dict]:
    """Normaliser tidssoner for alle events."""
    for e in events:
        e["start_at"] = normalize_datetime(e.get("start_at"))
        e["end_at"] = normalize_datetime(e.get("end_at"))
    return events


def write_events_json(events: list[dict], failed: list[str]) -> Path:
    """Skriv events.json til docs/."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total": len(events),
        "failed_sources": failed,
        "events": events,
    }

    output_path = OUTPUT_DIR / "events.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    logger.info(f"Skrev {len(events)} hendelser til {output_path}")
    return output_path


def main():
    logger.info("Starter scraping...")
    events, failed = run_scrapers()
    events = merge_with_existing(events, failed)
    save_source_snapshot(events)
    events = filter_past_events(events)
    events = apply_categories(apply_geography(events))
    before_deduplication = len(events)
    events = deduplicate_events(events, failed)
    logger.info("Slo sammen %d dublettoppføringer", before_deduplication - len(events))
    events = normalize_events(events)
    path = write_events_json(events, failed)

    total_sources = 9
    ok_sources = total_sources - len(failed)
    logger.info(f"Ferdig. {len(events)} hendelser fra {ok_sources}/{total_sources} kilder")

    if failed:
        logger.warning(f"Feilede kilder: {', '.join(failed)}")

    return path


if __name__ == "__main__":
    main()
