from enum import Enum
from typing import Set, Dict


class ConversationState(str, Enum):
    INITIATED = "INITIATED"
    CONTACTED = "CONTACTED"
    AWAITING_CUSTOMER = "AWAITING_CUSTOMER"
    COLLECTING_INFORMATION = "COLLECTING_INFORMATION"
    VALIDATING_INFORMATION = "VALIDATING_INFORMATION"
    AWAITING_CONFIRMATION = "AWAITING_CONFIRMATION"
    WRITEBACK_PENDING = "WRITEBACK_PENDING"
    RESOLVED = "RESOLVED"
    REFUSED = "REFUSED"
    ESCALATED = "ESCALATED"
    OPTED_OUT = "OPTED_OUT"
    CLOSED = "CLOSED"


class ResolutionOutcome(str, Enum):
    REATTEMPT_SCHEDULED = "REATTEMPT_SCHEDULED"
    ADDRESS_UPDATED = "ADDRESS_UPDATED"
    RTO_CONFIRMED = "RTO_CONFIRMED"
    PREPAID_REQUESTED = "PREPAID_REQUESTED"
    HUMAN_ESCALATION = "HUMAN_ESCALATION"
    CUSTOMER_UNREACHABLE = "CUSTOMER_UNREACHABLE"
    CUSTOMER_OPTED_OUT = "CUSTOMER_OPTED_OUT"


TERMINAL_STATES: Set[ConversationState] = {
    ConversationState.RESOLVED,
    ConversationState.REFUSED,
    ConversationState.OPTED_OUT,
    ConversationState.CLOSED,
}

NO_REMINDER_STATES: Set[ConversationState] = TERMINAL_STATES | {
    ConversationState.ESCALATED,
    ConversationState.WRITEBACK_PENDING,
}

LEGAL_TRANSITIONS: Dict[ConversationState, Set[ConversationState]] = {
    ConversationState.INITIATED: {
        ConversationState.CONTACTED,
        ConversationState.AWAITING_CUSTOMER,
        ConversationState.OPTED_OUT,
        ConversationState.ESCALATED,
        ConversationState.CLOSED,
    },
    ConversationState.CONTACTED: {
        ConversationState.AWAITING_CUSTOMER,
        ConversationState.COLLECTING_INFORMATION,
        ConversationState.VALIDATING_INFORMATION,
        ConversationState.AWAITING_CONFIRMATION,
        ConversationState.OPTED_OUT,
        ConversationState.ESCALATED,
        ConversationState.CLOSED,
    },
    ConversationState.AWAITING_CUSTOMER: {
        ConversationState.AWAITING_CUSTOMER,
        ConversationState.COLLECTING_INFORMATION,
        ConversationState.VALIDATING_INFORMATION,
        ConversationState.AWAITING_CONFIRMATION,
        ConversationState.OPTED_OUT,
        ConversationState.ESCALATED,
        ConversationState.CLOSED,
        ConversationState.REFUSED,
    },
    ConversationState.COLLECTING_INFORMATION: {
        ConversationState.COLLECTING_INFORMATION,
        ConversationState.VALIDATING_INFORMATION,
        ConversationState.AWAITING_CONFIRMATION,
        ConversationState.AWAITING_CUSTOMER,
        ConversationState.OPTED_OUT,
        ConversationState.ESCALATED,
        ConversationState.CLOSED,
        ConversationState.REFUSED,
    },
    ConversationState.VALIDATING_INFORMATION: {
        ConversationState.COLLECTING_INFORMATION,
        ConversationState.AWAITING_CONFIRMATION,
        ConversationState.WRITEBACK_PENDING,
        ConversationState.OPTED_OUT,
        ConversationState.ESCALATED,
        ConversationState.CLOSED,
    },
    ConversationState.AWAITING_CONFIRMATION: {
        ConversationState.AWAITING_CONFIRMATION,
        ConversationState.COLLECTING_INFORMATION,
        ConversationState.VALIDATING_INFORMATION,
        ConversationState.WRITEBACK_PENDING,
        ConversationState.RESOLVED,
        ConversationState.REFUSED,
        ConversationState.OPTED_OUT,
        ConversationState.ESCALATED,
        ConversationState.CLOSED,
    },
    ConversationState.WRITEBACK_PENDING: {
        ConversationState.RESOLVED,
        ConversationState.REFUSED,
        ConversationState.OPTED_OUT,
        ConversationState.ESCALATED,
        ConversationState.CLOSED,
        ConversationState.AWAITING_CONFIRMATION,
    },
    ConversationState.ESCALATED: {
        ConversationState.ESCALATED,
        ConversationState.AWAITING_CUSTOMER,
        ConversationState.RESOLVED,
        ConversationState.REFUSED,
        ConversationState.OPTED_OUT,
        ConversationState.CLOSED,
    },
    ConversationState.RESOLVED: {ConversationState.RESOLVED},
    ConversationState.REFUSED: {ConversationState.REFUSED},
    ConversationState.OPTED_OUT: {ConversationState.OPTED_OUT},
    ConversationState.CLOSED: {ConversationState.CLOSED, ConversationState.ESCALATED},
}


def can_transition(current: str | ConversationState, target: str | ConversationState) -> bool:
    cur = ConversationState(current)
    tgt = ConversationState(target)
    return tgt in LEGAL_TRANSITIONS.get(cur, set())


def assert_transition(current: str | ConversationState, target: str | ConversationState) -> ConversationState:
    cur = ConversationState(current)
    tgt = ConversationState(target)
    if not can_transition(cur, tgt):
        raise ValueError(f"Illegal state transition: {cur.value} -> {tgt.value}")
    return tgt
