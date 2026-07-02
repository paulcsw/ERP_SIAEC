# SIAEC ERP 사용자 매뉴얼

작성 기준일: 2026-05-28  
대상 화면: 최신 SIAEC ERP 화면 캡처 및 2026-05-20 이전 화면 샘플 비교  
작성 목적: 발표 자료, 사용자 교육, 운영 매뉴얼 초안

> 참고: 본 문서는 개발/데모 데이터 기준으로 작성되었습니다. 실제 운영 환경에서는 사용자 권한, 선택한 shop, meeting date, RFO 상태에 따라 표시되는 수치와 메뉴가 달라질 수 있습니다.

## 1. 전체 변화 요약

이전 버전은 `Dashboard`, `Task Manager`, `Data Entry`, `OT Request`, `OT Dashboard`, `RFO Detail`처럼 기능별 화면이 병렬로 배치된 구조였습니다. 최신 버전은 실제 운영 흐름에 맞춰 화면이 재구성되었습니다.

가장 큰 변화는 다음과 같습니다.

1. 사용자는 먼저 `Lobby`에서 운영 범위(parent shop)를 선택합니다.
2. 메인 화면은 기존 Dashboard 중심이 아니라 `Aircraft Control` 중심으로 바뀌었습니다.
3. RFO와 task 상태는 항공기 단위로 묶여 `Aircraft Board`와 `Meeting Console`에서 판단하도록 정리되었습니다.
4. 현장 업무는 `Workshop Floor` 메뉴로 분리되었습니다.
5. OT는 단순 요청/대시보드뿐 아니라 RFO, shop, technician context를 함께 보는 구조로 확장되었습니다.
6. 모바일 Data Entry 화면이 추가되어 현장 작업자가 항공기 선택, 작업 선택, 빠른 업데이트를 작은 화면에서 처리할 수 있습니다.
7. 관리자 기능은 `System Control` 영역으로 정리되었습니다.

## 2. 이전 화면 대비 변경점

| 이전 화면 | 최신 대응 화면 | 주요 변화 | 사용자 영향 |
| --- | --- | --- | --- |
| `01-dashboard.png` Dashboard | `02-lobby-scope-selection.jpg`, `03-aircraft-board.jpg`, `04-meeting-console.jpg` | 기존 통합 Dashboard가 운영 범위 선택, 항공기 리스크 모니터링, 회의 진행 화면으로 분리되었습니다. | 처음 접속하면 바로 KPI를 보는 대신, 먼저 담당 범위를 선택한 뒤 Aircraft Control로 들어갑니다. |
| `02-task-manager.png` Task Manager | `06-task-manager.jpg` Task Manager | 핵심 구조는 유지되며, shop/supervisor/date/airline/aircraft/RFO/status 필터와 `Table`, `Kanban`, `Aircraft-RFO` 보기 전환이 유지됩니다. | 관리자는 기존처럼 task 생성, 배포, 조회, 감사 추적을 처리할 수 있습니다. |
| `03-data-entry-selected.png` Data Entry | `07b-data-entry-selected.jpg`, `15-mobile-aircraft-list.jpg`, `16-mobile-task-list.jpg`, `17-mobile-quick-update.jpg` | 데스크톱 Data Entry는 유지되고, `NEW`, `NEEDS UPDATE`, issue 표시가 더 강조되었습니다. 모바일 전용 흐름이 추가되었습니다. | 현장 작업자는 모바일에서 항공기 선택 → 작업 선택 → 상태/MH 업데이트를 빠르게 처리할 수 있습니다. |
| `05-ot-request.png` OT Request | `18-floor-ot-request.jpg`, `19-ot-new-request.jpg`, `10-ot-requests.jpg` | 일반 OT 신청 화면은 유지되고, RFO context가 붙은 Workshop Floor OT Request가 추가되었습니다. | OT 신청 시 항공기, RFO, shop context를 함께 기록할 수 있어 승인자가 판단하기 쉬워졌습니다. |
| `08-ot-dashboard.png` OT Dashboard | `11-manpower-ot-risk.jpg` Manpower / OT Risk | 화면 내용은 유사하지만 메뉴 위치가 `Aircraft Control > Manpower / OT Risk`로 이동했습니다. | OT를 독립 통계가 아니라 aircraft/RFO 운영 리스크의 일부로 보게 됩니다. |
| `14-rfo-detail-selected.png` RFO Detail | `03-aircraft-board.jpg`, `04-meeting-console.jpg`, `05-rfo-detail.jpg` | 단독 RFO 분석 화면 중심에서 항공기 board와 meeting decision context 중심으로 이동했습니다. | RFO 상태는 항공기 리스크, 회의 agenda, transfer/issue/deadline/manpower decision 안에서 확인합니다. |

