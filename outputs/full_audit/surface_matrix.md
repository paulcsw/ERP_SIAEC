# P1 전수 인벤토리 Surface Matrix

생성 시각: 2026-05-28T10:38:36

## 기준
- Route source: FastAPI `app.routes` introspection.
- Template/UI action source: 원본 template scan + Jinja mock-render True/False pass 보조 검증.
- `file`/`line`은 원본 template 기준입니다. rendered output line은 기록하지 않았습니다.

## Route Inventory
- 총 route 수: 194
- 산출물: `outputs/full_audit/route_inventory.json`

## Surface별 Action 수
| Surface | Partial inventory | Entries |
| --- | --- | ---: |
| Aircraft Control | `inventory_aircraft_control.json` | 69 |
| Lobby/Auth | `inventory_lobby_auth.json` | 4 |
| Meeting/TV | `inventory_meeting_tv.json` | 56 |
| Workshop Floor | `inventory_workshop_floor.json` | 35 |
| OT/Attendance | `inventory_ot_attendance.json` | 74 |
| System Control | `inventory_system_control.json` | 68 |
| Legacy/More/Search | `inventory_legacy_more_search.json` | 139 |
| Shared Shell | `inventory_shared_shell.json` | 35 |

## Kind별 Action 수
| Kind | Entries |
| --- | ---: |
| `attribute` | 32 |
| `button` | 233 |
| `fetch` | 32 |
| `form` | 27 |
| `htmx_ajax` | 17 |
| `hx-get` | 33 |
| `link` | 86 |
| `onclick` | 20 |

## Permission Branch 분포
| Branch | Entries |
| --- | ---: |
| `always` | 465 |
| `granted_only` | 15 |

## P2 입력 후보
- 정적 target route 없음 후보: 9건. 상세는 `action_inventory.json`의 `target_route_exists=false`를 확인합니다.
- 빈 target 후보: 53건. P2에서 Dead UI 또는 Read-only justified 여부를 판정합니다.
- Jinja render 실패/부분 파싱 항목: 30건. 상세는 `unparsed_templates.md`.

## 생성 산출물
- `outputs/full_audit/route_inventory.json`
- `outputs/full_audit/action_inventory.json`
- `outputs/full_audit/inventory_aircraft_control.json`
- `outputs/full_audit/inventory_lobby_auth.json`
- `outputs/full_audit/inventory_meeting_tv.json`
- `outputs/full_audit/inventory_workshop_floor.json`
- `outputs/full_audit/inventory_ot_attendance.json`
- `outputs/full_audit/inventory_system_control.json`
- `outputs/full_audit/inventory_legacy_more_search.json`
- `outputs/full_audit/inventory_shared_shell.json`
- `outputs/full_audit/surface_matrix.md`
- `outputs/full_audit/unparsed_templates.md`

## Phase Exit Summary
- 발견 건수: 92
- Needs decision 건수: 0
- Open Questions 건수: 0
- 다음 phase 진입 가능 여부: `yes`
