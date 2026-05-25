"""Phase 2 attendance, notification, and HasIssue automation tests."""
from datetime import date, time
from io import BytesIO

import pytest

CSRF = {"X-CSRFToken": "test-csrf-token-abc123"}


async def _seed_shop(db, *, code="ATT", name="Attendance Shop"):
    from app.models.shop import Shop

    async with db() as session:
        shop = Shop(code=code, name=name, created_by=1)
        session.add(shop)
        await session.commit()
        return shop.id


async def _grant_shop_access(db, *, user_id, shop_id, access="EDIT", attendance_team_code=None):
    from app.models.user_shop_access import UserShopAccess

    async with db() as session:
        session.add(UserShopAccess(
            user_id=user_id,
            shop_id=shop_id,
            access=access,
            attendance_team_code=attendance_team_code,
            granted_by=1,
        ))
        await session.commit()


async def _seed_shift_template(db):
    from app.models.attendance import ShiftTemplate

    async with db() as session:
        template = ShiftTemplate(
            code="DAY",
            start_time=time(8, 0),
            end_time=time(17, 0),
            paid_break_minutes=60,
        )
        session.add(template)
        await session.commit()
        return template.id


async def _seed_aircraft(db):
    from app.models.reference import Aircraft

    async with db() as session:
        ac = Aircraft(ac_reg="9V-P2A", airline="SQ")
        session.add(ac)
        await session.commit()
        return ac.id


@pytest.mark.asyncio
async def test_supervisor_with_edit_access_can_manage_attendance(sup_client, db):
    shop_id = await _seed_shop(db)
    template_id = await _seed_shift_template(db)
    await _grant_shop_access(db, user_id=2, shop_id=shop_id, access="EDIT")
    await _grant_shop_access(db, user_id=3, shop_id=shop_id, access="VIEW")

    assignment = await sup_client.post(
        "/api/attendance/shift-assignments",
        json={
            "shop_id": shop_id,
            "user_id": 3,
            "shift_template_id": template_id,
            "date": "2026-03-16",
        },
        headers=CSRF,
    )
    assert assignment.status_code == 201, assignment.text
    assert assignment.json()["shift_code"] == "DAY"

    event = await sup_client.post(
        "/api/attendance/events",
        json={
            "shop_id": shop_id,
            "user_id": 3,
            "date": "2026-03-16",
            "type": "CLOCK",
            "start_time": "08:00",
            "end_time": "17:00",
        },
        headers=CSRF,
    )
    assert event.status_code == 201, event.text
    assert event.json()["approved_by"] == 2


@pytest.mark.asyncio
async def test_roster_attendance_rate_uses_actual_attendance_events(sup_client, db):
    shop_id = await _seed_shop(db)
    template_id = await _seed_shift_template(db)
    await _grant_shop_access(db, user_id=2, shop_id=shop_id, access="EDIT")
    await _grant_shop_access(db, user_id=3, shop_id=shop_id, access="VIEW")

    for day in ("2026-03-16", "2026-03-17", "2026-03-18"):
        resp = await sup_client.post(
            "/api/attendance/shift-assignments",
            json={
                "shop_id": shop_id,
                "user_id": 3,
                "shift_template_id": template_id,
                "date": day,
                "team_code": "A",
            },
            headers=CSRF,
        )
        assert resp.status_code == 201, resp.text

    clock = await sup_client.post(
        "/api/attendance/events",
        json={
            "shop_id": shop_id,
            "user_id": 3,
            "date": "2026-03-16",
            "type": "CLOCK",
            "start_time": "08:00",
            "end_time": "17:00",
        },
        headers=CSRF,
    )
    assert clock.status_code == 201, clock.text

    absence = await sup_client.post(
        "/api/attendance/events",
        json={
            "shop_id": shop_id,
            "user_id": 3,
            "date": "2026-03-17",
            "type": "ABSENCE",
            "absence_reason": "MC",
        },
        headers=CSRF,
    )
    assert absence.status_code == 201, absence.text
    assert absence.json()["absence_reason"] == "MC"

    roster = await sup_client.get(
        f"/api/attendance/roster?shop_id={shop_id}&view=week&week_start=2026-03-16&team=A"
    )
    assert roster.status_code == 200, roster.text
    body = roster.json()
    assert body["totals"]["scheduled_days"] == 3
    assert body["totals"]["present_days"] == 1
    assert body["totals"]["absence_days"] == 1
    assert body["totals"]["pending_days"] == 1
    assert body["totals"]["attendance_rate"] == 33.3
    assert body["days"][0]["scheduled_count"] == 1
    assert body["days"][0]["present_count"] == 1
    assert body["days"][0]["attendance_rate"] == 100.0
    assert body["days"][1]["absence_count"] == 1
    assert body["days"][1]["attendance_rate"] == 0.0
    assert body["days"][2]["pending_count"] == 1
    assert body["days"][2]["attendance_rate"] == 0.0
    worker = body["users"][0]
    assert worker["scheduled_days"] == 3
    assert worker["present_days"] == 1
    assert worker["pending_days"] == 1
    assert worker["attendance_rate"] == 33.3
    assert worker["cells"][0]["status"] == "present"
    assert worker["cells"][1]["status"] == "absence"
    assert worker["cells"][2]["status"] == "scheduled"