## 3. 최신 화면 구조

최신 좌측 메뉴는 다음 운영 영역으로 정리되어 있습니다.

| 영역 | 목적 | 대표 화면 |
| --- | --- | --- |
| Aircraft Control | 항공기/RFO 리스크 모니터링, 회의 agenda, transfer/issue/deadline/manpower decision | Aircraft Board, Meeting Console, Issue & Transfer Queue, Manpower / OT Risk, Archive / History |
| Workshop Floor | 당일 출근, 배정, check-in, 현장 OT 요청, attendance 관리 | Today Board, Workshop Check-in, Assignment Exceptions, OT Request, Attendance |
| System Control | 사용자, 권한, shop, 기준정보, 설정, 알림, audit 관리 | People & Roles, Shops / Teams / Access, Aircraft & RFO Master Data, Period Close / Archive, Settings / UI Options, Notifications, Audit / Maintenance |
| Tasks | task 생성, 배포, 업데이트 | Task Manager, Data Entry |

## 4. 로그인 및 운영 범위 선택

### 4.1 로그인

최신 로그인 화면은 단순한 인증 진입점입니다.

![Login](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/01-login.jpg)

사용 방법:

1. 로그인 페이지에서 계정 정보를 입력합니다.
2. 인증이 완료되면 Lobby 화면으로 이동합니다.
3. 로그인한 사용자의 역할에 따라 표시되는 메뉴와 데이터 범위가 달라집니다.

### 4.2 Lobby에서 운영 범위 선택

이전 버전은 Dashboard로 바로 진입했지만, 최신 버전은 먼저 운영 범위를 선택합니다.

![Lobby](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/02-lobby-scope-selection.jpg)

사용 방법:

1. `Select operating scope`에서 담당 parent shop을 확인합니다.
2. 예: `CIS - Aircraft Control`.
3. 카드의 화살표 또는 `Open board` 영역을 선택합니다.
4. 선택한 scope가 이후 Aircraft Board와 Workshop Floor 화면의 기준이 됩니다.

## 5. Aircraft Control 사용법

### 5.1 Aircraft Board

Aircraft Board는 최신 버전의 핵심 시작 화면입니다. 이전 Dashboard가 전사 KPI를 한 화면에 보여줬다면, Aircraft Board는 항공기 단위로 리스크와 RFO 상태를 판단하는 화면입니다.

![Aircraft Board](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/03-aircraft-board.jpg)

화면 구성:

| 영역 | 설명 |
| --- | --- |
| Since Yesterday | 어제 이후 새로 발생한 critical, blocker, resolved, no update 항목을 요약합니다. |
| Aircraft fleet | 항공기별 risk level, RFO status, man-hours, issue 상태를 카드 형태로 표시합니다. |
| Filter chips | `All`, `Critical`, `High`, `Watch`, `Normal`로 항공기를 빠르게 필터링합니다. |
| Monitor / Prep agenda | 실시간 모니터링과 회의 준비 모드 사이를 전환합니다. |

사용 방법:

