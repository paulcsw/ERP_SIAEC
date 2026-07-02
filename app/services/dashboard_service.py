"""Dashboard query services for ERP v2 Aircraft -> RFO views."""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import RfoTransferRequest
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot
from app.models.user import User
from app.models.user_shop_access import UserShopAccess
from app.services.shop_access_service import enforce_shop_access


def effective_deadline(work_package: WorkPackage) -> date | None:
    return (
        work_package.revised_date
        or work_package.target_ops_return_date
        or work_package.end_date
    )


async def _actor_shop_scope(db: AsyncSession, actor: dict) -> set[int] | None:
    if "ADMIN" in actor.get("roles", []):
        return None
    rows = (
        await db.execute(
            select(UserShopAccess.shop_id).where(UserShopAccess.user_id == actor["user_id"])
        )
    ).scalars().all()
    return set(rows)


async def get_aircraft_rfo_tree(
    db: AsyncSession,
    actor: dict,
    shop_id: int | None = None,
    aircraft_id: int | None = None,
    status: str | None = None,
) -> list[dict]:
    """Return an Aircraft -> RFO tree filtered by actor scope."""
    if shop_id is not None:
        await enforce_shop_access(db, actor, shop_id, "VIEW")

    q = (
        select(WorkPackage, Aircraft, Shop, User)
        .join(Aircraft, Aircraft.id == WorkPackage.aircraft_id)
        .outerjoin(Shop, Shop.id == WorkPackage.current_shop_id)
        .outerjoin(User, User.id == WorkPackage.current_owner_user_id)
    )
    if aircraft_id is not None:
        q = q.where(WorkPackage.aircraft_id == aircraft_id)
    if status is not None:
        q = q.where(WorkPackage.status == status)
    rows = (await db.execute(q.order_by(Aircraft.ac_reg, WorkPackage.id))).all()

    work_package_ids = [wp.id for wp, _aircraft, _shop, _owner in rows]
    task_rows = await _load_tasks(db, work_package_ids)
    tasks_by_wp: dict[int, list[TaskItem]] = defaultdict(list)
    for task in task_rows:
        if task.work_package_id is not None:
            tasks_by_wp[task.work_package_id].append(task)

    actor_scope = await _actor_shop_scope(db, actor)
    if shop_id is not None:
        actor_scope = {shop_id}

    latest_by_wp = await _load_latest_snapshot_rollups(db, tasks_by_wp)
    pending_transfer_ids = await _load_pending_transfer_wp_ids(db, work_package_ids)

    tree_by_aircraft: dict[int, dict] = {}
    for work_package, aircraft, current_shop, owner in rows:
        if not _is_work_package_visible(work_package, tasks_by_wp, actor_scope):
            continue

        aircraft_node = tree_by_aircraft.setdefault(
            aircraft.id,
            {
                "aircraft_id": aircraft.id,
                "ac_reg": aircraft.ac_reg,
                "airline": aircraft.airline,
                "rfos": [],
            },
        )
        snapshot_rollup = latest_by_wp.get(work_package.id, {})
        deadline = effective_deadline(work_package)
        aircraft_node["rfos"].append(
            {
                "work_package_id": work_package.id,
                "rfo_no": work_package.rfo_no,
                "title": work_package.title,
                "monument": work_package.monument,
                "status": work_package.status,
                "current_shop": (
                    {
                        "id": current_shop.id,
                        "code": current_shop.code,
                        "name": current_shop.name,
                    }
                    if current_shop
                    else None
                ),
                "owner": (
                    {
                        "id": owner.id,
                        "employee_no": owner.employee_no,
                        "name": owner.name,
                    }
                    if owner
                    else None
                ),
                "start_date": work_package.start_date,
                "end_date": work_package.end_date,
                "revised_date": work_package.revised_date,
                "target_ops_return_date": work_package.target_ops_return_date,
                "effective_deadline": deadline,
                "latest_snapshot_status": snapshot_rollup.get("status"),
                "mh_incurred_hours": snapshot_rollup.get("mh_incurred_hours", Decimal("0")),
                "issue_category": snapshot_rollup.get("issue_category"),
                "issue_detail": snapshot_rollup.get("issue_detail"),
                "has_issue": snapshot_rollup.get("has_issue", False),
                "transfer_pending": work_package.id in pending_transfer_ids,
            }
        )

    result = list(tree_by_aircraft.values())
    for aircraft_node in result:
        aircraft_node["rfo_count"] = len(aircraft_node["rfos"])
    return result


async def _load_tasks(
    db: AsyncSession,
    work_package_ids: list[int],
) -> list[TaskItem]:
    if not work_package_ids:
        return []
    return (
        await db.execute(
            select(TaskItem).where(
                TaskItem.work_package_id.in_(work_package_ids),
                TaskItem.is_active == True,  # noqa: E712
            )
        )
    ).scalars().all()


def _is_work_package_visible(
    work_package: WorkPackage,
    tasks_by_wp: dict[int, list[TaskItem]],
    actor_scope: set[int] | None,
) -> bool:
    if actor_scope is None:
        return True
    if work_package.current_shop_id in actor_scope:
        return True
    return any(task.shop_id in actor_scope for task in tasks_by_wp.get(work_package.id, []))


async def _load_latest_snapshot_rollups(
    db: AsyncSession,
    tasks_by_wp: dict[int, list[TaskItem]],
) -> dict[int, dict]:
    task_to_wp = {
        task.id: wp_id
        for wp_id, tasks in tasks_by_wp.items()
        for task in tasks
    }
    if not task_to_wp:
        return {}

    snapshots = (
        await db.execute(
            select(TaskSnapshot)
            .where(
                TaskSnapshot.task_id.in_(task_to_wp.keys()),
                TaskSnapshot.is_deleted == False,  # noqa: E712
            )
            .order_by(TaskSnapshot.meeting_date.desc(), TaskSnapshot.id.desc())
        )
    ).scalars().all()

    latest_by_task: dict[int, TaskSnapshot] = {}
    for snapshot in snapshots:
        latest_by_task.setdefault(snapshot.task_id, snapshot)

    rollups: dict[int, dict] = {}
    for task_id, snapshot in latest_by_task.items():
        wp_id = task_to_wp[task_id]
        current = rollups.setdefault(
            wp_id,
            {
                "mh_incurred_hours": Decimal("0"),
                "has_issue": False,
                "status": None,
                "issue_category": None,
                "issue_detail": None,
                "_latest_key": None,
            },
        )
        current["mh_incurred_hours"] += snapshot.mh_incurred_hours or Decimal("0")
        if snapshot.has_issue:
            current["has_issue"] = True
            current["issue_category"] = snapshot.issue_category
            current["issue_detail"] = snapshot.issue_detail or snapshot.critical_issue
        latest_key = (snapshot.meeting_date, snapshot.id)
        if current["_latest_key"] is None or latest_key > current["_latest_key"]:
            current["_latest_key"] = latest_key
            current["status"] = snapshot.status
            if not current.get("issue_category"):
                current["issue_category"] = snapshot.issue_category
                current["issue_detail"] = snapshot.issue_detail or snapshot.critical_issue

    for value in rollups.values():
        value.pop("_latest_key", None)
    return rollups


async def _load_pending_transfer_wp_ids(
    db: AsyncSession,
    work_package_ids: list[int],
) -> set[int]:
    if not work_package_ids:
        return set()
    rows = (
        await db.execute(
            select(RfoTransferRequest.work_package_id).where(
                RfoTransferRequest.work_package_id.in_(work_package_ids),
                RfoTransferRequest.status == "PENDING",
            )
        )
    ).scalars().all()
    return set(rows)