@pytest.mark.asyncio
async def test_shift_swap_approval_exchanges_assignment_users(sup_client, db):
    shop_id = await _seed_shop(db)
    template_id = await _seed_shift_template(db)
    await _grant_shop_access(db, user_id=2, shop_id=shop_id, access="EDIT")
    await _grant_shop_access(db, user_id=3, shop_id=shop_id, access="VIEW")
    await _grant_shop_access(db, user_id=4, shop_id=shop_id, access="VIEW")

    first = await sup_client.post(
        "/api/attendance/shift-assignments",
        json={
            "shop_id": shop_id,
            "user_id": 3,
            "shift_template_id": template_id,
            "date": "2026-03-16",
        },
        headers=CSRF,
    )
    second = await sup_client.post(
        "/api/attendance/shift-assignments",
        json={
            "shop_id": shop_id,
            "user_id": 4,
            "shift_template_id": template_id,
            "date": "2026-03-17",
        },
        headers=CSRF,
    )
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text

    swap = await sup_client.post(
        "/api/attendance/swaps",
        json={
            "shop_id": shop_id,
            "from_assignment_id": first.json()["id"],
            "to_assignment_id": second.json()["id"],
            "reason": "Coverage swap",
        },
        headers=CSRF,
    )
    assert swap.status_code == 201, swap.text

    approved = await sup_client.post(
        f"/api/attendance/swaps/{swap.json()['id']}/approve",
        headers=CSRF,
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "APPROVED"

    assignments = await sup_client.get(
        f"/api/attendance/shift-assignments?shop_id={shop_id}&date_from=2026-03-16&date_to=2026-03-17"
    )
    assert assignments.status_code == 200
    by_date = {item["date"]: item for item in assignments.json()["items"]}
    assert by_date["2026-03-16"]["user_id"] == 4
    assert by_date["2026-03-17"]["user_id"] == 3


@pytest.mark.asyncio
async def test_daily_action_present_is_idempotent_and_conflicts_with_absence(sup_client, db):
    shop_id = await _seed_shop(db)
    await _grant_shop_access(db, user_id=2, shop_id=shop_id, access="VIEW")
    await _grant_shop_access(db, user_id=3, shop_id=shop_id, access="VIEW")

    first = await sup_client.post(
        "/api/attendance/daily-actions",
        json={
            "action": "PRESENT",
            "shop_id": shop_id,
            "user_id": 3,
            "date": "2026-03-16",
        },
        headers=CSRF,
    )
    assert first.status_code == 200, first.text
    assert first.json()["event"]["type"] == "PRESENT"

    repeated = await sup_client.post(
        "/api/attendance/daily-actions",
        json={
            "action": "PRESENT",
            "shop_id": shop_id,
            "user_id": 3,
            "date": "2026-03-16",
        },
        headers=CSRF,
    )
    assert repeated.status_code == 200, repeated.text
    assert repeated.json()["event"]["id"] == first.json()["event"]["id"]

    conflict = await sup_client.post(
        "/api/attendance/daily-actions",
        json={
            "action": "ABSENCE",
            "shop_id": shop_id,
            "user_id": 3,
            "date": "2026-03-16",
            "absence_reason": "MC",
        },
        headers=CSRF,
    )
    assert conflict.status_code == 409

    events = await sup_client.get(f"/api/attendance/events?shop_id={shop_id}")
    assert events.status_code == 200, events.text
    assert events.json()["total"] == 1


@pytest.mark.asyncio
async def test_daily_action_absence_requires_reason_and_is_idempotent(sup_client, db):
    shop_id = await _seed_shop(db)
    await _grant_shop_access(db, user_id=2, shop_id=shop_id, access="VIEW")
    await _grant_shop_access(db, user_id=3, shop_id=shop_id, access="VIEW")

    missing_reason = await sup_client.post(
        "/api/attendance/daily-actions",
        json={
            "action": "ABSENCE",
            "shop_id": shop_id,
            "user_id": 3,
            "date": "2026-03-17",
        },
        headers=CSRF,
    )
    assert missing_reason.status_code == 422

    created = await sup_client.post(
        "/api/attendance/daily-actions",
        json={
            "action": "ABSENCE",
            "shop_id": shop_id,
            "user_id": 3,
            "date": "2026-03-17",
            "absence_reason": "annual leave",
        },
        headers=CSRF,
    )
    assert created.status_code == 200, created.text
    assert created.json()["event"]["type"] == "ABSENCE"
    assert created.json()["event"]["absence_reason"] == "ANNUAL_LEAVE"

    repeated = await sup_client.post(
        "/api/attendance/daily-actions",
        json={
            "action": "ABSENCE",
            "shop_id": shop_id,
            "user_id": 3,
            "date": "2026-03-17",
            "absence_reason": "MC",
        },
        headers=CSRF,
    )
    assert repeated.status_code == 200, repeated.text
    assert repeated.json()["event"]["id"] == created.json()["event"]["id"]


@pytest.mark.asyncio
async def test_daily_action_swap_exchanges_assignment_users(sup_client, db):
    shop_id = await _seed_shop(db)
    template_id = await _seed_shift_template(db)
    await _grant_shop_access(db, user_id=2, shop_id=shop_id, access="VIEW")
    await _grant_shop_access(db, user_id=3, shop_id=shop_id, access="VIEW")
    await _grant_shop_access(db, user_id=4, shop_id=shop_id, access="VIEW")

    first = await sup_client.post(
        "/api/attendance/shift-assignments",
        json={
            "shop_id": shop_id,
            "user_id": 3,
            "shift_template_id": template_id,
            "date": "2026-03-16",
        },
        headers=CSRF,
    )
    second = await sup_client.post(
        "/api/attendance/shift-assignments",
        json={
            "shop_id": shop_id,
            "user_id": 4,
            "shift_template_id": template_id,
            "date": "2026-03-17",
        },
        headers=CSRF,
    )
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text

    swapped = await sup_client.post(
        "/api/attendance/daily-actions",
        json={
            "action": "SWAP",
            "shop_id": shop_id,
            "user_id": 3,
            "date": "2026-03-16",
            "assignment_id": first.json()["id"],
            "swap_assignment_id": second.json()["id"],
            "note": "Coverage swap",
        },
        headers=CSRF,
    )
    assert swapped.status_code == 200, swapped.text
    assert swapped.json()["swap"]["status"] == "APPROVED"

    assignments = await sup_client.get(
        f"/api/attendance/shift-assignments?shop_id={shop_id}&date_from=2026-03-16&date_to=2026-03-17"
    )
    assert assignments.status_code == 200, assignments.text
    by_date = {item["date"]: item for item in assignments.json()["items"]}
    assert by_date["2026-03-16"]["user_id"] == 4
    assert by_date["2026-03-17"]["user_id"] == 3
    assert by_date["2026-03-16"]["source"] == "SWAP"
    assert by_date["2026-03-17"]["source"] == "SWAP"


@pytest.mark.asyncio
async def test_manpower_import_uses_colored_cells_as_scheduled_assignments(async_client, db):
    from openpyxl import Workbook
    from openpyxl.styles import PatternFill

    shop_id = await _seed_shop(db)
    template_id = await _seed_shift_template(db)
    await _grant_shop_access(db, user_id=3, shop_id=shop_id, access="VIEW")

    async with db() as session:
        from app.models.attendance import ShiftTemplate

        template = await session.get(ShiftTemplate, template_id)
        template.code = "WORK"
        await session.commit()

    wb = Workbook()
    ws = wb.active
    ws.title = "Mar"
    ws.cell(3, 2).value = "Staff No"
    ws.cell(3, 3).value = "Name"
    ws.cell(3, 4).value = "Team"
    ws.cell(4, 2).value = "E003"
    ws.cell(4, 3).value = "Test Worker"
    ws.cell(4, 4).value = "A"
    ws.cell(4, 5).fill = PatternFill("solid", fgColor="F4B183")
    ws.cell(4, 6).value = None
    ws.cell(4, 7).fill = PatternFill("solid", fgColor="F4B183")
    output = BytesIO()
    wb.save(output)
    output.seek(0)

    preview = await async_client.post(
        f"/api/attendance/import-manpower?shop_id={shop_id}&year=2026&shift_code=WORK&commit=false",
        files={"file": ("manpower.xlsx", output.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=CSRF,
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["valid"] == 2

    output.seek(0)
    committed = await async_client.post(
        f"/api/attendance/import-manpower?shop_id={shop_id}&year=2026&shift_code=WORK&commit=true",
        files={"file": ("manpower.xlsx", output.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=CSRF,
    )
    assert committed.status_code == 200, committed.text
    assert committed.json()["created"] == 2


@pytest.mark.asyncio
async def test_default_roster_generator_applies_abc_weekend_rotation_and_n_weekdays(sup_client, db):
    shop_id = await _seed_shop(db)
    await _seed_shift_template(db)
    await _grant_shop_access(db, user_id=1, shop_id=shop_id, access="VIEW", attendance_team_code="N")
    await _grant_shop_access(db, user_id=2, shop_id=shop_id, access="EDIT", attendance_team_code="A")
    await _grant_shop_access(db, user_id=3, shop_id=shop_id, access="VIEW", attendance_team_code="B")
    await _grant_shop_access(db, user_id=4, shop_id=shop_id, access="VIEW", attendance_team_code="C")

    preview = await sup_client.post(
        f"/api/attendance/generate-default-roster?shop_id={shop_id}&date_from=2026-03-02&date_to=2026-03-08&shift_code=DAY&commit=false",
        headers=CSRF,
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["valid"] == 20
    assert preview.json()["created"] == 0

    committed = await sup_client.post(
        f"/api/attendance/generate-default-roster?shop_id={shop_id}&date_from=2026-03-02&date_to=2026-03-08&shift_code=DAY&commit=true",
        headers=CSRF,
    )
    assert committed.status_code == 200, committed.text
    assert committed.json()["created"] == 20
    assert committed.json()["skipped"] == 0

    duplicate = await sup_client.post(
        f"/api/attendance/generate-default-roster?shop_id={shop_id}&date_from=2026-03-02&date_to=2026-03-08&shift_code=DAY&commit=true",
        headers=CSRF,
    )
    assert duplicate.status_code == 200, duplicate.text
    assert duplicate.json()["created"] == 0
    assert duplicate.json()["skipped"] == 20

    roster = await sup_client.get(
        f"/api/attendance/roster?shop_id={shop_id}&view=week&week_start=2026-03-02"
    )
    assert roster.status_code == 200, roster.text
    body = roster.json()
    day_index = {day["date"]: idx for idx, day in enumerate(body["days"])}
    by_team = {user["team"]: user for user in body["users"]}

    tue = day_index["2026-03-03"]
    assert sorted(
        team for team, user in by_team.items() if user["cells"][tue]["status"] == "scheduled"
    ) == ["A", "B", "C", "N"]

    sat = day_index["2026-03-07"]
    sun = day_index["2026-03-08"]
    assert sorted(
        team for team, user in by_team.items() if user["cells"][sat]["status"] == "scheduled"
    ) == ["C"]
    assert sorted(
        team for team, user in by_team.items() if user["cells"][sun]["status"] == "scheduled"
    ) == ["C"]
    assert by_team["N"]["cells"][sat]["status"] == "off"


@pytest.mark.asyncio
async def test_view_access_can_read_but_not_write_attendance(worker_client, db):
    shop_id = await _seed_shop(db)
    template_id = await _seed_shift_template(db)
    await _grant_shop_access(db, user_id=3, shop_id=shop_id, access="VIEW")

    read_resp = await worker_client.get(f"/api/attendance/events?shop_id={shop_id}")
    assert read_resp.status_code == 200

    write_resp = await worker_client.post(
        "/api/attendance/shift-assignments",
        json={
            "shop_id": shop_id,
            "user_id": 3,
            "shift_template_id": template_id,
            "date": "2026-03-16",
        },
        headers=CSRF,
    )
    assert write_resp.status_code == 403

    daily_write = await worker_client.post(
        "/api/attendance/daily-actions",
        json={
            "action": "PRESENT",
            "shop_id": shop_id,
            "user_id": 3,
            "date": "2026-03-16",
        },
        headers=CSRF,
    )
    assert daily_write.status_code == 403


@pytest.mark.asyncio
async def test_supervisor_shop_access_can_fully_manage_attendance(sup_client, db):
    shop_id = await _seed_shop(db)
    template_id = await _seed_shift_template(db)
    await _grant_shop_access(db, user_id=2, shop_id=shop_id, access="VIEW")
    await _grant_shop_access(db, user_id=3, shop_id=shop_id, access="VIEW")

    assignment = await sup_client.post(
        "/api/attendance/shift-assignments",
        json={
            "shop_id": shop_id,
            "user_id": 3,
            "shift_template_id": template_id,
            "date": "2026-03-16",
        },
        headers=CSRF,
    )
    assert assignment.status_code == 201, assignment.text

    event = await sup_client.post(
        "/api/attendance/events",
        json={
            "shop_id": shop_id,
            "user_id": 3,
            "date": "2026-03-16",
            "type": "CLOCK",
        },
        headers=CSRF,
    )
    assert event.status_code == 201, event.text

    void_resp = await sup_client.post(
        f"/api/attendance/events/{event.json()['id']}/void",
        headers=CSRF,
    )
    assert void_resp.status_code == 200, void_resp.text
    assert void_resp.json()["is_void"] is True


@pytest.mark.asyncio
async def test_supervisor_without_shop_access_cannot_manage_shop_scoped_attendance(sup_client, db):
    shop_id = await _seed_shop(db)
    event = await sup_client.post(
        "/api/attendance/daily-actions",
        json={
            "action": "PRESENT",
            "shop_id": shop_id,
            "user_id": 3,
            "date": "2026-03-16",
        },
        headers=CSRF,
    )
    assert event.status_code == 403


@pytest.mark.asyncio
async def test_shift_template_api_allows_supervisor_with_attendance_shop_access(
    sup_client,
    worker_client,
    db,
):
    shop_id = await _seed_shop(db)
    denied = await sup_client.get("/api/attendance/shift-templates")
    assert denied.status_code == 403

    await _grant_shop_access(db, user_id=2, shop_id=shop_id, access="VIEW")
    allowed = await sup_client.get("/api/attendance/shift-templates")
    assert allowed.status_code == 200, allowed.text

    created = await sup_client.post(
        "/api/attendance/shift-templates",
        json={
            "code": "NIGHT",
            "start_time": "20:00",
            "end_time": "05:00",
            "paid_break_minutes": 45,
        },
        headers=CSRF,
    )
    assert created.status_code == 201, created.text
    assert created.json()["code"] == "NIGHT"

    await _grant_shop_access(db, user_id=3, shop_id=shop_id, access="VIEW")
    worker_denied = await worker_client.post(
        "/api/attendance/shift-templates",
        json={
            "code": "EVE",
            "start_time": "14:00",
            "end_time": "22:00",
            "paid_break_minutes": 45,
        },
        headers=CSRF,
    )
    assert worker_denied.status_code == 403


@pytest.mark.asyncio
async def test_attendance_pages_split_operations_and_admin_tools(sup_client, worker_client, db):
    visible_shop_id = await _seed_shop(db, code="VIS", name="Visible Shop")
    hidden_shop_id = await _seed_shop(db, code="HID", name="Hidden Shop")
    await _grant_shop_access(db, user_id=2, shop_id=visible_shop_id, access="VIEW")
    await _grant_shop_access(db, user_id=3, shop_id=visible_shop_id, access="VIEW")

    sup_ops = await sup_client.get("/attendance")
    assert sup_ops.status_code == 200, sup_ops.text
    assert 'href="/attendance/admin"' in sup_ops.text
    assert "Daily Actions" in sup_ops.text
    assert "Daily Rate" in sup_ops.text
    assert "Present / Scheduled" in sup_ops.text
    assert "Present" in sup_ops.text
    assert "Absence" in sup_ops.text
    assert "Swap" in sup_ops.text
    assert 'id="att-assignment-panel"' not in sup_ops.text
    assert 'id="att-import-panel"' not in sup_ops.text
    assert "ADJUSTMENT" not in sup_ops.text
    assert "Minutes delta" not in sup_ops.text
    assert "No assignments in current period" in sup_ops.text
    assert "Select a scheduled roster cell first" in sup_ops.text
    assert "No other assignment in current period" in sup_ops.text
    assert "No available assignment" not in sup_ops.text
    assert "per_page', '500'" not in sup_ops.text
    assert "per_page', '200'" in sup_ops.text
    assert 'id="event-start"' not in sup_ops.text
    assert 'id="event-end"' not in sup_ops.text
    assert "VIS - Visible Shop" in sup_ops.text
    assert "HID - Hidden Shop" not in sup_ops.text
    today = date.today()
    week_start = today.fromordinal(today.toordinal() - today.weekday())
    assert f'id="att-year" type="number" min="2000" max="2100" value="{today.year}"' in sup_ops.text
    assert f'<option value="{today.month}" selected>' in sup_ops.text
    assert f'id="att-week-start" type="date" value="{week_start.isoformat()}"' in sup_ops.text
    assert '<option value="">All Teams</option>' in sup_ops.text
    assert '<option value="Sheet Metal">Sheet Metal</option>' in sup_ops.text
    assert "var attUsersByShop" in sup_ops.text
    assert "window.attInit = attInit" in sup_ops.text
    assert "document.readyState === 'loading'" in sup_ops.text

    sup_admin = await sup_client.get("/attendance/admin")
    assert sup_admin.status_code == 200, sup_admin.text
    assert 'href="/attendance"' in sup_admin.text
    assert "Daily Actions" in sup_admin.text
    assert 'id="att-assignment-panel"' in sup_admin.text
    assert 'id="att-import-panel"' in sup_admin.text
    assert "Shift Assignment" in sup_admin.text
    assert "Default Roster" in sup_admin.text
    assert "Manpower Import" in sup_admin.text
    assert "Shift Template" in sup_admin.text
    assert "Swap Assignments" not in sup_admin.text
    assert f'<option value="{visible_shop_id}" data-access="MANAGE">' in sup_admin.text
    assert "HID - Hidden Shop" not in sup_admin.text

    worker_ops = await worker_client.get("/attendance")
    assert worker_ops.status_code == 200, worker_ops.text
    assert 'href="/attendance/admin"' not in worker_ops.text
    assert 'id="att-write-panel"' not in worker_ops.text

    worker_admin = await worker_client.get("/attendance/admin")
    assert worker_admin.status_code == 403


@pytest.mark.asyncio
async def test_has_issue_auto_rules_and_nullable_override(async_client, db):
    shop_id = await _seed_shop(db)
    ac_id = await _seed_aircraft(db)

    created = await async_client.post(
        "/api/tasks",
        json={
            "meeting_date": "2026-03-16",
            "shop_id": shop_id,
            "aircraft_id": ac_id,
            "task_text": "Blocked panel repair",
            "status": "WAITING",
            "has_issue_override": None,
        },
        headers=CSRF,
    )
    assert created.status_code == 201, created.text
    assert created.json()["has_issue"] is True
    assert created.json()["has_issue_override"] is None
    assert created.json()["has_issue_reasons"]["waiting_status"] is True

    snap_id = created.json()["snapshot_id"]
    version = created.json()["version"]
    overridden = await async_client.patch(
        f"/api/tasks/snapshots/{snap_id}",
        json={"version": version, "has_issue_override": False},
        headers=CSRF,
    )
    assert overridden.status_code == 200, overridden.text
    assert overridden.json()["has_issue"] is False
    assert overridden.json()["has_issue_override"] is False

    cleared = await async_client.patch(
        f"/api/tasks/snapshots/{snap_id}",
        json={"version": overridden.json()["version"], "has_issue_override": None},
        headers=CSRF,
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["has_issue"] is True
    assert cleared.json()["has_issue_override"] is None
    assert cleared.json()["has_issue_reasons"]["waiting_status"] is True


@pytest.mark.asyncio
async def test_notification_test_records_blocked_delivery_without_credentials(async_client, db):
    resp = await async_client.post(
        "/api/notifications/test",
        json={"channel": "teams", "message": "Test"},
        headers=CSRF,
    )
    assert resp.status_code == 200, resp.text
    delivery = resp.json()["delivery"]
    assert delivery["status"] == "BLOCKED"
    assert delivery["attempts"] == 0
    assert "TEAMS_WEBHOOK_URL" in delivery["last_error"]


@pytest.mark.asyncio
async def test_notification_recipients_admin_supervisor_scope_and_worker_denied(
    async_client,
    sup_client,
    worker_client,
    db,
):
    shop_id = await _seed_shop(db)
    hidden_shop_id = await _seed_shop(db, code="HID", name="Hidden Shop")
    await _grant_shop_access(db, user_id=2, shop_id=shop_id, access="VIEW")
    await _grant_shop_access(db, user_id=3, shop_id=shop_id, access="VIEW")
    await _grant_shop_access(db, user_id=4, shop_id=hidden_shop_id, access="VIEW")

    admin_recipients = await async_client.get("/api/notifications/recipients")
    assert admin_recipients.status_code == 200, admin_recipients.text
    assert {item["user_id"] for item in admin_recipients.json()} >= {1, 2, 3, 4}

    supervisor_recipients = await sup_client.get("/api/notifications/recipients")
    assert supervisor_recipients.status_code == 200, supervisor_recipients.text
    assert {item["user_id"] for item in supervisor_recipients.json()} == {2, 3}

    filtered = await sup_client.get(f"/api/notifications/recipients?shop_id={hidden_shop_id}")
    assert filtered.status_code == 200, filtered.text
    assert filtered.json() == []

    worker_recipients = await worker_client.get("/api/notifications/recipients")
    assert worker_recipients.status_code == 403


@pytest.mark.asyncio
async def test_notification_send_blocks_missing_outlook_configuration(async_client, db):
    shop_id = await _seed_shop(db)
    await _grant_shop_access(db, user_id=3, shop_id=shop_id, access="VIEW")

    resp = await async_client.post(
        "/api/notifications/send",
        json={
            "recipient_user_ids": [3],
            "subject": "Line update",
            "message": "Please check the latest task status.",
        },
        headers=CSRF,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total"] == 1
    assert body["blocked"] == 1
    assert body["items"][0]["delivery"]["status"] == "BLOCKED"
    assert body["items"][0]["delivery"]["attempts"] == 0
    assert "GRAPH_MAIL_SENDER" in body["items"][0]["delivery"]["last_error"]


@pytest.mark.asyncio
async def test_notification_send_rejects_missing_email(async_client, db):
    shop_id = await _seed_shop(db)
    await _grant_shop_access(db, user_id=3, shop_id=shop_id, access="VIEW")
    async with db() as session:
        from app.models.user import User

        user = await session.get(User, 3)
        user.email = None
        await session.commit()

    recipients = await async_client.get("/api/notifications/recipients")
    assert recipients.status_code == 200, recipients.text
    worker = next(item for item in recipients.json() if item["user_id"] == 3)
    assert worker["selectable"] is False

    resp = await async_client.post(
        "/api/notifications/send",
        json={"recipient_user_ids": [3], "subject": "Test", "message": "Test"},
        headers=CSRF,
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_notification_send_supervisor_cannot_post_inaccessible_user(sup_client, db):
    shop_id = await _seed_shop(db)
    hidden_shop_id = await _seed_shop(db, code="HID", name="Hidden Shop")
    await _grant_shop_access(db, user_id=2, shop_id=shop_id, access="VIEW")
    await _grant_shop_access(db, user_id=4, shop_id=hidden_shop_id, access="VIEW")

    resp = await sup_client.post(
        "/api/notifications/send",
        json={"recipient_user_ids": [4], "subject": "Test", "message": "Test"},
        headers=CSRF,
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_notification_send_ready_dispatches_selected_outlook_users(
    async_client,
    db,
    monkeypatch,
):
    from app.config import settings
    import app.services.notification_service as notification_service

    shop_id = await _seed_shop(db)
    await _grant_shop_access(db, user_id=3, shop_id=shop_id, access="VIEW")
    monkeypatch.setattr(settings, "AZURE_TENANT_ID", "tenant")
    monkeypatch.setattr(settings, "AZURE_CLIENT_ID", "client")
    monkeypatch.setattr(settings, "AZURE_CLIENT_SECRET", "secret")
    monkeypatch.setattr(settings, "GRAPH_MAIL_SENDER", "sender@test.com")

    sent_payloads = []

    async def fake_send_delivery(delivery):
        sent_payloads.append((delivery.recipient, delivery.subject))

    monkeypatch.setattr(notification_service, "send_delivery", fake_send_delivery)

    resp = await async_client.post(
        "/api/notifications/send",
        json={
            "recipient_user_ids": [3],
            "subject": "Line update",
            "message": "Please check the latest task status.",
        },
        headers=CSRF,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["sent"] == 1
    assert body["failed"] == 0
    assert body["blocked"] == 0
    assert body["items"][0]["delivery"]["status"] == "SENT"
    assert sent_payloads == [("worker@test.com", "Line update")]


@pytest.mark.asyncio
async def test_notifications_compose_page_available_to_supervisor_not_worker(
    sup_client,
    worker_client,
    db,
):
    shop_id = await _seed_shop(db)
    await _grant_shop_access(db, user_id=2, shop_id=shop_id, access="VIEW")

    page = await sup_client.get("/notifications")
    assert page.status_code == 200, page.text
    assert "Notifications" in page.text
    assert "Outlook User Message" in page.text
    assert "Recipients" in page.text

    worker_page = await worker_client.get("/notifications")
    assert worker_page.status_code == 403


@pytest.mark.asyncio
async def test_background_scans_queue_enabled_deadline_and_attendance_notifications(
    async_client,
    sup_client,
    db,
):
    from app.models.phase2 import NotificationDelivery
    from app.models.system_config import SystemConfig
    from app.services.background_job_service import scan_attendance_exceptions, scan_deadline_risks
    from sqlalchemy import select

    shop_id = await _seed_shop(db)
    aircraft_id = await _seed_aircraft(db)
    template_id = await _seed_shift_template(db)
    await _grant_shop_access(db, user_id=2, shop_id=shop_id, access="VIEW")
    await _grant_shop_access(db, user_id=3, shop_id=shop_id, access="VIEW")

    async with db() as session:
        session.add_all([
            SystemConfig(key="critical_alert_enabled", value="true", updated_by=1),
            SystemConfig(key="teams_enabled", value="true", updated_by=1),
            SystemConfig(key="outlook_enabled", value="false", updated_by=1),
        ])
        await session.commit()

    task = await async_client.post(
        "/api/tasks",
        json={
            "meeting_date": "2026-03-16",
            "shop_id": shop_id,
            "aircraft_id": aircraft_id,
            "task_text": "Deadline risk item",
            "status": "IN_PROGRESS",
            "deadline_date": "2026-03-18",
        },
        headers=CSRF,
    )
    assert task.status_code == 201, task.text

    assignment = await sup_client.post(
        "/api/attendance/shift-assignments",
        json={
            "shop_id": shop_id,
            "user_id": 3,
            "shift_template_id": template_id,
            "date": "2026-03-16",
        },
        headers=CSRF,
    )
    assert assignment.status_code == 201, assignment.text

    async with db() as session:
        deadline = await scan_deadline_risks(session, today=date(2026, 3, 16))
        attendance = await scan_attendance_exceptions(session, today=date(2026, 3, 17))
        await session.commit()

        assert deadline["queued"] == 1
        assert attendance["queued"] == 1
        rows = (
            await session.execute(
                select(NotificationDelivery.event_type, NotificationDelivery.channel)
                .order_by(NotificationDelivery.event_type)
            )
        ).all()
        assert rows == [("attendance_exception", "TEAMS"), ("deadline_risk", "TEAMS")]

    async with db() as session:
        duplicate_deadline = await scan_deadline_risks(session, today=date(2026, 3, 16))
        duplicate_attendance = await scan_attendance_exceptions(session, today=date(2026, 3, 17))
        await session.commit()
        assert duplicate_deadline["queued"] == 0
        assert duplicate_attendance["queued"] == 0
