"""ERP Plan v2 Step 3 slice 5: RFO Tracking screen."""
from datetime import date, datetime, timezone

import pytest


@pytest.mark.asyncio
async def test_rfo_detail_shows_movement_timeline_and_transfer_actions(async_client, db):
    from app.models.reference import Aircraft, WorkPackage
    from app.models.rfo import RfoShopVisit, RfoTransferRequest
    from app.models.shop import Shop

    async with db() as session:
        from_shop = Shop(code="RF1", name="RFO From", created_by=1)
        to_shop = Shop(code="RF2", name="RFO To", created_by=1)
        aircraft = Aircraft(ac_reg="9V-S3R", airline="SQ")
        session.add_all([from_shop, to_shop, aircraft])
        await session.flush()
        wp = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no="RFO-S3-TRACK",
            title="Tracking RFO",
            start_date=date(2026, 5, 20),
            end_date=date(2026, 6, 1),
            current_shop_id=from_shop.id,
            current_owner_user_id=1,
        )
        session.add(wp)
        await session.flush()
        visit = RfoShopVisit(
            work_package_id=wp.id,
            shop_id=from_shop.id,
            owner_user_id=1,
            accepted_at=datetime(2026, 5, 20, 1, 0, tzinfo=timezone.utc),
            accepted_by=1,
            status="ACTIVE",
            note="Initial accept",
            created_by=1,
        )
        session.add(visit)
        await session.flush()
        session.add(
            RfoTransferRequest(
                work_package_id=wp.id,
                source_visit_id=visit.id,
                from_shop_id=from_shop.id,
                to_shop_id=to_shop.id,
                requested_by=1,
                requested_at=datetime(2026, 5, 20, 2, 0, tzinfo=timezone.utc),
                completed_at=datetime(2026, 5, 20, 2, 0, tzinfo=timezone.utc),
                work_done_summary="Ready for receiving shop",
                receiver_note="Please inspect",
                status="PENDING",
            )
        )
        await session.commit()
        wp_id = wp.id

    resp = await async_client.get(f"/rfo/{wp_id}")

    assert resp.status_code == 200
    body = resp.text
    assert "Movement Timeline" in body
    assert "Request Transfer" in body
    assert "Shop Accepted" in body
    assert "Transfer Requested" in body
    assert "RF1 - RFO From" in body
    assert "RF2 - RFO To" in body
    assert "Ready for receiving shop" in body
    assert "Accept" in body
    assert "Reject" in body
    assert "submitRfoTransfer" in body
    assert "/api/rfo/' + workPackageId + '/transfer-requests" in body
    assert "/api/rfo/transfer-requests/' + requestId + '/accept" in body
    assert "/api/rfo/transfer-requests/' + requestId + '/reject" in body
