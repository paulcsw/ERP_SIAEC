"""Shared fixtures and assertions for product acceptance contracts."""

from __future__ import annotations

import re
from datetime import date, timedelta
from html import unescape

from sqlalchemy import select

from app.models.reference import Aircraft, WorkPackage
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot
from app.models.user_shop_access import UserShopAccess


def body_markup(html: str) -> str:
    match = re.search(r"<body[^>]*>(?P<body>.*)</body>", html, flags=re.I | re.S)
    return match.group("body") if match else html


def visible_text(html: str) -> str:
    text = re.sub(r"<script\b[^>]*>.*?</script>", " ", html, flags=re.I | re.S)
    text = re.sub(r"<style\b[^>]*>.*?</style>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return unescape(re.sub(r"\s+", " ", text).strip())


def missing_terms(text: str, terms: tuple[str, ...]) -> list[str]:
    return [term for term in terms if term not in text]


def extract_block_by_id(html: str, element_id: str) -> str:
    marker = f'id="{element_id}"'
    start = html.find(marker)
    if start < 0:
        return ""
    tag_start = html.rfind("<", 0, start)
    if tag_start < 0:
        return ""
    next_section = html.find("\n    <section", start + len(marker))
    next_article = html.find("\n      <article", start + len(marker))
    end_candidates = [idx for idx in (next_section, next_article) if idx > start]
    end = min(end_candidates) if end_candidates else len(html)
    return html[tag_start:end]


def extract_rfo_rows(html: str) -> list[str]:
    rows = re.findall(
        r'<a\b[^>]*data-rfo-row="[^"]+"[^>]*>.*?</a>',
        html,
        flags=re.I | re.S,
    )
    if rows:
        return rows
    return re.findall(
        r'<[^>]+\bdata-rfo-card="[^"]+"[^>]*>.*?</[^>]+>',
        html,
        flags=re.I | re.S,
    )


async def seed_lobby_scope(db) -> dict[str, int]:
    async with db() as session:
        existing = (
            await session.execute(select(Shop).where(Shop.code == "CIS"))
        ).scalar_one_or_none()
        if existing is not None:
            return {"cis_parent_id": existing.id}

        cis = Shop(
            code="CIS",
            name="CIS",
            shop_level="PARENT",
            is_lobby_visible=True,
            created_by=1,
        )
        session.add(cis)
        await session.flush()

        child_rows = [
            ("FABRIC", "Fabric Shop"),
            ("PAINTING", "Painting Shop"),
            ("FIBERGLASS", "Fiberglass Shop"),
            ("GALLEY_LAV", "Galley & Lavatory Shop"),
        ]
        children = [
            Shop(
                code=code,
                name=name,
                parent_shop_id=cis.id,
                shop_level="WORKSHOP",
                is_lobby_visible=False,
                created_by=1,
            )
            for code, name in child_rows
        ]
        session.add_all(children)
        await session.flush()
        session.add(
            UserShopAccess(
                user_id=2,
                shop_id=children[0].id,
                access="EDIT",
                granted_by=1,
            )
        )
        await session.commit()
        return {
            "cis_parent_id": cis.id,
            "fabric_shop_id": children[0].id,
            "painting_shop_id": children[1].id,
            "fiberglass_shop_id": children[2].id,
            "galley_shop_id": children[3].id,
        }


async def seed_product_acceptance_aircraft(db) -> dict[str, int]:
    ids = await seed_lobby_scope(db)
    async with db() as session:
        cis = (
            await session.execute(select(Shop).where(Shop.id == ids["cis_parent_id"]))
        ).scalar_one()
        fabric = (
            await session.execute(select(Shop).where(Shop.id == ids["fabric_shop_id"]))
        ).scalar_one()
        aircraft = Aircraft(ac_reg="9V-REC", airline="SQ")
        session.add(aircraft)
        await session.flush()

        today = date.today()
        packages = []
        for idx, status in enumerate(("WAITING", "IN_PROGRESS", "NOT_STARTED"), start=1):
            wp = WorkPackage(
                aircraft_id=aircraft.id,
                rfo_no=f"RFO-E-00{idx}",
                title=f"Recovery acceptance RFO {idx}",
                monument="Galley",
                current_shop_id=fabric.id,
                status="ACTIVE",
                target_ops_return_date=today + timedelta(days=3 + idx),
            )
            session.add(wp)
            await session.flush()
            task = TaskItem(
                aircraft_id=aircraft.id,
                work_package_id=wp.id,
                shop_id=fabric.id,
                task_text=f"Recovery acceptance task {idx}",
                planned_mh=10,
                created_by=1,
            )
            session.add(task)
            await session.flush()
            session.add(
                TaskSnapshot(
                    task_id=task.id,
                    meeting_date=today,
                    status=status,
                    has_issue=idx == 1,
                    issue_category="MATERIAL" if idx == 1 else None,
                    issue_detail="Material issue blocks completion" if idx == 1 else None,
                    deadline_date=today + timedelta(days=idx),
                    mh_incurred_hours=idx * 4,
                    last_updated_by=1,
                )
            )
            packages.append(wp)

        session.add(
            UserShopAccess(
                user_id=3,
                shop_id=fabric.id,
                access="VIEW",
                granted_by=1,
            )
        )
        await session.commit()
        return {
            **ids,
            "aircraft_id": aircraft.id,
            "waiting_wp_id": packages[0].id,
            "active_wp_id": packages[1].id,
            "parent_shop_id": cis.id,
        }
