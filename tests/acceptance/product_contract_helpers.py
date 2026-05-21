"""Shared helpers for product acceptance recovery contract tests."""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta, timezone
from html import unescape
from html.parser import HTMLParser

from app.models.attendance import ShiftAssignment, ShiftTemplate
from app.models.ot import OtRequest
from app.models.reference import Aircraft, ShopStream, WorkPackage
from app.models.rfo import RfoTransferRequest
from app.models.rfo_state import RfoCheckin, RfoEvent, RfoIssue, SupervisorMemo
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot
from app.models.tracking import DailyAssignment
from app.models.user_shop_access import UserShopAccess


class _VisibleTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "template"}:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "template"} and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self._skip_depth:
            self.parts.append(data)


class _BodyParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._in_body = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_text = "".join(
            f' {name}="{value or ""}"'
            for name, value in attrs
        )
        if tag == "body":
            self._in_body = True
        if self._in_body:
            self.parts.append(f"<{tag}{attr_text}>")

    def handle_endtag(self, tag: str) -> None:
        if self._in_body:
            self.parts.append(f"</{tag}>")
        if tag == "body":
            self._in_body = False

    def handle_data(self, data: str) -> None:
        if self._in_body:
            self.parts.append(data)


class _BlockByIdParser(HTMLParser):
    def __init__(self, target_id: str) -> None:
        super().__init__()
        self.target_id = target_id
        self.parts: list[str] = []
        self._depth = 0
        self._capture = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = {name: value or "" for name, value in attrs}
        attr_text = "".join(f' {name}="{value}"' for name, value in attrs_dict.items())
        if attrs_dict.get("id") == self.target_id and not self._capture:
            self._capture = True
            self._depth = 0
        if self._capture:
            self.parts.append(f"<{tag}{attr_text}>")
            self._depth += 1

    def handle_endtag(self, tag: str) -> None:
        if self._capture:
            self.parts.append(f"</{tag}>")
            self._depth -= 1
            if self._depth <= 0:
                self._capture = False

    def handle_data(self, data: str) -> None:
        if self._capture:
            self.parts.append(data)


class _RfoRowParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[str] = []
        self._capture = False
        self._depth = 0
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = {name: value or "" for name, value in attrs}
        attr_text = "".join(f' {name}="{value}"' for name, value in attrs_dict.items())
        starts_row = any(
            name.startswith("data-rfo-row")
            for name in attrs_dict
        ) or re.search(r"\brfo\b", attrs_dict.get("class", ""), re.IGNORECASE)
        if starts_row and not self._capture:
            self._capture = True
            self._depth = 0
            self._parts = []
        if self._capture:
            self._parts.append(f"<{tag}{attr_text}>")
            self._depth += 1

    def handle_endtag(self, tag: str) -> None:
        if self._capture:
            self._parts.append(f"</{tag}>")
            self._depth -= 1
            if self._depth <= 0:
                row = "".join(self._parts)
                if "RFO-" in row or "data-rfo-row" in row:
                    self.rows.append(row)
                self._capture = False
                self._parts = []

    def handle_data(self, data: str) -> None:
        if self._capture:
            self._parts.append(data)


def visible_text(html: str) -> str:
    parser = _VisibleTextParser()
    parser.feed(html)
    return re.sub(r"\s+", " ", unescape(" ".join(parser.parts))).strip()


def body_markup(html: str) -> str:
    parser = _BodyParser()
    parser.feed(html)
    return "".join(parser.parts)


def extract_block_by_id(html: str, element_id: str) -> str:
    parser = _BlockByIdParser(element_id)
    parser.feed(html)
    return "".join(parser.parts)


def extract_rfo_rows(html: str) -> list[str]:
    parser = _RfoRowParser()
    parser.feed(html)
    return parser.rows


def missing_terms(text: str, required_terms: tuple[str, ...]) -> list[str]:
    return [term for term in required_terms if term not in text]