1. Lobby에서 scope를 선택하면 Aircraft Board로 이동합니다.
2. `Since Yesterday` 카드에서 긴급 변화가 있는지 먼저 확인합니다.
3. `Aircraft fleet`에서 critical/high/watch 항공기를 우선 검토합니다.
4. 특정 항공기 카드에서 RFO progress, blocker, MH 초과 여부를 확인합니다.
5. 회의 준비가 필요하면 우측 상단의 `Prep agenda` 또는 `Meeting Console`로 이동합니다.

이전 Dashboard와의 차이:

- 이전 Dashboard는 Active Tasks, OT Pending, RFO Progress, OT Approval Pipeline을 한 페이지에 배치했습니다.
- 최신 Aircraft Board는 운영 회의에서 바로 의사결정할 수 있도록 항공기 risk와 RFO 상태를 앞에 둡니다.
- OT와 manpower risk는 별도 화면인 `Manpower / OT Risk`로 분리되었습니다.

### 5.2 Meeting Console

Meeting Console은 최신 버전에 새로 강화된 회의 운영 화면입니다. 항공기별 리스크 agenda를 기반으로 회의를 시작하고, decision을 남기고, TV 화면과 summary를 생성할 수 있습니다.

![Meeting Console](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/04-meeting-console.jpg)

화면 구성:

| 영역 | 설명 |
| --- | --- |
| Risk-ordered agenda | 회의에서 검토할 항공기를 risk 순서로 표시합니다. |
| Aircraft detail panel | 선택한 항공기의 MH, OT, variance, overdue 상태를 보여줍니다. |
| RFO list | 선택 항공기에 연결된 RFO를 priority 순서로 보여줍니다. |
| Decision panel | transfer, issue, deadline, manpower, status decision을 입력합니다. |
| Meeting controls | `Start Meeting`, `Generate Summary`, `Preview TV`, `Open TV display`를 제공합니다. |

사용 방법:

1. `Aircraft Control > Meeting Console`로 이동합니다.
2. 상단의 risk-ordered agenda에서 첫 번째 항공기부터 검토합니다.
3. 선택 항공기의 MH/OT/variance와 RFO 목록을 확인합니다.
4. 우측 Decision Panel에서 decision type을 선택합니다.
5. 필요한 quick action을 선택합니다.
   - `Accept Transfer`
   - `Reject Transfer`
   - `Request Transfer`
6. 항공기별 검토가 끝나면 reviewed 상태로 넘깁니다.
7. 회의 종료 후 `Generate Summary`로 회의 요약을 생성합니다.
8. 현장 공유가 필요하면 `Preview TV` 또는 `Open TV display`를 사용합니다.

운영 팁:

- agenda는 risk 순서로 배치되므로 위에서부터 검토하면 됩니다.
- keyboard shortcut 안내가 하단에 표시되므로 반복 회의에서는 키보드로 빠르게 진행할 수 있습니다.
- decision은 회의 중 발생한 판단 근거를 남기는 용도로 사용합니다.

### 5.3 RFO 확인 방식의 변화

이전 버전에는 RFO Detail 화면이 단독 분석 페이지처럼 제공되었습니다.

![Previous RFO Detail](/Users/paul/Downloads/meeting_ops_screens/14-rfo-detail-selected.png)

최신 버전에서는 RFO가 독립 화면 하나에 고립되지 않고, Aircraft Board와 Meeting Console 안에서 항공기 리스크와 함께 다뤄집니다.

![Current RFO Context](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/05-rfo-detail.jpg)

변경 의미:

- RFO의 task completion, blocker, MH 상태는 항공기 운영 리스크의 일부로 취급됩니다.
- 회의 중 RFO를 보면서 transfer, issue, deadline, manpower decision을 바로 남길 수 있습니다.
- 발표 시에는 "RFO Detail이 사라졌다"가 아니라 "RFO 판단이 Aircraft Control workflow 안으로 들어갔다"고 설명하는 것이 좋습니다.

## 6. Task Manager 사용법

