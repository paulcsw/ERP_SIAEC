"""Shared product acceptance helpers for recovery contract tests."""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from html.parser import HTMLParser

from sqlalchemy import select

from app.models.ot import OtRequest
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import RfoShopVisit, RfoTransferRequest
from app.models.rfo_state import RfoCheckin, RfoEvent, RfoIssue
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot
from app.models.user_shop_access import UserShopAccess


SUPERVISOR_ID = 2
WORKER_ID = 3


class _VisibleTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._hidden_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {name: value or "" for name, value in attrs}
        classes = set(attr.get("class", "").split())
        if tag in {"script", "style", "template"} or "sr-only" in classes:
            self._hidden_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if self._hidden_depth and tag in {"script", "style", "template", "div", "span"}:
            self._hidden_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._hidden_depth:
            return
        stripped = " ".join(data.split())
        if stripped:
            self.parts.append(stripped)


def visible_text(html: str) -> str:
    parser = _VisibleTextParser()
    parser.feed(html)
    return " ".join(parser.parts)


def body_markup(html: str) -> str:
    match = re.search(r"<body[^>]*>(?P<body>.*)</body>", html, flags=re.I | re.S)
    return match.group("body") if match else html


def missing_terms(text: str, terms: tuple[str, ...] | list[str]) -> list[str]:
    return [term for term in terms if term not in text]


def extract_rfo_rows(html: str) -> list[str]:
    rows = re.findall(
        r"<a\b(?=[^>]*\bdata-rfo-row=)[\s\S]*?</a>",
        html,
        flags=re.I | re.S,
    )
    if rows:
        return rows
    return re.findall(
        r"<(?:article|div)\b(?=[^>]*\bdata-rfo-row=)[\s\S]*?</(?:article|div)>",
        html,
        flags=re.I | re.S,
    )


def extract_block_by_id(html: str, element_id: str) -> str:
    match = re.search(
        rf"<(?P<tag>[a-z0-9]+)\b(?=[^>]*\bid=[\"']{re.escape(element_id)}[\"'])[\s\S]*?</(?P=tag)>",
        html,
        flags=re.I,
    )
    return match.group(0) if match else ""


def extract_aircraft_overview_cards(html: str) -> list[str]:
    return re.findall(
        r"<article\b(?=[^>]*\bdata-aircraft-overview-card=)[\s\S]*?</article>",
        html,
        flags=re.I,
    )


async def seed_lobby_scope(db) -> dict[str, int | list[int]]:
    async with db() as session:
        cis = (
            await session.execute(select(Shop).where(Shop.code == "CIS"))
        ).scalar_one_or_none()
        if cis is None:
            cis = Shop(
                code="CIS",
                name="CIS",
                shop_level="PARENT",
                is_lobby_visible=True,
                created_by=1,
            )
            session.add(cis)
            await session.flush()
        else:
            cis.shop_level = "PARENT"
            cis.is_lobby_visible = True

        child_rows = [
            ("FABRIC", "Fabric Shop"),
            ("PAINTING", "Painting Shop"),
            ("FIBERGLASS", "Fiberglass Shop"),
            ("GALLEY_LAV", "Galley & Lavatory Shop"),
        ]
        children: list[Shop] = []
        for code, name in child_rows:
            child = (
                await session.execute(select(Shop).where(Shop.code == code))
            ).scalar_one_or_none()
            if child is None:
                child = Shop(
                    code=code,
                    name=name,
                    parent_shop_id=cis.id,
                    shop_level="WORKSHOP",
                    is_lobby_visible=False,
                    created_by=1,
                )
                session.add(child)
                await session.flush()
            else:
                child.parent_shop_id = cis.id
                child.shop_level = "WORKSHOP"
                child.is_lobby_visible = False
            children.append(child)

        for shop_id, access in ((cis.id, "VIEW"), (children[0].id, "EDIT")):
            existing_access = (
                await session.execute(
                    select(UserShopAccess).where(
                        UserShopAccess.user_id == SUPERVISOR_ID,
                        UserShopAccess.shop_id == shop_id,
                    )
                )
            ).scalar_one_or_none()
            if existing_access is None:
                session.add(
                    UserShopAccess(
                        user_id=SUPERVISOR_ID,
                        shop_id=shop_id,
                        access=access,
                        granted_by=1,
                    )
                )
            else:
                existing_access.access = access

        await session.commit()
        return {
            "cis_parent_id": cis.id,
            "parent_shop_id": cis.id,
            "fabric_shop_id": children[0].id,
            "painting_shop_id": children[1].id,
            "fiberglass_shop_id": children[2].id,
            "galley_shop_id": children[3].id,
            "child_shop_ids": [shop.id for shop in children],
        }


