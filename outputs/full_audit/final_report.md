# SIAEC ERP 전체 기능 정밀 감사 최종 보고서

작성일: 2026-07-02
브랜치: `codex/audit-fixes-20260701`

## 결론

v4 감사 플랜 기준으로 전수 inventory, dead UI 정적 감사, surface별 심층 감사, backend traceability, fix backlog 확정, 승인된 fix batch 적용까지 완료했다.

원본 `fix_backlog.md`의 총 33개 항목은 모두 구현, 계약 정리, read-only 명시, 테스트 보강 중 하나로 처리되었다. 남은 backlog 항목은 0건이다.

## 범위와 원칙

- 감사 및 수정 기준 런타임: `.venv312/bin/python`
- 감사 산출물 위치: `outputs/full_audit/`
- DB schema, migrations, dependency 변경 없음.
- public URL 제거 없음. Batch C-2에서는 shadow duplicate route만 제거하고 canonical owner를 고정했다.
- `outputs/handover/`는 기존 untracked 산출물로 보고 수정하지 않았다.

## 기준선 대비 최종 상태

| 항목 | P0 기준선 | 최종 상태 | 비고 |
| --- | ---: | ---: | --- |
| 전체 route 수 | 194 | 190 | Batch C-2에서 duplicate/shadow GET route 4개 제거 |
| SSR GET UI route 수 | 68 | 64 | shadow route 제거에 따른 의도된 감소 |
| template 수 | 55 | 55 | 변화 없음 |
| enforced route expectation | - | 18 | `/notifications`를 current compose route로 고정 |

## Backlog 처리 현황

| Batch | 완료 항목 | 결과 |
| --- | --- | --- |
| P0 blocker fix | `LA-P0-001`, `MT-P0-001`, `AC-P0-001`, `AC-P0-002`, `AC-P0-003` | reset-required gate, memo import, Aircraft inert/mock controls 정리 |
| Aircraft risk display follow-up | `AC-P1-006` | risk/status/disclosure acceptance failure 정리 |
| Dynamic proof fix | `SC-001`, `MT-P1-005`, `OA-001`, `SC-002`, `SC-005`, `LM-004`, `WF-001` | isolated pytest fixture 기준 write/read/audit/guard 검증 |
| P1 UI/state fix | `AC-P1-005`, `MT-P1-002`, `MT-P1-003`, `MT-P1-004` | static sample, meeting scratchpad, RFO-linked action contract 정리 |
| P2/P3 cleanup fix | `LM-003`, `LM-005`, `LM-006`, `SC-006` | account context, pagination disabled reason, logout test, KPI label 정리 |
| WF-003 coverage | `WF-003` | keep-warning write의 audit/event/period-lock acceptance 보강 |
| Aircraft filter fix | `AC-P1-004` | visible filter UI를 `/control/aircraft` GET query contract와 연결 |
| Batch C-1 Product/UX Safe Fix | `LA-P1-002`, `LA-P2-003`, `LA-P2-004`, `MT-P2-006`, `OA-002`, `SC-003`, `SC-004` | lobby/login, Meeting TV, OT/Admin modal, notification config read-only 정리 |
| Batch C-2 Public Route Contract Cleanup | `LM-001`, `LM-002`, `WF-002` | `/notifications`, `/system/*`, `/floor/assignments` canonical route owner 정리 |

## 최종 집계

- 원본 backlog 총계: 33건.
- 완료: 33건.
- 잔여: 0건.
- Needs decision: 0건.
- Open Questions: 0건.
- Dynamic verification required 잔여: 0건.
- P0 blocker 잔여: 0건.

## 최신 계약 검증

| Command | Result |
| --- | --- |
| `.venv312/bin/python scripts/verify_route_contract.py --phase P8 --json` | `ok=true`, `route_count=190`, `enforced_expectation_count=18`, `pending_expectation_count=0` |
| `.venv312/bin/python scripts/verify_ui_contract.py --phase P8 --json` | `ok=true`, `html_get_route_count=64`, `due_ui_route_count=18`, `template_file_count=55` |
| `git diff --check` | 통과 |

## 최근 전체 검증

Batch C-2 완료 시점의 전체 검증 결과는 다음과 같다.

| Command | Result |
| --- | --- |
| `.venv312/bin/python -m pytest tests/acceptance -q` | `236 passed` |
| `.venv312/bin/python -m pytest -q --ignore=outputs/handover` | `769 passed, 3 skipped` |

`outputs/handover/` 아래에는 별도 복사본 테스트 트리가 있어 plain `.venv312/bin/python -m pytest -q`는 import mismatch 위험이 있었다. 후속 handover 처리 결정으로 `outputs/handover/`는 `.gitignore`와 pytest `norecursedirs`에 추가되어, 이제 plain 전체 pytest에서도 복사본 테스트 트리를 수집하지 않는다.

## 남은 리스크와 운영 메모

- route contract에는 아직 `/dashboard`, `/tasks`, `/tasks/entry`, `/rfo`, `/admin`, `/stats/ot` legacy prefix warning이 남아 있다. 이는 현재 실패가 아니라 compatibility/redirect proof 대상으로 남은 경고다.
- `/notifications`는 더 이상 legacy warning 대상이 아니며, `More/Notifications` compose route로 canonical expectation에 포함되었다.
- Batch C-2의 route 수 감소는 기능 제거가 아니라 shadow duplicate owner 제거 결과다.
- `fix_backlog.md` 원본 표는 감사 원본으로 보존했다. 완료 상태는 배치 보고서들과 이 최종 보고서에서 확정한다.
- `outputs/handover/`는 repo에 커밋하지 않는 로컬 인수인계 아카이브로 보존한다. 파일은 삭제하지 않고 git/pytest 기본 범위에서 제외한다.

## 다음 단계 제안

1. 이 최종 보고서를 리뷰한다.
2. 문제가 없으면 `outputs/full_audit/final_report.md`를 commit으로 고정한다.
3. 이후에는 PR/배포 전 검증 묶음으로 `tests/acceptance`와 전체 pytest를 재실행한다.

## Phase Exit Summary

- 발견 건수: 신규 0건.
- 해결 건수: 33건.
- Needs decision 건수: 0건.
- Open Questions 건수: 0건.
- 다음 phase 진입 가능 여부: 가능. v4 감사와 승인된 fix backlog 처리는 완료 상태이며, 남은 작업은 최종 보고서 리뷰/commit 및 PR 또는 배포 전 검증이다.