Task Manager는 task를 생성, 배포, 조회, 감사 추적하는 관리자/슈퍼바이저용 화면입니다. 이전 버전의 핵심 구조는 유지되었고, 최신 화면에서는 operational navigation과 필터 체계가 더 정리되었습니다.

![Task Manager](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/06-task-manager.jpg)

주요 기능:

| 기능 | 설명 |
| --- | --- |
| Init Week | 선택한 주차의 task snapshot을 초기화하거나 carry-over합니다. |
| Import RFO | RFO 기준 데이터를 task 관리 화면으로 가져옵니다. |
| Create & Assign | 신규 task를 생성하고 담당자를 배정합니다. |
| Filters | shop, supervisor, date, airline, aircraft, RFO, status로 task를 좁혀 봅니다. |
| View modes | `Table`, `Kanban`, `Aircraft-RFO` 보기로 전환합니다. |
| Export CSV | 현재 목록을 CSV로 내보냅니다. |
| Audit | 변경 이력을 확인합니다. |

사용 방법:

1. `Tasks > Task Manager`로 이동합니다.
2. 상단에서 기준 날짜와 shop/RFO/status를 선택합니다.
3. 검색창에 aircraft reg, RFO, task keyword를 입력해 목록을 좁힙니다.
4. 상태 바에서 전체 task의 상태 분포와 총 MH를 확인합니다.
5. task 행을 확인하여 담당자, status, MH, deadline을 점검합니다.
6. 신규 배포가 필요하면 `Create & Assign`을 선택합니다.
7. 주차 carry-over가 필요하면 `Init Week`를 사용합니다.
8. 보고/검토가 필요하면 `Export CSV` 또는 `Audit`을 사용합니다.

이전 화면과의 차이:

- 기존 Task Manager 화면은 별도 `TASKS` 메뉴 아래에 배치되었습니다.
- 최신 버전에서는 운영 화면 구조가 Aircraft Control / Workshop Floor 중심으로 바뀌었지만, Task Manager 기능 자체는 유지됩니다.
- `Aircraft-RFO` 보기 전환이 명확해져 항공기/RFO 단위 검토가 쉬워졌습니다.

## 7. Data Entry 사용법

Data Entry는 현장 업데이트용 화면입니다. 작업자는 자신에게 할당된 task를 보고, 상태와 누적 MH, issue, remark를 갱신합니다.

### 7.1 데스크톱 Data Entry

![Data Entry Selected](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/07b-data-entry-selected.jpg)

주요 화면 구성:

| 영역 | 설명 |
| --- | --- |
| Left aircraft panel | 선택 가능한 aircraft와 task 수를 표시합니다. |
| Week selector | 조회할 meeting date/week를 선택합니다. |
| Search / status filters | aircraft, task, status, issue, new 상태로 필터링합니다. |
| Task list | 선택 aircraft의 task를 카드 형태로 보여줍니다. |
| Add Task | 선택 aircraft에 신규 task를 추가합니다. |
| Task row action | 우측 화살표로 상세/업데이트 화면에 진입합니다. |

사용 방법:

1. `Data Entry` 화면으로 이동합니다.
2. 기준 날짜를 선택합니다.
3. 좌측 aircraft 목록에서 작업할 aircraft를 선택합니다.
4. 우측 task list에서 `NEW`, `NEEDS UPDATE`, issue 표시가 있는 항목을 우선 확인합니다.
5. task를 선택해 상태, MH, 담당자, issue, remark를 업데이트합니다.
6. 신규 작업이 필요하면 `Add Task`를 선택합니다.

이전 화면과의 차이:

- 이전 Data Entry는 좌측 aircraft 목록과 우측 task 목록 구조가 이미 있었습니다.
- 최신 버전은 `NEEDS UPDATE`, `NEW`, issue warning을 더 명확히 보여줍니다.
- 모바일 전용 Data Entry가 추가되어 현장 사용성이 크게 개선되었습니다.

