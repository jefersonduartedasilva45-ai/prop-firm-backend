"""
PropDesk OS — Pydantic schemas para request/response.
"""

from datetime import date, datetime, time
from enum import Enum
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


# ── Enums ──────────────────────────────────────────────────────

class TraderPhase(str, Enum):
    FASE1 = "FASE1"
    FASE2 = "FASE2"
    SUSPENDED = "SUSPENDED"
    DISQUALIFIED = "DISQUALIFIED"


class KYCStatus(str, Enum):
    NOT_SUBMITTED = "not_submitted"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    RESUBMISSION_REQUIRED = "resubmission_required"


class ContractStatus(str, Enum):
    ACTIVE = "active"
    PASSED = "passed"
    VIOLATED_DD_DAILY = "violated_dd_daily"
    VIOLATED_DD_MAX = "violated_dd_max"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class PayoutMethod(str, Enum):
    PIX = "PIX"
    WIRE = "WIRE"
    USDT = "USDT"
    OTHER = "OTHER"


class PayoutStatus(str, Enum):
    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    PROCESSING = "processing"
    PAID = "paid"
    REJECTED = "rejected"


class ViolationType(str, Enum):
    DAILY = "daily"
    MAX_TRAILING = "max_trailing"


class TaskPriority(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    CANCELLED = "cancelled"


class EmailCategory(str, Enum):
    VIOLATION_DD = "VIOLACAO-DD"
    PAYOUT_REQUEST = "PAYOUT"
    KYC_DOCS = "KYC-DOCS"
    SLIPPAGE = "SLIPPAGE"
    RULES_FAQ = "REGRAS-FAQ"
    CONTRACT_PHASE = "CONTRATO-FASE"
    DISPUTE = "DISPUTA"
    OTHER = "OUTRO"


class UrgencyLevel(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ImpactLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class UserRole(str, Enum):
    ADMIN = "admin"
    MANAGER = "manager"
    VIEWER = "viewer"


# ── Auth ───────────────────────────────────────────────────────

class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=6)
    full_name: str = Field(..., min_length=2, max_length=150)
    role: UserRole = UserRole.VIEWER


class UserLogin(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    username: str
    role: str


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


# ── Traders ────────────────────────────────────────────────────

class TraderCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    phone: Optional[str] = None
    document_cpf: Optional[str] = None
    country: str = "Brasil"
    account_size: float = Field(..., gt=0)
    account_currency: str = "USD"
    account_number: Optional[str] = None
    notes: Optional[str] = None


class TraderUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    document_cpf: Optional[str] = None
    country: Optional[str] = None
    account_number: Optional[str] = None
    notes: Optional[str] = None


class TraderPhaseUpdate(BaseModel):
    phase: TraderPhase


class TraderKYCUpdate(BaseModel):
    kyc_status: KYCStatus
    kyc_reviewer: Optional[str] = None


class TraderOut(BaseModel):
    id: int
    uuid: str
    name: str
    email: str
    phone: Optional[str]
    document_cpf: Optional[str]
    country: str
    phase: str
    account_size: float
    account_currency: str
    account_number: Optional[str]
    kyc_status: str
    kyc_submitted_at: Optional[datetime]
    kyc_approved_at: Optional[datetime]
    dd_daily_current_pct: float
    dd_max_current_pct: float
    created_at: datetime
    updated_at: datetime
    notes: Optional[str]


# ── Contracts ──────────────────────────────────────────────────

class ContractCreate(BaseModel):
    trader_id: int
    phase: str = Field(..., pattern="^(FASE1|FASE2)$")
    account_size: float = Field(..., gt=0)
    profit_target_pct: float = Field(..., gt=0)
    dd_daily_limit_pct: float = 5.0
    dd_max_limit_pct: float = 10.0
    weekend_hold_allowed: bool = False
    duration_days: int = Field(..., gt=0)


class ContractAudit(BaseModel):
    audited_by: str
    audit_notes: Optional[str] = None
    new_status: Optional[ContractStatus] = None


class ContractOut(BaseModel):
    id: int
    trader_id: int
    phase: str
    account_size: float
    profit_target_pct: float
    dd_daily_limit_pct: float
    dd_max_limit_pct: float
    weekend_hold_allowed: bool
    profit_current_pct: float
    status: str
    started_at: datetime
    expires_at: datetime
    completed_at: Optional[datetime]
    audited_by: Optional[str]
    audit_notes: Optional[str]
    audited_at: Optional[datetime]
    created_at: datetime


# ── Payouts ────────────────────────────────────────────────────

class PayoutCreate(BaseModel):
    trader_id: int
    contract_id: Optional[int] = None
    amount: float = Field(..., gt=0)
    currency: str = "USD"
    method: PayoutMethod
    pix_key: Optional[str] = None
    wallet_address: Optional[str] = None
    notes: Optional[str] = None


class PayoutReview(BaseModel):
    status: PayoutStatus
    reviewed_by: str
    rejection_reason: Optional[str] = None
    notes: Optional[str] = None


class PayoutOut(BaseModel):
    id: int
    trader_id: int
    contract_id: Optional[int]
    amount: float
    currency: str
    method: str
    pix_key: Optional[str]
    wallet_address: Optional[str]
    status: str
    requested_at: datetime
    reviewed_by: Optional[str]
    reviewed_at: Optional[datetime]
    paid_at: Optional[datetime]
    rejection_reason: Optional[str]
    notes: Optional[str]


# ── DD Violations ──────────────────────────────────────────────

class ViolationCreate(BaseModel):
    trader_id: int
    contract_id: Optional[int] = None
    violation_type: ViolationType
    equity_at_violation: Optional[float] = None
    equity_peak: Optional[float] = None
    amount_breached: Optional[float] = None
    pct_breached: Optional[float] = None
    auto_closed: bool = True
    platform_ref: Optional[str] = None


class ViolationOut(BaseModel):
    id: int
    trader_id: int
    contract_id: Optional[int]
    violation_type: str
    equity_at_violation: Optional[float]
    equity_peak: Optional[float]
    amount_breached: Optional[float]
    pct_breached: Optional[float]
    occurred_at: datetime
    auto_closed: bool
    platform_ref: Optional[str]


# ── Tasks ──────────────────────────────────────────────────────

class TaskCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: Optional[str] = None
    priority: TaskPriority = TaskPriority.MEDIUM
    category: Optional[str] = None
    trader_id: Optional[int] = None
    due_date: date
    due_time: Optional[time] = None
    assigned_to: Optional[str] = None


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[TaskPriority] = None
    status: Optional[TaskStatus] = None
    due_date: Optional[date] = None
    due_time: Optional[time] = None
    assigned_to: Optional[str] = None


class TaskOut(BaseModel):
    id: int
    title: str
    description: Optional[str]
    priority: str
    category: Optional[str]
    trader_id: Optional[int]
    source_email_id: Optional[int]
    due_date: date
    due_time: Optional[time]
    status: str
    completed_at: Optional[datetime]
    created_by: str
    assigned_to: Optional[str]
    created_at: datetime
    updated_at: datetime


# ── Emails ─────────────────────────────────────────────────────

class InboundEmail(BaseModel):
    message_id: str
    sender: EmailStr
    subject: str
    body: str
    received_at: datetime


class EmailAnalysisResult(BaseModel):
    category: EmailCategory
    urgency: UrgencyLevel
    trader_id: Optional[str] = None
    confidence_score: float = Field(..., ge=0, le=1)
    reasoning: str
    draft_reply: str
    requires_human_review: bool
    create_task: bool
    task_description: Optional[str] = None
    task_priority: Optional[TaskPriority] = None


class ApproveEmailRequest(BaseModel):
    final_reply: str
    approved_by: str


class EmailOut(BaseModel):
    id: int
    message_id: str
    sender: str
    subject: Optional[str]
    body: str
    received_at: datetime
    category: Optional[str]
    urgency: Optional[str]
    confidence_score: Optional[float]
    draft_reply: Optional[str]
    ai_reasoning: Optional[str]
    requires_human_review: bool
    status: str
    trader_id: Optional[int]
    final_reply: Optional[str]
    approved_by: Optional[str]
    created_at: datetime


# ── Market Events ──────────────────────────────────────────────

class MarketEventCreate(BaseModel):
    event_name: str = Field(..., min_length=2, max_length=100)
    event_date: date
    event_time_est: Optional[time] = None
    impact_level: ImpactLevel
    currency: Optional[str] = None
    description: Optional[str] = None


class MarketEventOut(BaseModel):
    id: int
    event_name: str
    event_date: date
    event_time_est: Optional[time]
    impact_level: str
    currency: Optional[str]
    description: Optional[str]


# ── Dashboard ──────────────────────────────────────────────────

class DashboardAlert(BaseModel):
    alert_type: str
    ref_id: int
    trader_name: str
    trader_id: int
    phase: str
    description: str
    urgency: str
    event_at: Optional[datetime]


class DashboardSummary(BaseModel):
    date: str
    total_traders: int
    active_fase1: int
    active_fase2: int
    suspended: int
    disqualified: int
    pending_payouts: int
    pending_kyc: int
    violations_24h: int
    expiring_contracts_48h: int


# ── Pagination ─────────────────────────────────────────────────

class PaginatedResponse(BaseModel):
    items: list
    total: int
    page: int
    per_page: int
    pages: int
