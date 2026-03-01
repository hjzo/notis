"""Web scraper for Tennis on the Lake booking system."""

import asyncio
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

from config import Config


@dataclass
class ClassSession:
    """Represents a tennis class session."""

    session_id: str
    session_name: str
    start_date: str
    program_id: str
    program_name: str


@dataclass
class ClassTimeSlot:
    """Represents a class time slot with availability."""

    program_id: str
    program_name: str
    session_id: str
    session_name: str
    session_start_date: str
    day_of_week: str
    time: str
    is_evening: bool
    is_weekend: bool
    available: bool
    booking_url: str
    title: str
    time_range: str
    price: Optional[str] = None
    location: Optional[str] = None


@dataclass
class SlotRow:
    """Represents a parsed slot row from the HTML."""

    program_id: str
    program_name: str
    session_id: str
    session_name: str
    session_start_date: str
    title: str
    day_of_week: str
    time_range: str
    price: Optional[str]
    location: Optional[str]
    availability: Optional[bool]
    booking_url: Optional[str]


@dataclass
class AvailabilityResult:
    """Complete availability result for all programs."""

    timestamp: str
    program_id: str
    program_name: str
    sessions: List[ClassSession] = field(default_factory=list)
    class_slots: List[ClassTimeSlot] = field(default_factory=list)
    available_slots_all: List[SlotRow] = field(default_factory=list)
    unavailable_slots: List[SlotRow] = field(default_factory=list)
    unknown_slots: List[SlotRow] = field(default_factory=list)
    new_sessions_detected: List[ClassSession] = field(default_factory=list)
    newly_available_slots: List[ClassTimeSlot] = field(default_factory=list)