### 7.2 모바일 Data Entry

모바일 화면은 현장 작업자가 작은 화면에서 빠르게 업데이트하도록 설계되었습니다.

#### 7.2.1 Aircraft list

![Mobile Aircraft List](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/15-mobile-aircraft-list.jpg)

사용 방법:

1. 모바일에서 Data Entry를 엽니다.
2. 기준 날짜를 선택합니다.
3. 검색 또는 status chip으로 aircraft를 필터링합니다.
4. 작업할 aircraft를 선택합니다.

#### 7.2.2 Task list

![Mobile Task List](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/16-mobile-task-list.jpg)

사용 방법:

1. aircraft를 선택하면 해당 aircraft의 task 목록이 표시됩니다.
2. `NEEDS UPDATE`, `NEW`, issue가 있는 task를 우선 확인합니다.
3. task 제목을 선택해 Quick Update로 이동합니다.

#### 7.2.3 Quick Update

![Mobile Quick Update](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/17-mobile-quick-update.jpg)

사용 방법:

1. status를 `Not Started`, `In Progress`, `Waiting`, `Completed` 중 선택합니다.
2. 누적 MH를 `-`, `+`, 숫자 입력으로 조정합니다.
3. 필요 시 worker, deadline, remarks, issue category/detail을 수정합니다.
4. 연속 작업이면 `Save & Next`, 단일 저장이면 `Save`를 선택합니다.

운영 팁:

- MH는 주간 delta가 아니라 누적 MH 기준으로 입력합니다.
- `Waiting` 또는 issue 상태를 선택할 때는 remark와 issue detail을 함께 남기는 것이 좋습니다.
- 현장 회의 전에는 `NEEDS UPDATE` 항목부터 정리하면 Meeting Console의 리스크가 더 정확해집니다.

## 8. Workshop Floor 사용법

Workshop Floor는 당일 현장 운영을 보는 영역입니다. 이전 버전의 주 메뉴에는 별도 Workshop Floor 그룹이 없었지만, 최신 버전에서는 attendance, check-in, assignment, OT request가 현장 흐름으로 묶였습니다.

### 8.1 Today Board

![Today Board](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/08-today-board.jpg)

주요 기능:

| 기능 | 설명 |
| --- | --- |
| Attendance rate | 당일 출근률을 표시합니다. |
| Available vs assigned capacity | 가용 인력과 배정된 capacity를 비교합니다. |
| RFO status distribution | active, waiting, needs update 상태를 요약합니다. |
| Issue / waiting highlight | 당일 handover에서 막힐 수 있는 issue를 보여줍니다. |
| Workshop Check-in | check-in 화면으로 이동합니다. |
| Assignment Exceptions | 배정 예외 화면으로 이동합니다. |
| TV mode | 현장 모니터 표시용 화면으로 전환합니다. |

사용 방법:

1. `Workshop Floor > Today Board`로 이동합니다.
2. attendance, capacity, RFO status, issue/waiting highlight를 확인합니다.
3. 출근/배정 데이터가 비어 있거나 맞지 않으면 `Workshop Check-in`으로 이동합니다.
4. 배정 문제가 있으면 `Assignment Exceptions`를 확인합니다.
5. 현장 모니터에 띄울 때는 `TV mode`를 사용합니다.

### 8.2 Workshop Check-in

![Workshop Check-in](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/09-workshop-check-in.jpg)

사용 목적:

- 당일 technician 출근, 결근, leave, training 상태를 관리합니다.
- Today Board의 capacity와 assigned technician 계산에 영향을 줍니다.

기본 사용 순서:

1. 날짜와 shop을 확인합니다.
2. technician별 출근 상태를 갱신합니다.
3. leave/no-show/training 항목을 정확히 반영합니다.
4. 저장 후 Today Board로 돌아가 capacity가 갱신되었는지 확인합니다.

### 8.3 Workshop Floor OT Request

