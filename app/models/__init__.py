from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


# Register all models with Base.metadata
from app.models.user import User, Role, user_roles  # noqa: E402, F401
from app.models.reference import Aircraft, WorkPackage, ShopStream  # noqa: E402, F401
from app.models.ot import OtRequest, OtApproval  # noqa: E402, F401
from app.models.audit import AuditLog  # noqa: E402, F401
from app.models.system_config import SystemConfig  # noqa: E402, F401
from app.models.shop import Shop  # noqa: E402, F401
from app.models.user_shop_access import UserShopAccess  # noqa: E402, F401
from app.models.rfo import (  # noqa: E402, F401
    AuthIdentity,
    OperationalPeriod,
    RfoShopVisit,
    RfoTransferRequest,
)
from app.models.rfo_state import (  # noqa: E402, F401
    RfoCheckin,
    RfoCurrentState,
    RfoEvent,
    RfoIssue,
    SupervisorMemo,
    SupervisorMemoLink,
)
from app.models.meeting import ActionItem, MeetingDecision, MeetingSession  # noqa: E402, F401
from app.models.task import TaskItem, TaskSnapshot  # noqa: E402, F401
from app.models.attendance import (  # noqa: E402, F401
    AttendanceEvent,
    ShiftAssignment,
    ShiftSwapRequest,
    ShiftTemplate,
)
from app.models.phase2 import BackgroundJobRun, NotificationDelivery  # noqa: E402, F401
from app.models.tracking import DailyAssignment, WorklogBlock  # noqa: E402, F401
from app.models.ledger import TimeLedgerDaily, LedgerAllocationDaily  # noqa: E402, F401