class TennisScraper:
    """Scrapes Tennis on the Lake for class availability using Playwright."""

    def __init__(self, config: Config):
        self.config = config
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None

    async def get_browser(self) -> Browser:
        """Get or launch the browser."""
        if self.browser is None:
            playwright = await async_playwright().start()
            browser = await getattr(playwright, self.config.playwright_browser).launch(
                headless=self.config.headless_mode
            )
            self.browser = browser
            self.context = await browser.new_context()
        if self.browser is None:
            raise RuntimeError("Browser failed to initialize")
        return self.browser

    async def get_context(self) -> BrowserContext:
        """Get or create the browser context."""
        if self.context is None:
            await self.get_browser()
        if self.context is None:
            raise RuntimeError("Browser context not initialized")
        return self.context

    async def close(self):
        """Close the browser."""
        if self.browser:
            await self.browser.close()
            self.browser = None
            self.context = None

    async def navigate_to_venue_program(self, page: Page, program_id: str) -> bool:
        """Navigate to the program page for a venue."""
        venue_program_url = (
            f"{self.config.base_url}/secure/customer/registration/v1/public/set-venue?vid={self.config.venue_id}"
            f"&redirectTo=%2Fpublic%2Fset-program%3Fpid%3D{program_id}"
        )
        await page.goto(venue_program_url, timeout=30000)
        await page.wait_for_load_state("networkidle", timeout=30000)
        return True

    async def select_session(self, page: Page, session_id: str) -> bool:
        """Click on a session link."""
        session_url = f"{self.config.base_url}/secure/customer/registration/v1/public/set-date-range?did={session_id}"
        await page.goto(session_url, timeout=30000)
        await page.wait_for_load_state("networkidle", timeout=30000)
        return True

    def _is_evening(self, start_minutes: Optional[int]) -> bool:
        """Check if the given time is evening (5pm or later)."""
        if start_minutes is None:
            return False
        return start_minutes >= 17 * 60

    def _is_weekend(self, day_str: str) -> bool:
        """Check if the day is a weekend."""
        day_lower = day_str.lower()
        return "saturday" in day_lower or "sunday" in day_lower

    def _normalize_text(self, text: str) -> str:
        return " ".join(text.split()).strip()

    def _parse_time_range(
        self, time_range: str
    ) -> Tuple[Optional[str], Optional[str], Optional[int]]:
        """Parse a time range into start time, end time, and start minutes."""
        if not time_range:
            return None, None, None

        matches = re.findall(
            r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)", time_range, re.IGNORECASE
        )
        if not matches:
            return None, None, None

        def to_minutes(match: Tuple[str, str, str]) -> int:
            hour = int(match[0])
            minutes = int(match[1]) if match[1] else 0
            period = match[2].lower()
            if period == "pm" and hour != 12:
                hour += 12
            if period == "am" and hour == 12:
                hour = 0
            return hour * 60 + minutes

        start_match = matches[0]
        end_match = matches[1] if len(matches) > 1 else None

        start_minutes = to_minutes(start_match)
        start_time = (
            f"{start_match[0]}:{start_match[1] or '00'}{start_match[2].lower()}"
        )
        end_time = None
        if end_match:
            end_time = f"{end_match[0]}:{end_match[1] or '00'}{end_match[2].lower()}"

        return start_time, end_time, start_minutes

    def _parse_session_start_date(self, start_date_text: str) -> Optional[date]:
        """Parse session start date like 'February 2 - March 1'."""
        if not start_date_text:
            return None

        match = re.search(r"([A-Za-z]+)\s+(\d{1,2})", start_date_text)
        if not match:
            return None

        month_name = match.group(1)
        day_value = int(match.group(2))
        year = date.today().year

        try:
            parsed_date = datetime.strptime(
                f"{month_name} {day_value} {year}", "%B %d %Y"
            ).date()
        except ValueError:
            return None

        today = date.today()
        if parsed_date < today:
            try:
                parsed_date = datetime.strptime(
                    f"{month_name} {day_value} {year + 1}", "%B %d %Y"
                ).date()
            except ValueError:
                return None

        return parsed_date

    def _extract_breadcrumb_session(
        self, html: str
    ) -> Tuple[Optional[str], Optional[str]]:
        """Extract session name/date from breadcrumb on session pages."""
        try:
            from bs4 import BeautifulSoup

            soup = BeautifulSoup(html, "html.parser")
            breadcrumb = soup.find("div", class_="registration-breadcrumb")
            if not breadcrumb:
                return None, None

            session_link = None
            for anchor in breadcrumb.find_all("a", href=True):
                anchor_text = self._normalize_text(anchor.get_text(" ", strip=True))
                if re.search(r"Session\s+\d+", anchor_text, re.IGNORECASE):
                    session_link = anchor
                    break

            if not session_link:
                return None, None

            text = self._normalize_text(session_link.get_text(" ", strip=True))
            session_match = re.search(r"Session\s+(\d+)", text, re.IGNORECASE)
            date_match = re.search(r"([A-Za-z]+\s+\d+\s*-\s*[A-Za-z]+\s+\d+)", text)

            session_name = (
                f"Session {session_match.group(1)}" if session_match else None
            )
            start_date = date_match.group(1) if date_match else None
            return session_name, start_date
        except Exception:
            return None, None

    def _extract_sessions_from_html(
        self, html: str, program_id: str, program_name: str
    ) -> List[ClassSession]:
        """Extract session information from HTML."""
        sessions: List[ClassSession] = []
        try:
            from bs4 import BeautifulSoup

            soup = BeautifulSoup(html, "html.parser")
            seen = set()
            session_pattern = re.compile(r"Session\s+(\d+)", re.IGNORECASE)
            date_pattern = re.compile(r"([A-Za-z]+\s+\d+\s*-\s*[A-Za-z]+\s+\d+)")

            for link in soup.find_all("a", href=True):
                href_raw = link.get("href")
                href = str(href_raw) if href_raw else ""
                if "set-date-range" not in href:
                    continue

                session_id_match = re.search(r"did=([a-f0-9-]+)", href, re.IGNORECASE)
                if not session_id_match:
                    continue

                session_id = session_id_match.group(1)
                if session_id in seen:
                    continue

                container = link.find_parent("div") or link.parent or link
                container_text = self._normalize_text(
                    container.get_text(" ", strip=True)
                )
                session_match = session_pattern.search(container_text)
                date_match = date_pattern.search(container_text)

                heading_text = ""
                heading = link.find_previous("h3")
                if heading:
                    heading_text = self._normalize_text(
                        heading.get_text(" ", strip=True)
                    )
                    if not session_match:
                        session_match = session_pattern.search(heading_text)
                    if not date_match:
                        date_match = date_pattern.search(heading_text)

                session_number = int(session_match.group(1)) if session_match else None
                start_date = date_match.group(1) if date_match else ""
                parsed_start_date = self._parse_session_start_date(start_date)

                if (
                    session_number is not None
                    and session_number < self.config.min_session_number
                ):
                    continue
                if parsed_start_date and parsed_start_date < date.today():
                    continue

                session_name = (
                    f"Session {session_match.group(1)}" if session_match else "Session"
                )

                sessions.append(
                    ClassSession(
                        session_id=session_id,
                        session_name=session_name,
                        start_date=start_date,
                        program_id=program_id,
                        program_name=program_name,
                    )
                )
                seen.add(session_id)
        except Exception as e:
            print(f"Error extracting sessions: {e}")

        return sessions

    def _extract_slot_rows_from_html(
        self,
        html: str,
        program_id: str,
        program_name: str,
        session_id: str,
        session_name: str,
        session_start_date: str,
    ) -> List[SlotRow]:
        """Extract slot row details from HTML."""
        slots: List[SlotRow] = []
        try:
            from bs4 import BeautifulSoup

            soup = BeautifulSoup(html, "html.parser")

            for row in soup.find_all("div", class_="row"):
                col = row.find("div", class_="col-md-10")
                if not col:
                    continue

                title_node = col.find("h2")
                if not title_node:
                    continue

                title_text = self._normalize_text(title_node.get_text(" ", strip=True))
                full_badge = row.select_one("span.badge.badge-danger")
                if full_badge:
                    title_text = self._normalize_text(title_text.replace("full", ""))

                day_text = ""
                time_range = ""
                for info in col.select("span.date-time-info"):
                    if info.select_one("span.glyphicon-calendar"):
                        day_text = self._normalize_text(info.get_text(" ", strip=True))
                    if info.select_one("span.glyphicon-time"):
                        time_range = self._normalize_text(
                            info.get_text(" ", strip=True)
                        )

                price_node = col.find("b")
                price_text = (
                    self._normalize_text(price_node.get_text(strip=True))
                    if price_node
                    else None
                )

                location_node = col.find("div", class_="day-time-info")
                location_text = (
                    self._normalize_text(location_node.get_text(" ", strip=True))
                    if location_node
                    else None
                )

                booking_link = row.select_one("a.btn.btn-primary")
                booking_url = None
                if booking_link and booking_link.get("href"):
                    button_text = self._normalize_text(
                        booking_link.get_text(" ", strip=True)
                    )
                    if button_text.lower() == "book now":
                        href_value = booking_link.get("href")
                        href_text = str(href_value) if href_value else ""
                        booking_url = urljoin(self.config.base_url, href_text)

                availability = None
                if full_badge:
                    availability = False
                elif booking_url:
                    availability = True

                slots.append(
                    SlotRow(
                        program_id=program_id,
                        program_name=program_name,
                        session_id=session_id,
                        session_name=session_name,
                        session_start_date=session_start_date,
                        title=title_text,
                        day_of_week=day_text,
                        time_range=time_range,
                        price=price_text,
                        location=location_text,
                        availability=availability,
                        booking_url=booking_url,
                    )
                )
        except Exception as e:
            print(f"Error extracting class slots: {e}")

        return slots

    def _to_class_slot(self, slot: SlotRow) -> Optional[ClassTimeSlot]:
        """Convert a slot row to a ClassTimeSlot if it matches filters."""
        start_time, _end_time, start_minutes = self._parse_time_range(slot.time_range)
        is_weekend = self._is_weekend(slot.day_of_week)
        is_evening = self._is_evening(start_minutes)

        if not slot.booking_url:
            return None

        if not (is_weekend or is_evening):
            return None

        return ClassTimeSlot(
            program_id=slot.program_id,
            program_name=slot.program_name,
            session_id=slot.session_id,
            session_name=slot.session_name,
            session_start_date=slot.session_start_date,
            day_of_week=slot.day_of_week,
            time=start_time or slot.time_range,
            is_evening=is_evening,
            is_weekend=is_weekend,
            available=True,
            booking_url=slot.booking_url,
            title=slot.title,
            time_range=slot.time_range,
            price=slot.price,
            location=slot.location,
        )

    async def check_program_availability(
        self, program_id: str, program_name: str
    ) -> AvailabilityResult:
        """Check availability for a specific program."""
        result = AvailabilityResult(
            timestamp=datetime.now().isoformat(),
            program_id=program_id,
            program_name=program_name,
        )

        await self.get_browser()
        context = await self.get_context()
        page = await context.new_page()

        try:
            await self.navigate_to_venue_program(page, program_id)
            html = await page.content()
            sessions = self._extract_sessions_from_html(html, program_id, program_name)
            result.sessions = []

            for session in sessions:
                await self.select_session(page, session.session_id)
                session_html = await page.content()
                if "No date range available." in session_html:
                    print(
                        f"No date ranges available for {program_name} ({session.session_name})."
                    )
                    continue

                breadcrumb_session_name, breadcrumb_start_date = (
                    self._extract_breadcrumb_session(session_html)
                )

                session_name = breadcrumb_session_name or session.session_name
                start_date = breadcrumb_start_date or session.start_date

                session.session_name = session_name
                session.start_date = start_date

                session_number_match = re.search(r"Session\s+(\d+)", session_name)
                if session_number_match:
                    session_number = int(session_number_match.group(1))
                    if session_number < self.config.min_session_number:
                        print(f"Skipping session below minimum: {session_name}")
                        continue

                if start_date:
                    parsed_date = self._parse_session_start_date(start_date)
                    if parsed_date and parsed_date < date.today():
                        print(
                            f"Skipping past session based on breadcrumb: {session_name}"
                        )
                        continue

                result.sessions.append(session)

                rows = self._extract_slot_rows_from_html(
                    session_html,
                    program_id,
                    program_name,
                    session.session_id,
                    session_name,
                    start_date,
                )

                for row in rows:
                    if row.availability is True:
                        result.available_slots_all.append(row)
                        class_slot = self._to_class_slot(row)
                        if class_slot:
                            result.class_slots.append(class_slot)
                    elif row.availability is False:
                        result.unavailable_slots.append(row)
                    else:
                        result.unknown_slots.append(row)

        except Exception as e:
            print(f"Error checking program {program_id}: {e}")
        finally:
            await page.close()

        return result

    async def check_all_availability(self) -> Dict[str, AvailabilityResult]:
        """Check availability for all configured programs."""
        results = {}

        program_names = {
            "4": "Advanced Intermediate 3.7+ (Adult)",
            "23": "Advanced Select 4.0-4.5+ (Adult)",
        }

        for program_id in self.config.program_ids:
            program_name = program_names.get(program_id, f"Program {program_id}")
            print(f"Checking availability for {program_name}...")
            results[program_id] = await self.check_program_availability(
                program_id, program_name
            )

        return results