async def seed_lobby_scope(db) -> dict[str, int]:
    """Seed the parent/child shop structure expected by lobby scope tests."""
    async with db() as session:
        parent = Shop(
            code="CIS",
            name="CIS",
            shop_level="PARENT",
            is_lobby_visible=True,
            created_by=1,
        )
        fabric = Shop(code="FAB", name="Fabric Shop", parent=parent, created_by=1)
        painting = Shop(code="PNT", name="Painting Shop", parent=parent, created_by=1)
        fiberglass = Shop(code="FIB", name="Fiberglass Shop", parent=parent, created_by=1)
        galley = Shop(code="GAL", name="Galley & Lavatory Shop", parent=parent, created_by=1)
        session.add_all([parent, fabric, painting, fiberglass, galley])
        await session.flush()
        await session.commit()
        return {
            "parent_shop_id": parent.id,
            "fabric_shop_id": fabric.id,
            "painting_shop_id": painting.id,
            "fiberglass_shop_id": fiberglass.id,
            "galley_shop_id": galley.id,
        }


async def seed_product_acceptance_aircraft(db) -> dict[str, int]:
    """Seed aircraft/RFO operational data for rendered Product Acceptance tests."""
    today = date.today()
    now = datetime.now(timezone.utc)
    old = now - timedelta(hours=90)
    shop_ids = await seed_lobby_scope(db)

    async with db() as session:
        aircraft = Aircraft(ac_reg="9V-EPA", airline="SQ")
        session.add(aircraft)
        await session.flush()

        for user_id, access in ((2, "MANAGE"), (3, "EDIT"), (4, "EDIT")):
            session.add(
                UserShopAccess(
                    user_id=user_id,
                    shop_id=shop_ids["fabric_shop_id"],
                    access=access,
                    attendance_team_code="A",
                    granted_by=1,
                )
            )

        shift = ShiftTemplate(code="E-DAY", start_time=time(8, 0), end_time=time(17, 0))
        session.add(shift)
        await session.flush()
        for user_id in (3, 4):
            session.add(
                ShiftAssignment(
                    shop_id=shop_ids["fabric_shop_id"],
                    user_id=user_id,
                    shift_template_id=shift.id,
                    date=today,
                    team_code="A",
                )
            )

        rfo_cases = [
            ("RFO-E-001", "Not started seat track", "NOT_STARTED", 12, 0, None),
            ("RFO-E-002", "In progress flooring", "IN_PROGRESS", 18, 7, None),
            ("RFO-E-003", "Waiting material seal kit", "WAITING", 16, 9, "MATERIAL"),
            ("RFO-E-004", "Waiting Paper Works CRS", "WAITING", 10, 4, "PAPER_WORKS"),
            ("RFO-E-005", "Completed sidewall panel", "COMPLETED", 8, 8, None),
            ("RFO-E-006", "Transfer pending lavatory", "IN_PROGRESS", 14, 12, None),
        ]

        wp_ids: dict[str, int] = {}
        stream_ids: dict[str, int] = {}
        for index, (rfo_no, title, status, planned, actual, issue_category) in enumerate(rfo_cases, start=1):
            work_package = WorkPackage(
                aircraft_id=aircraft.id,
                rfo_no=rfo_no,
                title=title,
                monument=f"Monument {index}",
                start_date=today - timedelta(days=8),
                end_date=today + timedelta(days=2),
                revised_date=today + timedelta(days=4) if rfo_no == "RFO-E-004" else None,
                target_ops_return_date=today + timedelta(days=3),
                current_shop_id=shop_ids["fabric_shop_id"],
                current_owner_user_id=2,
                priority=1,
                status="ACTIVE",
            )
            session.add(work_package)
            await session.flush()
            wp_ids[rfo_no] = work_package.id

            stream = ShopStream(
                work_package_id=work_package.id,
                shop_code="FAB",
                status="ACTIVE",
            )
            session.add(stream)
            await session.flush()
            stream_ids[rfo_no] = stream.id

            worker_id = None if rfo_no == "RFO-E-001" else 3
            task = TaskItem(
                aircraft_id=aircraft.id,
                shop_id=shop_ids["fabric_shop_id"],
                work_package_id=work_package.id,
                assigned_worker_id=worker_id,
                assigned_supervisor_id=2,
                planned_mh=planned,
                task_text=title,
                created_by=1,
            )
            session.add(task)
            await session.flush()
            session.add(
                TaskSnapshot(
                    task_id=task.id,
                    meeting_date=today,
                    status=status,
                    mh_incurred_hours=actual,
                    has_issue=issue_category is not None,
                    issue_category=issue_category,
                    critical_issue=(
                        "Material issue: seal kit not arrived"
                        if issue_category == "MATERIAL"
                        else "Paper Works issue: CRS signoff missing"
                        if issue_category == "PAPER_WORKS"
                        else None
                    ),
                    issue_detail=(
                        "Material issue"
                        if issue_category == "MATERIAL"
                        else "Paper Works issue"
                        if issue_category == "PAPER_WORKS"
                        else None
                    ),
                    deadline_date=today + timedelta(days=2),
                    last_updated_by=2,
                )
            )

            checkin_at = old if rfo_no in {"RFO-E-003", "RFO-E-004"} else now
            session.add(
                RfoCheckin(
                    work_package_id=work_package.id,
                    shop_id=shop_ids["fabric_shop_id"],
                    checkin_date=checkin_at.date(),
                    checked_by=2,
                    checkin_type="ISSUE" if issue_category else "EXCEPTION",
                    status_after=status,
                    issue_category=issue_category,
                    short_note=(
                        "Material issue: seal kit not arrived"
                        if issue_category == "MATERIAL"
                        else "Paper Works issue: CRS signoff missing"
                        if issue_category == "PAPER_WORKS"
                        else status.replace("_", " ").title()
                    ),
                    source="WORKSHOP_CHECKIN",
                    created_at=checkin_at,
                )
            )
            session.add(
                RfoEvent(
                    work_package_id=work_package.id,
                    event_type="CHECKIN",
                    event_at=checkin_at,
                    actor_id=2,
                    shop_id=shop_ids["fabric_shop_id"],
                    source="PRODUCT_ACCEPTANCE",
                    title=f"{status.replace('_', ' ').title()} update",
                    detail_json='{"source":"track_e"}',
                    created_at=checkin_at,
                )
            )

            if issue_category:
                session.add(
                    RfoIssue(
                        work_package_id=work_package.id,
                        category=issue_category,
                        detail=(
                            "Material issue: seal kit not arrived"
                            if issue_category == "MATERIAL"
                            else "Paper Works issue: CRS signoff missing"
                        ),
                        severity="HIGH",
                        status="OPEN",
                        raised_by=2,
                        raised_at=checkin_at,
                    )
                )

        session.add(
            RfoTransferRequest(
                work_package_id=wp_ids["RFO-E-006"],
                from_shop_id=shop_ids["fabric_shop_id"],
                to_shop_id=shop_ids["painting_shop_id"],
                requested_by=2,
                requested_at=now - timedelta(hours=4),
                completed_at=now - timedelta(hours=4),
                work_done_summary="Ready for Painting Shop",
                receiver_note="Pending transfer acceptance",
                status="PENDING",
            )
        )
        session.add(
            OtRequest(
                user_id=3,
                submitted_by=2,
                work_package_id=wp_ids["RFO-E-003"],
                date=today,
                start_time=time(18, 0),
                end_time=time(22, 0),
                requested_minutes=240,
                reason_code="SCHEDULE_PRESSURE",
                status="ENDORSED",
            )
        )
        session.add(
            DailyAssignment(
                user_id=3,
                shop_stream_id=stream_ids["RFO-E-001"],
                date=today - timedelta(days=1),
                planned_minutes=480,
                work_package_id=wp_ids["RFO-E-001"],
                shop_id=shop_ids["fabric_shop_id"],
                assignment_status="ASSIGNED",
                assigned_by=2,
            )
        )
        session.add(
            SupervisorMemo(
                source="MANUAL_PASTE",
                sender_user_id=2,
                raw_text="9V-EPA RFO-E-003 waiting material, seal kit not arrived.",
                received_at=now,
                parsed_status="PARSED",
            )
        )
        await session.commit()

    return {
        **shop_ids,
        "aircraft_id": aircraft.id,
        "not_started_wp_id": wp_ids["RFO-E-001"],
        "waiting_wp_id": wp_ids["RFO-E-003"],
        "transfer_wp_id": wp_ids["RFO-E-006"],
    }
