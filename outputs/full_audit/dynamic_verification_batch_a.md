# Batch A 동적 검증 결과

## 검증 범위
- 승인 문구: `BatchA 승인`.
- 실행 목적: P5에서 `dynamic_verification_required=true`로 승격한 9개 항목의 실제 동작 확인.
- 실행 환경: `.venv312/bin/python`, SQLite in-memory isolated test DB, `tests/conftest.py`와 동일한 `ASGITransport`/dependency override 패턴.
- 실행 스크립트: `outputs/full_audit/_tmp/batch_a_dynamic_verification.py`.
- 원본 JSON: `outputs/full_audit/dynamic_verification_batch_a.json`.
- 제품 코드, 기존 테스트, schema, migrations, dependency, public API contract 변경 없음.

## 총괄 결과
- 실행 항목: 9건.
- confirmed gap/bug/policy mismatch: 9건.
- probe error: 0건.
- DB write 검증은 isolated SQLite test DB에서만 수행했다.

## 검증 결과 표
| id | original evidence | 검증 결과 | 동적 증거 | P5 반영 |
|---|---|---|---|---|
| `LA-P0-001` | `app/services/auth_service.py:217` | confirmed_gap | local login은 `next_url=/login?password_reset=required`를 반환했지만 해당 페이지에 change-password form이 없고, reset-required session으로 `/lobby`가 `200`이었다. `/api/auth/change-password`는 `200`으로 동작했다. | P0 유지. reset-required route gate + UI path 필요. |
| `MT-P0-001` | `app/templates/aircraft_control/meeting.html:1031` | confirmed_broken_form_contract | browser-style form submit은 CSRF 없음 `403`, CSRF 포함 form은 Pydantic body mismatch `422`, JSON+CSRF는 `201`과 memo row 1건 생성. | P0 유지. form을 JSON+CSRF fetch로 교체하거나 API form body 지원 필요. |
| `SC-001` | `app/views/system_control.py:85` | confirmed_get_side_effect | GET `/system/periods`가 `200` 후 `close_preview_json=None -> set`, `updated_at=2026-05-01 -> 2026-05-28...`로 변경. audit row는 `0 -> 0`. | P1 유지. GET mutation 제거 또는 explicit preview POST로 이동 필요. |
| `OA-001` | `app/templates/attendance/index.html:242` | confirmed_duplicate_import_error | existing `(user_id=3, date=2026-05-20)` row가 있는 assignment CSV commit=true import가 `500 Internal Server Error`; assignment count는 1 유지, audit count 0. | P1 유지. DB constraint 전 business duplicate handling 필요. |
| `MT-P1-005` | `app/services/meeting_console_service.py:625` | confirmed_duplicate_open_meeting | 동일 payload로 meeting start 2회 모두 `201`; open meeting count 2, audit actions `CREATE`, `CREATE`. | P1 유지. duplicate open meeting policy 구현 필요. |
| `SC-002` | `app/templates/admin/users.html:358` | confirmed_extra_status_audit | metadata-only update `200` 뒤 UI-style reactivate `200`; user는 active 유지, audit actions `UPDATE`, `REACTIVATE`. | P1 유지. status 변경 시에만 reactivate/deactivate 호출 필요. |
| `WF-001` | `app/templates/workshop/ot.html:31` | confirmed_partial_prefill_gap | `/floor/ot?...date=2026-05-29&requested_minutes=180`의 launcher href는 `/ot/new?work_package_id=1&shop_id=2`; href에 `date`/`requested_minutes` 없음. `/ot/new`는 requested date가 아니라 오늘 날짜로 default, requested_minutes field 없음. | P1 유지. RFO-context OT draft 값을 `/ot/new`/`/api/ot`까지 보존하거나 read-only로 재정의 필요. |
| `LM-004` | `app/templates/base.html:318` | confirmed_disabled_nav_click_json_403 | no-shop-access worker의 `/more`는 `aria-disabled="true"`와 `href="/floor/today"`를 동시에 렌더. 직접 click 대상 GET `/floor/today`는 `403 application/json`, body `SHOP_ACCESS_DENIED`. | P1 유지. disabled href 제거/click block/HTML access-denied 필요. |
| `SC-005` | `app/api/notifications.py:149` | confirmed_delivery_without_auditlog | notification test/send 모두 `200`; `NotificationDelivery` 2건 생성, statuses `BLOCKED`, `BLOCKED`; `AuditLog` 0건. | P2 유지. delivery row를 audit-equivalent로 인정할지, `write_audit` 추가할지 결정 필요. |

## 확정된 수정 우선순위
| 우선 | 항목 | 이유 |
|---|---|---|
| 1 | `LA-P0-001`, `MT-P0-001` | P0이며 실제 사용자 flow가 끊기거나 우회된다. |
| 2 | `SC-001`, `OA-001`, `MT-P1-005` | DB 상태/중복/500 오류가 실제로 확인됐다. |
| 3 | `SC-002`, `WF-001`, `LM-004` | UI orchestration과 navigation이 실제로 잘못된 동작을 만든다. |
| 4 | `SC-005` | 감사 정책 결정 후 수정 여부 확정. |

## 다음 승인 필요 사항
- Batch B 제품 정책 결정 필요:
  - reset-required 사용자는 change-password 외 route/API를 막을지.
  - meeting duplicate start는 `409`으로 막을지, existing session을 반환할지.
  - attendance duplicate import는 `skipped/errors`로 보고할지, `409`로 막을지.
  - `/floor/ot`를 actual submit flow로 만들지, prefill launcher/read-only로 낮출지.
  - notification manual/test send에 `write_audit`를 남길지.
- Batch C 또는 P0 수정 승인 전에는 branch 생성 및 product code 수정은 하지 않는다.

## Phase Exit Summary
- 발견 건수: 9건 모두 동적 확인.
- Needs decision 건수: 5건 (`LA-P0-001`, `MT-P1-005`, `OA-001`, `WF-001`, `SC-005`).
- Open Questions 건수: 5건.
- 다음 phase 진입 가능 여부: 가능. 다음 단계는 Batch B 제품 정책 결정 또는 Batch C 정적 P0 수정 승인이다.