async def seed_product_acceptance_aircraft(db) -> dict:
    """Seed one aircraft with RFOs covering Track A visual/detail acceptance."""
    today = date.today()
    now = datetime.now(timezone.utc)
    async with db() as session:
        parent = Shop(code="PAC", name="Product Acceptance Control", shop_level="PARENT", created_by=1)
        current = Shop(code="PASM", name="PA Sheet Metal", parent=parent, created_by=1)
        receiving = Shop(code="PAEL", name="PA Electrical", parent=parent, created_by=1)
        aircraft = Aircraft(ac_reg="9V-PAC", airline="SQ")
        session.add_all([parent, current, receiving, aircraft])
        await session.flush()
        session.add_all(
            [
                UserShopAccess(user_id=SUPERVISOR_ID, shop_id=current.id, access="MANAGE", granted_by=1),
                UserShopAccess(user_id=SUPERVISOR_ID, shop_id=receiving.id, access="EDIT", granted_by=1),
            ]
        )

        async def add_work_package(
            *,
            rfo_no: str,
            monument: str,
            status: str,
            planned: float,
            actual: float,
            worker_id: int | None = WORKER_ID,
            checkin_status: str | None = None,
            checkin_days_ago: int | None = 0,
            has_issue: bool = False,
            pending_transfer: bool = False,
            revised: bool = False,
            ot_minutes: int = 0,
            priority: int = 2,
        ) -> WorkPackage:
            wp = WorkPackage(
                aircraft_id=aircraft.id,
                rfo_no=rfo_no,
                title=f"{monument} package",
                monument=monument,
                start_date=today - timedelta(days=10),
                end_date=today + timedelta(days=5),
                target_ops_return_date=today + timedelta(days=3),
                revised_date=today + timedelta(days=2) if revised else None,
                current_shop_id=current.id,
                current_owner_user_id=SUPERVISOR_ID,
                priority=priority,
                status="ACTIVE",
            )
            session.add(wp)
            await session.flush()

            session.add(
                RfoShopVisit(
                    work_package_id=wp.id,
                    shop_id=current.id,
                    owner_user_id=SUPERVISOR_ID,
                    accepted_at=now - timedelta(days=9),
                    accepted_by=SUPERVISOR_ID,
                    status="ACTIVE",
                    note=f"{rfo_no} shop accepted",
                    created_at=now - timedelta(days=9),
                    created_by=SUPERVISOR_ID,
                )
            )
            task = TaskItem(
                aircraft_id=aircraft.id,
                shop_id=current.id,
                work_package_id=wp.id,
                assigned_worker_id=worker_id,
                assigned_supervisor_id=SUPERVISOR_ID,
                task_text=f"{rfo_no} {monument} task",
                planned_mh=Decimal(str(planned)),
                created_by=1,
            )
            session.add(task)
            await session.flush()
            session.add(
                TaskSnapshot(
                    task_id=task.id,
                    meeting_date=today,
                    status=status,
                    mh_incurred_hours=Decimal(str(actual)),
                    has_issue=has_issue,
                    issue_category="MATERIAL" if has_issue else None,
                    critical_issue="Material issue blocks installation" if has_issue else None,
                    deadline_date=today + timedelta(days=2),
                    last_updated_by=SUPERVISOR_ID,
                )
            )
            if checkin_status is not None and checkin_days_ago is not None:
                checkin_at = now - timedelta(days=checkin_days_ago)
                session.add(
                    RfoCheckin(
                        work_package_id=wp.id,
                        shop_id=current.id,
                        checkin_date=checkin_at.date(),
                        checked_by=SUPERVISOR_ID,
                        checkin_type="ISSUE" if has_issue else "EXCEPTION",
                        status_after=checkin_status,
                        issue_category="MATERIAL" if has_issue else None,
                        short_note=f"{checkin_status} update for {rfo_no}",
                        source="PRODUCT_ACCEPTANCE_TEST",
                        created_at=checkin_at,
                    )
                )
            if has_issue:
                session.add(
                    RfoIssue(
                        work_package_id=wp.id,
                        category="MATERIAL",
                        detail="Material issue blocks installation",
                        severity="CRITICAL",
                        status="OPEN",
                        raised_by=SUPERVISOR_ID,
                        raised_at=now - timedelta(days=3),
                    )
                )
                session.add(
                    RfoEvent(
                        work_package_id=wp.id,
                        event_type="ISSUE",
                        event_at=now - timedelta(days=3),
                        actor_id=SUPERVISOR_ID,
                        shop_id=current.id,
                        source="PRODUCT_ACCEPTANCE_TEST",
                        title="Issue raised",
                        detail_json='{"category":"MATERIAL"}',
                    )
                )
            if pending_transfer:
                session.add(
                    RfoTransferRequest(
                        work_package_id=wp.id,
                        from_shop_id=current.id,
                        to_shop_id=receiving.id,
                        requested_by=SUPERVISOR_ID,
                        requested_at=now - timedelta(days=1),
                        completed_at=now - timedelta(days=1),
                        work_done_summary="Transfer requested for continuation",
                        receiver_note="Accept when ready",
                        status="PENDING",
                    )
                )
            if ot_minutes:
                session.add(
                    OtRequest(
                        user_id=WORKER_ID,
                        submitted_by=SUPERVISOR_ID,
                        work_package_id=wp.id,
                        date=today,
                        start_time=time(18, 0),
                        end_time=time(21, 0),
                        requested_minutes=ot_minutes,
                        reason_code="SCHEDULE_PRESSURE",
                        status="ENDORSED",
                    )
                )
            session.add(
                RfoEvent(
                    work_package_id=wp.id,
                    event_type="CHECKIN",
                    event_at=now - timedelta(days=checkin_days_ago or 0),
                    actor_id=SUPERVISOR_ID,
                    shop_id=current.id,
                    source="PRODUCT_ACCEPTANCE_TEST",
                    title=f"{rfo_no} last confirmed",
                    detail_json='{"event":"last confirmed"}',
                )
            )
            return wp

        waiting = await add_work_package(
            rfo_no="RFO-E-001",
            monument="Galley",
            status="WAITING",
            planned=12,
            actual=9,
            checkin_status="WAITING",
            checkin_days_ago=4,
            has_issue=True,
            pending_transfer=True,
            revised=True,
            ot_minutes=180,
            priority=1,
        )
        await add_work_package(
            rfo_no="RFO-E-002",
            monument="Seat Track",
            status="IN_PROGRESS",
            planned=8,
            actual=5,
            checkin_status="IN_PROGRESS",
            checkin_days_ago=0,
            ot_minutes=60,
        )
        await add_work_package(
            rfo_no="RFO-E-003",
            monument="Lavatory",
            status="NOT_STARTED",
            planned=4,
            actual=0,
            worker_id=None,
            checkin_status=None,
            checkin_days_ago=None,
        )
        await add_work_package(
            rfo_no="RFO-E-004",
            monument="Crew Rest",
            status="COMPLETED",
            planned=6,
            actual=6,
            checkin_status="COMPLETED",
            checkin_days_ago=0,
        )
        await add_work_package(
            rfo_no="RFO-E-005",
            monument="Cargo Lining",
            status="WAITING",
            planned=5,
            actual=2,
            checkin_status="WAITING",
            checkin_days_ago=0,
            has_issue=True,
        )
        await session.commit()
        return {
            "aircraft_id": aircraft.id,
            "ac_reg": aircraft.ac_reg,
            "waiting_wp_id": waiting.id,
            "current_shop_id": current.id,
            "receiving_shop_id": receiving.id,
            "expected_planned_mh": 35.0,
            "expected_actual_mh": 22.0,
            "expected_mh_variance": -13.0,
            "expected_ot_hours": 4.0,
        }


