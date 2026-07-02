"""ERP Plan v2 Step 3 slice 1: Reference Data RFO fields."""
from datetime import date

import pytest

CSRF = {"X-CSRFToken": "test-csrf-token-abc123"}


@pytest.mark.asyncio
async def test_reference_work_package_api_accepts_v2_rfo_fields(async_client, db):
    from app.models.reference import Aircraft
    from app.models.shop import Shop

    async with db() as session:
        shop = Shop(code="GAL", name="Galley & Lavatory", created_by=1)
        aircraft = Aircraft(ac_reg="9V-S31", airline="SQ")
        session.add_all([shop, aircraft])
        await session.commit()
        shop_id = shop.id
        aircraft_id = aircraft.id

    create_resp = await async_client.post(
        "/api/work-packages",
        json={
            "aircraft_id": aircraft_id,
            "rfo_no": "RFO-S3-API",
            "title": "Step 3 API RFO",
            "monument": "Galley",
            "start_date": "2026-05-20",
            "end_date": "2026-05-30",
            "revised_date": "2026-06-02",
            "target_ops_return_date": "2026-06-01",
            "current_shop_id": shop_id,
            "current_owner_user_id": 2,
            "priority": 2,
            "status": "ON_HOLD",
        },
        headers=CSRF,
    )
    assert create_resp.status_code == 201
    data = create_resp.json()
    assert data["monument"] == "Galley"
    assert data["revised_date"] == "2026-06-02"
    assert data["target_ops_return_date"] == "2026-06-01"
    assert data["current_shop_id"] == shop_id
    assert data["current_owner_user_id"] == 2
    assert data["status"] == "ON_HOLD"

    patch_resp = await async_client.patch(
        f"/api/work-packages/{data['id']}",
        json={
            "monument": "Lavatory",
            "target_ops_return_date": None,
            "current_owner_user_id": None,
            "status": "ACTIVE",
        },
        headers=CSRF,
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()
    assert patched["monument"] == "Lavatory"
    assert patched["target_ops_return_date"] is None
    assert patched["current_owner_user_id"] is None
    assert patched["status"] == "ACTIVE"


@pytest.mark.asyncio
async def test_reference_work_package_csv_import_maps_v2_rfo_fields(async_client, db):
    from app.models.reference import Aircraft, WorkPackage
    from app.models.shop import Shop
    from sqlalchemy import select

    async with db() as session:
        session.add(Aircraft(ac_reg="9V-S32", airline="SQ"))
        session.add(Shop(code="FAB", name="Fabric", created_by=1))
        await session.commit()

    csv_body = "\n".join(
        [
            "aircraft_ac_reg,rfo_no,title,monument,start_date,end_date,revised_date,target_ops_return_date,current_shop_code,current_owner_employee_no,priority,status",
            "9V-S32,RFO-S3-CSV,CSV imported RFO,Fabric,2026-05-20,2026-05-31,2026-06-03,2026-06-02,FAB,E002,3,ACTIVE",
        ]
    )
    resp = await async_client.post(
        "/api/reference/import/csv?entity_type=work_package",
        files={"file": ("rfo.csv", csv_body, "text/csv")},
        headers=CSRF,
    )
    assert resp.status_code == 200
    assert resp.json()["created_count"] == 1
    assert resp.json()["errors"] == []

    async with db() as session:
        wp = (
            await session.execute(
                select(WorkPackage).where(WorkPackage.rfo_no == "RFO-S3-CSV")
            )
        ).scalar_one()
        assert wp.monument == "Fabric"
        assert wp.start_date == date(2026, 5, 20)
        assert wp.end_date == date(2026, 5, 31)
        assert wp.revised_date == date(2026, 6, 3)
        assert wp.target_ops_return_date == date(2026, 6, 2)
        assert wp.current_shop_id is not None
        assert wp.current_owner_user_id == 2
        assert wp.priority == 3


@pytest.mark.asyncio
async def test_admin_reference_rfo_table_shows_v2_fields(async_client, db):
    from app.models.reference import Aircraft, WorkPackage
    from app.models.shop import Shop

    async with db() as session:
        aircraft = Aircraft(ac_reg="9V-S33", airline="SQ")
        shop = Shop(code="PNT", name="Painting", created_by=1)
        session.add_all([aircraft, shop])
        await session.flush()
        session.add(
            WorkPackage(
                aircraft_id=aircraft.id,
                rfo_no="RFO-S3-SSR",
                title="SSR RFO",
                monument="Paint",
                start_date=date(2026, 5, 20),
                end_date=date(2026, 5, 31),
                revised_date=date(2026, 6, 4),
                target_ops_return_date=date(2026, 6, 2),
                current_shop_id=shop.id,
                current_owner_user_id=2,
                priority=1,
            )
        )
        await session.commit()

    resp = await async_client.get("/admin/reference")
    assert resp.status_code == 200
    body = resp.text
    assert "Monument" in body
    assert "Current Shop" in body
    assert "Target OPS" in body
    assert "Effective 2026-06-04" in body
    assert "RFO-S3-SSR" in body
    assert "Paint" in body
    assert "PNT - Painting" in body
    assert "E002 - Test Supervisor" in body
