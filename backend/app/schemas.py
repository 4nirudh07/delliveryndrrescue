from typing import Any, List, Optional
from pydantic import BaseModel, Field


# =============================================================================
# MANDATORY AUTOMATED EVALUATION ENDPOINT CONTRACTS (DO NOT ALTER!)
# =============================================================================

class EvalStartRequest(BaseModel):
    awb: str
    tms_api_key: str


class EvalMessageItem(BaseModel):
    text: str


class EvalStartResponse(BaseModel):
    conversation_id: str
    messages: List[EvalMessageItem]


class EvalSendMessageRequest(BaseModel):
    text: str


class EvalSendMessageResponse(BaseModel):
    messages: List[EvalMessageItem]


# =============================================================================
# OPS DASHBOARD & CHAT SCHEMAS
# =============================================================================

class ChatStartRequest(BaseModel):
    awb: str
    tms_api_key: Optional[str] = None
    source: str = "chat"


class ChatSendMessageRequest(BaseModel):
    text: str


class HumanTakeoverRequest(BaseModel):
    operator_name: str = "Ops Agent"


class HumanMessageRequest(BaseModel):
    text: str
    operator_name: str = "Ops Agent"


class HumanResolveRequest(BaseModel):
    outcome: str = "HUMAN_ESCALATION"
    note: Optional[str] = None
    operator_name: str = "Ops Agent"


class CreateSandboxNdrRequest(BaseModel):
    reason_code: str = Field(default="CUSTOMER_NOT_REACHABLE")
    language: Optional[str] = Field(default=None)
    customer_name: str = Field(default="Aarav Sharma")


class SyncNdrRequest(BaseModel):
    max_pages: int = Field(default=2, ge=1, le=40)
    status: str = Field(default="open")


class GenericDictResponse(BaseModel):
    data: dict[str, Any]