async def seed_multi_aircraft_overview(db) -> dict:
    """Seed high, medium, and normal aircraft for A3 overview acceptance."""
    today = date.today()
    now = datetime.now(timezone.utc)
    async with db() as session:
        parent = Shop(code="A3C", name="A3 Control", shop_level="PARENT", created_by=1)
        current = Shop(code="A3SM", name="A3 Sheet Metal", parent=parent, created_by=1)
        receiving = Shop(code="A3EL", name="A3 Electrical", parent=parent, created_by=1)
        high = Aircraft(ac_reg="9V-A3H", airline="SQ")
        medium = Aircraft(ac_reg="9V-A3M", airline="TR")
        normal = Aircraft(ac_reg="9V-A3N", airline="3RD")
        session.add_all([parent, current, receiving, high, medium, normal])
        await session.flush()
        session.add_all(
            [
                UserShopAccess(user_id=SUPERVISOR_ID, shop_id=current.id, access="MANAGE", granted_by=1),
                UserShopAccess(user_id=SUPERVISOR_ID, shop_id=receiving.id, access="EDIT", granted_by=1),
            ]
        )

        async def add_wp(
            aircraft: Aircraft,
            *,
            rfo_no: str,
            monument: str,
            status: str,
            planned: float,
            actual: float,
            days_out: int,
            worker_id: int | None = WORKER_ID,
            checkin_status: str | None = "IN_PROGRESS",
            checkin_days_ago: int | None = 0,
            has_issue: bool = False,
            pending_transfer: bool = False,
            revised: bool = False,
            ot_minutes: int = 0,
            priority: int = 2,
        ) -> WorkPackage:
            wp = WorkPackage(
                aircraft_id=aircraft.id,
                rfo_no=rfo_no,
                title=f"{monument} package",
                monument=monument,
                start_date=today - timedelta(days=8),
                end_date=today + timedelta(days=days_out + 2),
                target_ops_return_date=today + timedelta(days=days_out),
                revised_date=today + timedelta(days=days_out - 1) if revised else None,
                current_shop_id=current.id,
                current_owner_user_id=SUPERVISOR_ID,
                priority=priority,
                status="ACTIVE",
            )
            session.add(wp)
            await session.flush()
            session.add(
                RfoShopVisit(
                    work_package_id=wp.id,
                    shop_id=current.id,
                    owner_user_id=SUPERVISOR_ID,
                    accepted_at=now - timedelta(days=7),
                    accepted_by=SUPERVISOR_ID,
                    status="ACTIVE",
                    note=f"{rfo_no} shop accepted",
                    created_at=now - timedelta(days=7),
                    created_by=SUPERVISOR_ID,
                )
            )
            task = TaskItem(
                aircraft_id=aircraft.id,
                shop_id=current.id,
                work_package_id=wp.id,
                assigned_worker_id=worker_id,
                assigned_supervisor_id=SUPERVISOR_ID,
                task_text=f"{rfo_no} {monument} task",
                planned_mh=Decimal(str(planned)),
                created_by=1,
            )
            session.add(task)
            await session.flush()
            session.add(
                TaskSnapshot(
                    task_id=task.id,
                    meeting_date=today,
                    status=status,
                    mh_incurred_hours=Decimal(str(actual)),
                    has_issue=has_issue,
                    issue_category="MATERIAL" if has_issue else None,
                    critical_issue="Material issue blocks installation" if has_issue else None,
                    deadline_date=today + timedelta(days=days_out),
                    last_updated_by=SUPERVISOR_ID,
                )
            )
            if checkin_status is not None and checkin_days_ago is not None:
                checkin_at = now - timedelta(days=checkin_days_ago)
                session.add(
                    RfoCheckin(
                        work_package_id=wp.id,
                        shop_id=current.id,
                        checkin_date=checkin_at.date(),
                        checked_by=SUPERVISOR_ID,
                        checkin_type="ISSUE" if has_issue else "EXCEPTION",
                        status_after=checkin_status,
                        issue_category="MATERIAL" if has_issue else None,
                        short_note=f"{checkin_status} update for {rfo_no}",
                        source="A3_ACCEPTANCE_TEST",
                        created_at=checkin_at,
                    )
                )
            if has_issue:
                session.add(
                    RfoIssue(
                        work_package_id=wp.id,
                        category="MATERIAL",
                        detail="Material issue blocks installation",
                        severity="CRITICAL",
                        status="OPEN",
                        raised_by=SUPERVISOR_ID,
                        raised_at=now - timedelta(days=2),
                    )
                )
            if pending_transfer:
                session.add(
                    RfoTransferRequest(
                        work_package_id=wp.id,
                        from_shop_id=current.id,
                        to_shop_id=receiving.id,
                        requested_by=SUPERVISOR_ID,
                        requested_at=now - timedelta(days=1),
                        completed_at=now - timedelta(days=1),
                        work_done_summary="Transfer requested for continuation",
                        receiver_note="Accept when ready",
                        status="PENDING",
                    )
                )
            if ot_minutes:
                session.add(
                    OtRequest(
                        user_id=WORKER_ID,
                        submitted_by=SUPERVISOR_ID,
                        work_package_id=wp.id,
                        date=today,
                        start_time=time(18, 0),
                        end_time=time(21, 0),
                        requested_minutes=ot_minutes,
                        reason_code="SCHEDULE_PRESSURE",
                        status="ENDORSED",
                    )
                )
            session.add(
                RfoEvent(
                    work_package_id=wp.id,
                    event_type="CHECKIN",
                    event_at=now - timedelta(days=checkin_days_ago or 0),
                    actor_id=SUPERVISOR_ID,
                    shop_id=current.id,
                    source="A3_ACCEPTANCE_TEST",
                    title=f"{rfo_no} last confirmed",
                    detail_json='{"event":"last confirmed"}',
                )
            )
            return wp

        high_wp = await add_wp(
            high,
            rfo_no="RFO-A3-H1",
            monument="Galley",
            status="WAITING",
            planned=14,
            actual=10,
            days_out=2,
            checkin_status="WAITING",
            checkin_days_ago=4,
            has_issue=True,
            pending_transfer=True,
            revised=True,
            ot_minutes=180,
            priority=1,
        )
        await add_wp(high, rfo_no="RFO-A3-H2", monument="Lavatory", status="WAITING", planned=8, actual=3, days_out=3, has_issue=True)
        medium_wp = await add_wp(
            medium,
            rfo_no="RFO-A3-M1",
            monument="Seat Track",
            status="IN_PROGRESS",
            planned=10,
            actual=6,
            days_out=5,
            revised=True,
            ot_minutes=60,
        )
        await add_wp(medium, rfo_no="RFO-A3-M2", monument="Cargo Lining", status="NOT_STARTED", planned=5, actual=0, days_out=6, worker_id=None, checkin_status=None, checkin_days_ago=None)
        normal_wp = await add_wp(normal, rfo_no="RFO-A3-N1", monument="Crew Rest", status="COMPLETED", planned=6, actual=6, days_out=8, checkin_status="COMPLETED")
        await add_wp(normal, rfo_no="RFO-A3-N2", monument="Bulkhead", status="IN_PROGRESS", planned=5, actual=2, days_out=9)
        await session.commit()
        return {
            "high_aircraft_id": high.id,
            "medium_aircraft_id": medium.id,
            "normal_aircraft_id": normal.id,
            "high_ac_reg": high.ac_reg,
            "medium_ac_reg": medium.ac_reg,
            "normal_ac_reg": normal.ac_reg,
            "high_rfo_id": high_wp.id,
            "medium_rfo_id": medium_wp.id,
            "normal_rfo_id": normal_wp.id,
        }