async def scrape_tennis_availability(
    config: Optional[Config] = None,
) -> Dict[str, AvailabilityResult]:
    """Main function to scrape tennis availability."""
    if config is None:
        from config import get_config

        config = get_config()

    scraper = TennisScraper(config)
    try:
        return await scraper.check_all_availability()
    finally:
        await scraper.close()


if __name__ == "__main__":

    async def main():
        from config import get_config

        config = get_config()
        results = await scrape_tennis_availability(config)

        for program_id, result in results.items():
            print(f"\n=== Program {program_id} ===")
            print(f"Found {len(result.sessions)} sessions")
            print(f"Found {len(result.available_slots_all)} available slots (all)")
            print(f"Found {len(result.class_slots)} available slots (filtered)")
            print(f"Found {len(result.unavailable_slots)} unavailable slots")
            print(f"Found {len(result.unknown_slots)} unknown slots")

            if result.available_slots_all:
                print("\nAvailable slots (all):")
                for slot in result.available_slots_all:
                    print(
                        f"  [AVAILABLE] {slot.session_name} - {slot.day_of_week} @ {slot.time_range}"
                    )

            if result.class_slots:
                print("\nAvailable slots (filtered):")
                for slot in result.class_slots:
                    print(
                        f"  [AVAILABLE] {slot.session_name} - {slot.day_of_week} @ {slot.time_range}"
                    )

            if result.unavailable_slots:
                print("\nUnavailable slots:")
                for slot in result.unavailable_slots:
                    print(
                        f"  [FULL] {slot.session_name} - {slot.day_of_week} @ {slot.time_range}"
                    )

            if result.unknown_slots:
                print("\nUnknown slots:")
                for slot in result.unknown_slots:
                    print(
                        f"  [UNKNOWN] {slot.session_name} - {slot.day_of_week} @ {slot.time_range}"
                    )

    asyncio.run(main())
