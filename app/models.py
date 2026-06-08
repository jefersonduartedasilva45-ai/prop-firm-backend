"""
Pydantic schemas and enums shared across the application.
"""

from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, EmailStr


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


class TaskPriority(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class InboundEmail(BaseModel):
    message_id: str
    sender: EmailStr
    subject: str
    body: str
    received_at: datetime


class EmailAnalysisResult(BaseModel):
    category: EmailCategory
    urgency: UrgencyLevel
    trader_id: Optional[str]
    confidence_score: float  # 0.0 – 1.0
    reasoning: str
    draft_reply: str
    requires_human_review: bool
    create_task: bool
    task_description: Optional[str]
    task_priority: Optional[TaskPriority]


class ApproveEmailRequest(BaseModel):
    email_id: int
    final_reply: str
    approved_by: str


class TaskCreate(BaseModel):
    title: str
    description: str
    priority: TaskPriority
    due_date: date
    category: str
    trader_id: Optional[str] = None