최신 버전에는 RFO context를 포함하는 OT draft 화면이 추가되었습니다.

![Floor OT Request](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/18-floor-ot-request.jpg)

사용 방법:

1. `Workshop Floor > OT Request`로 이동합니다.
2. aircraft, RFO, current shop을 확인하거나 입력합니다.
3. OT 날짜, 시작 시간, 종료 시간을 입력합니다.
4. reason을 선택합니다.
5. technician candidate가 표시되면 대상자를 확인합니다.
6. 하단의 OT warning policy를 확인합니다.
7. `Submit OT Request`를 선택합니다.

이전 OT Request와의 차이:

- 이전 화면은 일반적인 OT 신청 form과 technician roster 중심이었습니다.
- 최신 Workshop Floor OT Request는 aircraft, RFO, shop context를 먼저 붙입니다.
- OT가 단순 근무시간 신청이 아니라 RFO 운영 리스크와 연결됩니다.

## 9. OT 사용법

### 9.1 New Overtime Request

일반 OT 신청 화면은 최신 버전에도 유지됩니다.

![New OT Request](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/19-ot-new-request.jpg)

사용 방법:

1. OT date를 선택합니다.
2. workshop을 확인합니다.
3. RFO No.가 있으면 선택합니다.
4. start/end 시간을 입력하면 duration이 자동 계산됩니다.
5. reason을 선택합니다.
6. justification에 OT 사유를 입력합니다.
7. Technician Roster에서 대상자를 선택합니다.
8. 우측 Live Summary와 Monthly OT 사용량을 확인합니다.
9. 제출하면 2-stage workflow가 시작됩니다.

승인 흐름:

1. `PENDING`: 신청 완료, supervisor 1차 검토 대기
2. `ENDORSED`: supervisor endorse 완료, admin 승인 대기
3. `APPROVED`: admin 최종 승인 완료

주의 사항:

- 월 72h limit을 초과하면 제출이 제한될 수 있습니다.
- approval 전에 pending/endorsed 상태의 요청도 월간 사용량 판단에 포함됩니다.
- self-endorse/self-approve는 허용되지 않습니다.

### 9.2 OT Requests 목록

![OT Requests](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/10-ot-requests.jpg)

사용 방법:

1. `OT Requests` 화면에서 전체 OT 요청을 확인합니다.
2. 검색창에 worker, reason, RFO, OT ID를 입력합니다.
3. 날짜 범위와 status를 선택해 필터링합니다.
4. `1st (SUP)`와 `2nd (ADMIN)` 열에서 승인 단계를 확인합니다.
5. 필요 시 `Export CSV`로 목록을 추출합니다.

### 9.3 Manpower / OT Risk

이전 `OT Dashboard`는 최신 버전에서 `Aircraft Control > Manpower / OT Risk`로 이동했습니다.

![Manpower OT Risk](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/11-manpower-ot-risk.jpg)

주요 기능:

| 영역 | 설명 |
| --- | --- |
| Total OT Hours | 선택 월/팀의 전체 OT 시간 |
| Approved | 승인 완료된 OT 시간 |
| Pending/Endorsed | 승인 대기 중인 OT 시간 |
| Avg Turnaround | 평균 처리 시간 |
| Individual Monthly OT vs 72h Limit | 개인별 월간 72h limit 대비 사용량 |
| Approval Pipeline | submitted, endorsed, approved 흐름 |
| OT by Reason Code | reason code별 OT 분포 |
| Weekly OT Trend | 주차별 OT 추세 |

사용 방법:

1. 월과 팀을 선택합니다.
2. 개인별 OT 사용률을 확인합니다.
3. 50% 미만, 70% 이상, limit 근접자를 색상으로 구분합니다.
4. Pending/Endorsed가 과도하게 쌓였는지 Approval Pipeline을 확인합니다.
5. Reason Code와 weekly trend를 통해 반복 발생 원인을 파악합니다.

이전 OT Dashboard와의 차이:

