"""Rule-based HasIssue automation."""
from datetime import date

from app.models.task import TaskSnapshot


def calculate_has_issue(
    *,
    status: str,
    critical_issue: str | None,
    deadline_date: date | None,
    today: date | None = None,
) -> bool:
    if critical_issue and critical_issue.strip():
        return True
    if status == "WAITING":
        return True
    if deadline_date and status != "COMPLETED" and deadline_date < (today or date.today()):
        return True
    return False


def calculate_has_issue_reasons(
    *,
    status: str,
    critical_issue: str | None,
    deadline_date: date | None,
    today: date | None = None,
) -> dict[str, bool]:
    current = today or date.today()
    return {
        "critical_issue": bool(critical_issue and critical_issue.strip()),
        "waiting_status": status == "WAITING",
        "overdue_deadline": bool(
            deadline_date and status != "COMPLETED" and deadline_date < current
        ),
    }


def apply_has_issue_rules(snapshot: TaskSnapshot, *, today: date | None = None) -> bool:
    """Apply override-aware HasIssue calculation to a task snapshot."""
    if snapshot.has_issue_override is not None:
        snapshot.has_issue = snapshot.has_issue_override
    else:
        snapshot.has_issue = calculate_has_issue(
            status=snapshot.status,
            critical_issue=snapshot.critical_issue,
            deadline_date=snapshot.deadline_date,
            today=today,
        )
    return snapshot.has_issue
