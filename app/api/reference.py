"""Reference Data CRUD + CSV Import (§8.6) — Aircraft, Work Packages, Shop Streams."""
import csv
import io
from datetime import date

from fastapi import APIRouter, Depends, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, require_role
from app.models.reference import Aircraft, ShopStream, WorkPackage
from app.models.shop import Shop
from app.models.user import User
from app.schemas.common import APIError, PaginatedResponse, pagination_params
from app.schemas.reference import (
    AircraftCreate,
    AircraftResponse,
    AircraftUpdate,
    ShopStreamCreate,
    ShopStreamResponse,
    ShopStreamUpdate,
    WorkPackageCreate,
    WorkPackageResponse,
    WorkPackageUpdate,
)
from app.services.audit_service import write_audit
from app.services.period_service import ensure_period_editable

router = APIRouter(prefix="/api", tags=["reference"])

VALID_STATUSES = {"ACTIVE", "COMPLETED", "ON_HOLD", "CANCELLED"}


def _validate_status(status: str) -> None:
    if status not in VALID_STATUSES:
        raise APIError(
            422,
            f"Invalid status '{status}'. Must be one of: {', '.join(sorted(VALID_STATUSES))}",
            "VALIDATION_ERROR",
            field="status",
        )


def _provided_fields(body) -> set[str]:
    if hasattr(body, "model_fields_set"):
        return set(body.model_fields_set)
    return set(getattr(body, "__fields_set__", set()))


async def _validate_shop_id(db: AsyncSession, shop_id: int | None) -> None:
    if shop_id is None:
        return
    exists = (
        await db.execute(select(Shop.id).where(Shop.id == shop_id))
    ).scalar_one_or_none()
    if exists is None:
        raise APIError(
            422,
            f"current_shop_id {shop_id} not found",
            "VALIDATION_ERROR",
            field="current_shop_id",
        )


async def _validate_owner_user_id(db: AsyncSession, user_id: int | None) -> None:
    if user_id is None:
        return
    exists = (
        await db.execute(select(User.id).where(User.id == user_id))
    ).scalar_one_or_none()
    if exists is None:
        raise APIError(
            422,
            f"current_owner_user_id {user_id} not found",
            "VALIDATION_ERROR",
            field="current_owner_user_id",
        )


def _work_package_period_date(
    work_package: WorkPackage | WorkPackageCreate | WorkPackageUpdate,
) -> date:
    return (
        work_package.revised_date
        or work_package.target_ops_return_date
        or work_package.end_date
        or work_package.start_date
        or date.today()
    )


def _work_package_period_date_after_update(
    work_package: WorkPackage,
    body: WorkPackageUpdate,
    provided_fields: set[str],
) -> date:
    revised_date = (
        body.revised_date
        if "revised_date" in provided_fields
        else work_package.revised_date
    )
    target_ops_return_date = (
        body.target_ops_return_date
        if "target_ops_return_date" in provided_fields
        else work_package.target_ops_return_date
    )
    end_date = (
        body.end_date
        if "end_date" in provided_fields
        else work_package.end_date
    )
    start_date = (
        body.start_date
        if "start_date" in provided_fields
        else work_package.start_date
    )
    return revised_date or target_ops_return_date or end_date or start_date or date.today()


async def _ensure_work_package_period_editable(
    db: AsyncSession,
    current_user: dict,
    target_date: date,
    action: str,
    correction_reason: str | None,
) -> None:
    await ensure_period_editable(
        db,
        target_date,
        current_user,
        action,
        correction_reason,
    )


# ═══════════════════════════════════════════════════════════════════
# Aircraft
# ═══════════════════════════════════════════════════════════════════