- 수치와 분석 목적은 유지됩니다.
- 메뉴 위치가 Overtime 독립 영역에서 Aircraft Control의 manpower risk 영역으로 이동했습니다.
- OT를 항공기/RFO 운영 리스크와 함께 보는 구조로 바뀌었습니다.

## 10. System Control 사용법

System Control은 관리자용 영역입니다.

### 10.1 People & Roles

![People Roles](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/12-people-roles.jpg)

사용 목적:

- 사용자 목록 조회
- employee number, name, email, team 확인
- role 및 활성 상태 관리

### 10.2 Shops / Teams / Access

![Shops Access](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/13-shops-access.jpg)

사용 목적:

- parent shop과 child workshop 구조 확인
- 사용자별 shop access 관리
- VIEW, EDIT, MANAGE 권한 부여
- attendance team code 관리

권한 기준:

| 권한 | 의미 |
| --- | --- |
| VIEW | 조회 가능 |
| EDIT | 현장 업데이트 가능 |
| MANAGE | task 생성, 배정, correction 등 관리 가능 |
| ADMIN | shop access 제한을 우회하는 global 권한 |

### 10.3 Settings / UI Options

![System Settings](/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/14-system-settings.jpg)

사용 목적:

- 시스템 설정값 확인/수정
- UI 옵션 관리
- notification 상태 확인
- background job run 상태 확인

## 11. 역할별 권장 사용 흐름

### 11.1 Admin

1. 로그인
2. Lobby에서 운영 scope 선택
3. Aircraft Board에서 전체 리스크 확인
4. Meeting Console에서 회의 준비 및 decision review
5. Manpower / OT Risk에서 OT limit과 approval backlog 확인
6. Task Manager에서 task 생성/배포/audit
7. System Control에서 사용자, shop, 설정 관리

### 11.2 Supervisor / Meeting Manager

1. Lobby에서 담당 scope 선택
2. Aircraft Board에서 critical/high/watch aircraft 확인
3. Data Entry 업데이트 상태와 `NEEDS UPDATE` 항목 확인
4. Meeting Console에서 risk agenda 순서대로 review
5. transfer/issue/deadline/manpower decision 기록
6. 회의 후 summary 생성
7. Workshop Floor Today Board에서 현장 follow-up 확인

### 11.3 Workshop Lead

1. Today Board에서 당일 attendance/capacity/RFO issue 확인
2. Workshop Check-in에서 출근 상태 정리
3. Assignment Exceptions에서 배정 예외 확인
4. Data Entry에서 현장 task 상태 업데이트
5. 필요 시 Workshop Floor OT Request로 RFO-context OT 신청

### 11.4 Technician / Worker

1. 모바일 Data Entry 접속
2. 날짜 선택
3. aircraft 선택
4. task 선택
5. status와 누적 MH 업데이트
6. issue가 있으면 issue category/detail과 remarks 입력
7. Save 또는 Save & Next 선택

## 12. 발표용 설명 흐름

발표에서는 아래 순서로 보여주면 변화가 자연스럽게 전달됩니다.

1. 이전 Dashboard를 보여주며 "기존에는 여러 KPI가 한 화면에 모여 있었다"고 설명합니다.
2. 최신 Lobby를 보여주며 "이제 사용자는 먼저 운영 범위를 선택한다"고 설명합니다.
3. Aircraft Board를 보여주며 "메인 화면은 aircraft-first risk board로 바뀌었다"고 설명합니다.
4. Meeting Console을 보여주며 "회의 중 decision까지 같은 화면에서 남긴다"고 설명합니다.
5. Task Manager를 보여주며 "task 생성/배포/audit 기능은 유지된다"고 설명합니다.
6. Data Entry와 모바일 Quick Update를 보여주며 "현장 업데이트가 더 빨라졌다"고 설명합니다.
7. Today Board와 Workshop Floor OT Request를 보여주며 "현장 운영과 OT가 RFO context로 연결된다"고 설명합니다.
8. Manpower / OT Risk를 보여주며 "OT dashboard는 aircraft operation risk 안으로 들어왔다"고 설명합니다.
9. System Control을 보여주며 "권한과 기준정보는 별도 관리 영역에서 통제한다"고 설명합니다.