@router.get("/aircraft", response_model=PaginatedResponse[AircraftResponse])
async def list_aircraft(
    paging: dict = Depends(pagination_params),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    total = (
        await db.execute(select(func.count()).select_from(Aircraft))
    ).scalar()
    rows = (
        await db.execute(
            select(Aircraft).order_by(Aircraft.id)
            .offset(paging["offset"]).limit(paging["per_page"])
        )
    ).scalars().all()
    return {
        "items": [AircraftResponse.model_validate(r, from_attributes=True) for r in rows],
        "total": total,
        "page": paging["page"],
        "per_page": paging["per_page"],
    }


@router.post("/aircraft", response_model=AircraftResponse, status_code=201)
async def create_aircraft(
    body: AircraftCreate,
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    _validate_status(body.status)

    dup = (
        await db.execute(select(Aircraft).where(Aircraft.ac_reg == body.ac_reg))
    ).scalar_one_or_none()
    if dup:
        raise APIError(422, f"ac_reg '{body.ac_reg}' already exists", "VALIDATION_ERROR", field="ac_reg")

    obj = Aircraft(ac_reg=body.ac_reg, airline=body.airline, status=body.status)
    db.add(obj)
    await db.flush()

    await write_audit(
        db, actor_id=current_user["user_id"],
        entity_type="aircraft", entity_id=obj.id, action="CREATE",
        after=AircraftResponse.model_validate(obj, from_attributes=True).model_dump(mode="json"),
    )
    await db.commit()
    await db.refresh(obj)
    return AircraftResponse.model_validate(obj, from_attributes=True)


@router.patch("/aircraft/{aircraft_id}", response_model=AircraftResponse)
async def update_aircraft(
    aircraft_id: int,
    body: AircraftUpdate,
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    obj = (
        await db.execute(select(Aircraft).where(Aircraft.id == aircraft_id))
    ).scalar_one_or_none()
    if not obj:
        raise APIError(404, "Aircraft not found", "NOT_FOUND")

    before = AircraftResponse.model_validate(obj, from_attributes=True).model_dump(mode="json")
    provided_fields = _provided_fields(body)

    if "airline" in provided_fields:
        obj.airline = body.airline
    if body.status is not None:
        _validate_status(body.status)
        obj.status = body.status

    await db.flush()
    await write_audit(
        db, actor_id=current_user["user_id"],
        entity_type="aircraft", entity_id=obj.id, action="UPDATE",
        before=before,
        after=AircraftResponse.model_validate(obj, from_attributes=True).model_dump(mode="json"),
    )
    await db.commit()
    return AircraftResponse.model_validate(obj, from_attributes=True)


# ═══════════════════════════════════════════════════════════════════
# Work Packages
# ═══════════════════════════════════════════════════════════════════

@router.get("/work-packages", response_model=PaginatedResponse[WorkPackageResponse])
async def list_work_packages(
    paging: dict = Depends(pagination_params),
    aircraft_id: int | None = Query(None),
    rfo_no: str | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    q = select(WorkPackage)
    cq = select(func.count()).select_from(WorkPackage)

    if aircraft_id is not None:
        q = q.where(WorkPackage.aircraft_id == aircraft_id)
        cq = cq.where(WorkPackage.aircraft_id == aircraft_id)
    if rfo_no is not None:
        q = q.where(WorkPackage.rfo_no == rfo_no)
        cq = cq.where(WorkPackage.rfo_no == rfo_no)

    total = (await db.execute(cq)).scalar()
    rows = (
        await db.execute(
            q.order_by(WorkPackage.id)
            .offset(paging["offset"]).limit(paging["per_page"])
        )
    ).scalars().all()
    return {
        "items": [WorkPackageResponse.model_validate(r, from_attributes=True) for r in rows],
        "total": total,
        "page": paging["page"],
        "per_page": paging["per_page"],
    }


@router.post("/work-packages", response_model=WorkPackageResponse, status_code=201)
async def create_work_package(
    body: WorkPackageCreate,
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    await _ensure_work_package_period_editable(
        db,
        current_user,
        _work_package_period_date(body),
        "Work package create",
        body.correction_reason,
    )

    # Validate aircraft FK
    ac = (
        await db.execute(select(Aircraft).where(Aircraft.id == body.aircraft_id))
    ).scalar_one_or_none()
    if not ac:
        raise APIError(422, f"aircraft_id {body.aircraft_id} not found", "VALIDATION_ERROR", field="aircraft_id")

    # Duplicate rfo_no check (only when non-null)
    if body.rfo_no:
        dup = (
            await db.execute(select(WorkPackage).where(WorkPackage.rfo_no == body.rfo_no))
        ).scalar_one_or_none()
        if dup:
            raise APIError(422, f"rfo_no '{body.rfo_no}' already exists", "VALIDATION_ERROR", field="rfo_no")
    _validate_status(body.status)
    await _validate_shop_id(db, body.current_shop_id)
    await _validate_owner_user_id(db, body.current_owner_user_id)

    obj = WorkPackage(
        aircraft_id=body.aircraft_id,
        rfo_no=body.rfo_no,
        title=body.title,
        monument=body.monument,
        start_date=body.start_date,
        end_date=body.end_date,
        revised_date=body.revised_date,
        target_ops_return_date=body.target_ops_return_date,
        current_shop_id=body.current_shop_id,
        current_owner_user_id=body.current_owner_user_id,
        priority=body.priority,
        status=body.status,
    )
    db.add(obj)
    await db.flush()

    await write_audit(
        db, actor_id=current_user["user_id"],
        entity_type="work_package", entity_id=obj.id, action="CREATE",
        after=WorkPackageResponse.model_validate(obj, from_attributes=True).model_dump(mode="json"),
    )
    await db.commit()
    await db.refresh(obj)
    return WorkPackageResponse.model_validate(obj, from_attributes=True)


@router.patch("/work-packages/{wp_id}", response_model=WorkPackageResponse)
async def update_work_package(
    wp_id: int,
    body: WorkPackageUpdate,
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    obj = (
        await db.execute(select(WorkPackage).where(WorkPackage.id == wp_id))
    ).scalar_one_or_none()
    if not obj:
        raise APIError(404, "Work package not found", "NOT_FOUND")

    before = WorkPackageResponse.model_validate(obj, from_attributes=True).model_dump(mode="json")
    provided_fields = _provided_fields(body)
    dates_to_lock = {
        _work_package_period_date(obj),
        _work_package_period_date_after_update(obj, body, provided_fields),
    }
    for target_date in dates_to_lock:
        await _ensure_work_package_period_editable(
            db,
            current_user,
            target_date,
            "Work package update",
            body.correction_reason,
        )

    if "rfo_no" in provided_fields:
        if body.rfo_no is not None:
            dup = (
                await db.execute(
                    select(WorkPackage).where(WorkPackage.rfo_no == body.rfo_no, WorkPackage.id != wp_id)
                )
            ).scalar_one_or_none()
            if dup:
                raise APIError(422, f"rfo_no '{body.rfo_no}' already exists", "VALIDATION_ERROR", field="rfo_no")
        obj.rfo_no = body.rfo_no
    if body.title is not None:
        obj.title = body.title
    if "monument" in provided_fields:
        obj.monument = body.monument
    if "start_date" in provided_fields:
        obj.start_date = body.start_date
    if "end_date" in provided_fields:
        obj.end_date = body.end_date
    if "revised_date" in provided_fields:
        obj.revised_date = body.revised_date
    if "target_ops_return_date" in provided_fields:
        obj.target_ops_return_date = body.target_ops_return_date
    if "current_shop_id" in provided_fields:
        await _validate_shop_id(db, body.current_shop_id)
        obj.current_shop_id = body.current_shop_id
    if "current_owner_user_id" in provided_fields:
        await _validate_owner_user_id(db, body.current_owner_user_id)
        obj.current_owner_user_id = body.current_owner_user_id
    if body.priority is not None:
        obj.priority = body.priority
    if body.status is not None:
        _validate_status(body.status)
        obj.status = body.status

    await db.flush()
    after = WorkPackageResponse.model_validate(obj, from_attributes=True).model_dump(mode="json")
    if body.correction_reason and body.correction_reason.strip():
        after["correction_reason"] = body.correction_reason.strip()

    await write_audit(
        db, actor_id=current_user["user_id"],
        entity_type="work_package", entity_id=obj.id, action="UPDATE",
        before=before,
        after=after,
    )
    await db.commit()
    return WorkPackageResponse.model_validate(obj, from_attributes=True)


# ═══════════════════════════════════════════════════════════════════
# Shop Streams
# ═══════════════════════════════════════════════════════════════════

@router.get("/shop-streams", response_model=PaginatedResponse[ShopStreamResponse])
async def list_shop_streams(
    paging: dict = Depends(pagination_params),
    work_package_id: int | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    q = select(ShopStream)
    cq = select(func.count()).select_from(ShopStream)

    if work_package_id is not None:
        q = q.where(ShopStream.work_package_id == work_package_id)
        cq = cq.where(ShopStream.work_package_id == work_package_id)

    total = (await db.execute(cq)).scalar()
    rows = (
        await db.execute(
            q.order_by(ShopStream.id)
            .offset(paging["offset"]).limit(paging["per_page"])
        )
    ).scalars().all()
    return {
        "items": [ShopStreamResponse.model_validate(r, from_attributes=True) for r in rows],
        "total": total,
        "page": paging["page"],
        "per_page": paging["per_page"],
    }


@router.post("/shop-streams", response_model=ShopStreamResponse, status_code=201)
async def create_shop_stream(
    body: ShopStreamCreate,
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    _validate_status(body.status)

    # Validate WP FK
    wp = (
        await db.execute(select(WorkPackage).where(WorkPackage.id == body.work_package_id))
    ).scalar_one_or_none()
    if not wp:
        raise APIError(422, f"work_package_id {body.work_package_id} not found", "VALIDATION_ERROR", field="work_package_id")
    await _ensure_work_package_period_editable(
        db,
        current_user,
        _work_package_period_date(wp),
        "Shop stream create",
        body.correction_reason,
    )

    # Duplicate (work_package_id, shop_code) check
    dup = (
        await db.execute(
            select(ShopStream).where(
                ShopStream.work_package_id == body.work_package_id,
                ShopStream.shop_code == body.shop_code,
            )
        )
    ).scalar_one_or_none()
    if dup:
        raise APIError(
            422,
            f"shop_code '{body.shop_code}' already exists for this work package",
            "VALIDATION_ERROR",
            field="shop_code",
        )

    obj = ShopStream(
        work_package_id=body.work_package_id,
        shop_code=body.shop_code,
        status=body.status,
    )
    db.add(obj)
    await db.flush()

    await write_audit(
        db, actor_id=current_user["user_id"],
        entity_type="shop_stream", entity_id=obj.id, action="CREATE",
        after=ShopStreamResponse.model_validate(obj, from_attributes=True).model_dump(mode="json"),
    )
    await db.commit()
    await db.refresh(obj)
    return ShopStreamResponse.model_validate(obj, from_attributes=True)


@router.patch("/shop-streams/{ss_id}", response_model=ShopStreamResponse)
async def update_shop_stream(
    ss_id: int,
    body: ShopStreamUpdate,
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    obj = (
        await db.execute(select(ShopStream).where(ShopStream.id == ss_id))
    ).scalar_one_or_none()
    if not obj:
        raise APIError(404, "Shop stream not found", "NOT_FOUND")

    wp = (
        await db.execute(select(WorkPackage).where(WorkPackage.id == obj.work_package_id))
    ).scalar_one_or_none()
    if wp:
        await _ensure_work_package_period_editable(
            db,
            current_user,
            _work_package_period_date(wp),
            "Shop stream update",
            body.correction_reason,
        )

    before = ShopStreamResponse.model_validate(obj, from_attributes=True).model_dump(mode="json")

    if body.shop_code is not None:
        # Dup check
        dup = (
            await db.execute(
                select(ShopStream).where(
                    ShopStream.work_package_id == obj.work_package_id,
                    ShopStream.shop_code == body.shop_code,
                    ShopStream.id != ss_id,
                )
            )
        ).scalar_one_or_none()
        if dup:
            raise APIError(
                422,
                f"shop_code '{body.shop_code}' already exists for this work package",
                "VALIDATION_ERROR",
                field="shop_code",
            )
        obj.shop_code = body.shop_code
    if body.status is not None:
        _validate_status(body.status)
        obj.status = body.status

    await db.flush()
    await write_audit(
        db, actor_id=current_user["user_id"],
        entity_type="shop_stream", entity_id=obj.id, action="UPDATE",
        before=before,
        after=ShopStreamResponse.model_validate(obj, from_attributes=True).model_dump(mode="json"),
    )
    await db.commit()
    return ShopStreamResponse.model_validate(obj, from_attributes=True)


# ═══════════════════════════════════════════════════════════════════
# CSV Import (§8.6.3)
# ═══════════════════════════════════════════════════════════════════

MAX_CSV_SIZE = 5 * 1024 * 1024  # 5 MB
ALLOWED_ENTITY_TYPES = {"aircraft", "work_package", "shop_stream"}


@router.post("/reference/import/csv")
async def import_csv(
    file: UploadFile,
    entity_type: str = Query(...),
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    if entity_type not in ALLOWED_ENTITY_TYPES:
        raise APIError(
            422,
            f"entity_type must be one of: {', '.join(sorted(ALLOWED_ENTITY_TYPES))}",
            "VALIDATION_ERROR",
            field="entity_type",
        )

    raw = await file.read()
    if len(raw) > MAX_CSV_SIZE:
        raise APIError(422, "File exceeds 5 MB limit", "VALIDATION_ERROR", field="file")

    text_content = raw.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text_content))

    created_count = 0
    skipped_count = 0
    errors: list[dict] = []

    if entity_type == "aircraft":
        created_count, skipped_count, errors = await _import_aircraft(
            reader, db, current_user["user_id"]
        )
    elif entity_type == "work_package":
        created_count, skipped_count, errors = await _import_work_packages(
            reader, db, current_user["user_id"]
        )
    elif entity_type == "shop_stream":
        created_count, skipped_count, errors = await _import_shop_streams(
            reader, db, current_user["user_id"]
        )

    await db.commit()

    return {
        "entity_type": entity_type,
        "created_count": created_count,
        "skipped_count": skipped_count,
        "errors": errors,
    }


async def _import_aircraft(
    reader: csv.DictReader, db: AsyncSession, actor_id: int
) -> tuple[int, int, list[dict]]:
    created, skipped, errors = 0, 0, []
    for i, row in enumerate(reader, start=2):  # row 1 = header
        ac_reg = (row.get("ac_reg") or "").strip()
        if not ac_reg:
            errors.append({"row": i, "reason": "ac_reg is required"})
            continue

        dup = (
            await db.execute(select(Aircraft).where(Aircraft.ac_reg == ac_reg))
        ).scalar_one_or_none()
        if dup:
            skipped += 1
            continue

        status = (row.get("status") or "ACTIVE").strip()
        if status not in VALID_STATUSES:
            errors.append({"row": i, "reason": f"Invalid status '{status}'"})
            continue

        obj = Aircraft(
            ac_reg=ac_reg,
            airline=(row.get("airline") or "").strip() or None,
            status=status,
        )
        db.add(obj)
        await db.flush()
        await write_audit(
            db, actor_id=actor_id,
            entity_type="aircraft", entity_id=obj.id, action="CREATE",
            after={"ac_reg": obj.ac_reg, "airline": obj.airline, "status": obj.status},
        )
        created += 1

    return created, skipped, errors


async def _import_work_packages(
    reader: csv.DictReader, db: AsyncSession, actor_id: int
) -> tuple[int, int, list[dict]]:
    created, skipped, errors = 0, 0, []
    for i, row in enumerate(reader, start=2):
        ac_reg = (row.get("aircraft_ac_reg") or "").strip()
        title = (row.get("title") or "").strip()
        if not ac_reg or not title:
            errors.append({"row": i, "reason": "aircraft_ac_reg and title are required"})
            continue

        ac = (
            await db.execute(select(Aircraft).where(Aircraft.ac_reg == ac_reg))
        ).scalar_one_or_none()
        if not ac:
            errors.append({"row": i, "reason": f"aircraft_ac_reg '{ac_reg}' not found"})
            continue

        rfo_no = (row.get("rfo_no") or "").strip() or None
        # Skip if rfo_no duplicate
        if rfo_no:
            dup = (
                await db.execute(select(WorkPackage).where(WorkPackage.rfo_no == rfo_no))
            ).scalar_one_or_none()
            if dup:
                skipped += 1
                continue

        priority_str = (row.get("priority") or "0").strip()
        try:
            priority = int(priority_str)
        except ValueError:
            priority = 0

        from datetime import date as _date

        start_date = _parse_date(row.get("start_date"))
        end_date = _parse_date(row.get("end_date"))
        revised_date = _parse_date(row.get("revised_date"))
        target_ops_return_date = _parse_date(row.get("target_ops_return_date"))

        status = (row.get("status") or "ACTIVE").strip()
        if status not in VALID_STATUSES:
            errors.append({"row": i, "reason": f"Invalid status '{status}'"})
            continue

        current_shop_id = await _resolve_shop_from_csv(db, row)
        if current_shop_id == "NOT_FOUND":
            ref = (row.get("current_shop_code") or row.get("current_shop_id") or "").strip()
            errors.append({"row": i, "reason": f"current shop '{ref}' not found"})
            continue

        current_owner_user_id = await _resolve_owner_from_csv(db, row)
        if current_owner_user_id == "NOT_FOUND":
            ref = (
                row.get("current_owner_employee_no")
                or row.get("owner_employee_no")
                or row.get("current_owner_user_id")
                or ""
            ).strip()
            errors.append({"row": i, "reason": f"current owner '{ref}' not found"})
            continue

        obj = WorkPackage(
            aircraft_id=ac.id,
            rfo_no=rfo_no,
            title=title,
            monument=(row.get("monument") or "").strip() or None,
            start_date=start_date,
            end_date=end_date,
            revised_date=revised_date,
            target_ops_return_date=target_ops_return_date,
            current_shop_id=current_shop_id,
            current_owner_user_id=current_owner_user_id,
            priority=priority,
            status=status,
        )
        db.add(obj)
        await db.flush()
        await write_audit(
            db, actor_id=actor_id,
            entity_type="work_package", entity_id=obj.id, action="CREATE",
            after=WorkPackageResponse.model_validate(obj, from_attributes=True).model_dump(mode="json"),
        )
        created += 1

    return created, skipped, errors


async def _import_shop_streams(
    reader: csv.DictReader, db: AsyncSession, actor_id: int
) -> tuple[int, int, list[dict]]:
    created, skipped, errors = 0, 0, []
    for i, row in enumerate(reader, start=2):
        shop_code = (row.get("shop_code") or "").strip()
        if not shop_code:
            errors.append({"row": i, "reason": "shop_code is required"})
            continue

        # Resolve work package by rfo_no or title
        wp_rfo = (row.get("work_package_rfo_no") or "").strip()
        wp_title = (row.get("title") or "").strip()
        wp = None
        if wp_rfo:
            wp = (
                await db.execute(select(WorkPackage).where(WorkPackage.rfo_no == wp_rfo))
            ).scalar_one_or_none()
        if not wp and wp_title:
            title_matches = (
                await db.execute(
                    select(WorkPackage).where(WorkPackage.title == wp_title).order_by(WorkPackage.id)
                )
            ).scalars().all()
            if len(title_matches) > 1:
                errors.append(
                    {
                        "row": i,
                        "reason": f"multiple work packages match title '{wp_title}'; use work_package_rfo_no",
                    }
                )
                continue
            wp = title_matches[0] if title_matches else None
        if not wp:
            ref = wp_rfo or wp_title or "(empty)"
            errors.append({"row": i, "reason": f"work_package '{ref}' not found"})
            continue

        # Duplicate check
        dup = (
            await db.execute(
                select(ShopStream).where(
                    ShopStream.work_package_id == wp.id,
                    ShopStream.shop_code == shop_code,
                )
            )
        ).scalar_one_or_none()
        if dup:
            skipped += 1
            continue

        obj = ShopStream(work_package_id=wp.id, shop_code=shop_code)
        db.add(obj)
        await db.flush()
        await write_audit(
            db, actor_id=actor_id,
            entity_type="shop_stream", entity_id=obj.id, action="CREATE",
            after={"work_package_id": obj.work_package_id, "shop_code": obj.shop_code},
        )
        created += 1

    return created, skipped, errors


def _parse_date(val: str | None):
    """Try to parse YYYY-MM-DD, return None on failure."""
    if not val or not val.strip():
        return None
    try:
        from datetime import date as _date
        return _date.fromisoformat(val.strip())
    except ValueError:
        return None


async def _resolve_shop_from_csv(db: AsyncSession, row: dict) -> int | str | None:
    shop_id_raw = (row.get("current_shop_id") or "").strip()
    if shop_id_raw:
        try:
            shop_id = int(shop_id_raw)
        except ValueError:
            return "NOT_FOUND"
        exists = (
            await db.execute(select(Shop.id).where(Shop.id == shop_id))
        ).scalar_one_or_none()
        return shop_id if exists is not None else "NOT_FOUND"

    shop_code = (row.get("current_shop_code") or "").strip()
    if not shop_code:
        return None
    shop = (
        await db.execute(select(Shop).where(Shop.code == shop_code))
    ).scalar_one_or_none()
    return shop.id if shop else "NOT_FOUND"


async def _resolve_owner_from_csv(db: AsyncSession, row: dict) -> int | str | None:
    user_id_raw = (row.get("current_owner_user_id") or "").strip()
    if user_id_raw:
        try:
            user_id = int(user_id_raw)
        except ValueError:
            return "NOT_FOUND"
        exists = (
            await db.execute(select(User.id).where(User.id == user_id))
        ).scalar_one_or_none()
        return user_id if exists is not None else "NOT_FOUND"

    employee_no = (
        row.get("current_owner_employee_no")
        or row.get("owner_employee_no")
        or ""
    ).strip()
    if not employee_no:
        return None
    user = (
        await db.execute(select(User).where(User.employee_no == employee_no))
    ).scalar_one_or_none()
    return user.id if user else "NOT_FOUND"