## 13. 화면별 빠른 색인

### 최신 화면

| 번호 | 화면 | 파일 |
| --- | --- | --- |
| 01 | Login | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/01-login.jpg` |
| 02 | Lobby scope selection | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/02-lobby-scope-selection.jpg` |
| 03 | Aircraft Board | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/03-aircraft-board.jpg` |
| 04 | Meeting Console | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/04-meeting-console.jpg` |
| 05 | RFO context / Aircraft Board link | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/05-rfo-detail.jpg` |
| 06 | Task Manager | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/06-task-manager.jpg` |
| 07 | Data Entry empty state | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/07-data-entry.jpg` |
| 07b | Data Entry selected aircraft | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/07b-data-entry-selected.jpg` |
| 08 | Today Board | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/08-today-board.jpg` |
| 09 | Workshop Check-in | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/09-workshop-check-in.jpg` |
| 10 | OT Requests | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/10-ot-requests.jpg` |
| 11 | Manpower / OT Risk | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/11-manpower-ot-risk.jpg` |
| 12 | People & Roles | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/12-people-roles.jpg` |
| 13 | Shops / Teams / Access | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/13-shops-access.jpg` |
| 14 | Settings / UI Options | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/14-system-settings.jpg` |
| 15 | Mobile aircraft list | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/15-mobile-aircraft-list.jpg` |
| 16 | Mobile task list | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/16-mobile-task-list.jpg` |
| 17 | Mobile quick update | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/17-mobile-quick-update.jpg` |
| 18 | Workshop Floor OT Request | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/18-floor-ot-request.jpg` |
| 19 | New Overtime Request | `/Users/paul/Documents/SIAEC_ERP/outputs/screenshots_2026-05-28/19-ot-new-request.jpg` |

### 이전 화면

| 번호 | 화면 | 파일 |
| --- | --- | --- |
| 01 | Dashboard | `/Users/paul/Downloads/meeting_ops_screens/01-dashboard.png` |
| 02 | Task Manager | `/Users/paul/Downloads/meeting_ops_screens/02-task-manager.png` |
| 03 | Data Entry selected | `/Users/paul/Downloads/meeting_ops_screens/03-data-entry-selected.png` |
| 05 | OT Request | `/Users/paul/Downloads/meeting_ops_screens/05-ot-request.png` |
| 08 | OT Dashboard | `/Users/paul/Downloads/meeting_ops_screens/08-ot-dashboard.png` |
| 14 | RFO Detail selected | `/Users/paul/Downloads/meeting_ops_screens/14-rfo-detail-selected.png` |

## 14. 용어 정리

| 용어 | 의미 |
| --- | --- |
| Aircraft Board | 항공기별 RFO, issue, MH, risk 상태를 보는 최신 메인 운영 화면 |
| Meeting Console | 회의 중 risk agenda를 검토하고 decision을 남기는 화면 |
| RFO | work package / repair flow object를 나타내는 운영 단위 |
| Task Snapshot | 특정 meeting date 기준의 task 상태 |
| MH | Man-hours. 최신 Data Entry에서는 누적 MH 기준으로 관리 |
| Needs Update | 일정 시간 이상 supervisor 업데이트가 없어 확인이 필요한 상태 |
| New | 새로 배포되었거나 아직 현장 업데이트가 없는 task |
| Issue / Waiting | material, paper work, engineering, manpower 등으로 진행이 막힌 상태 |
| 2-stage OT approval | Supervisor endorse 후 Admin approve로 이어지는 OT 승인 흐름 |
| 72h limit | Employment Act Part IV 기준의 월간 OT limit 관리 기준 |

