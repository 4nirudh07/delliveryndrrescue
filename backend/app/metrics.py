from collections import Counter
from statistics import median
from typing import Any, Dict, List
from sqlalchemy.orm import Session
from .models import Conversation, NdrEvent, Shipment, WriteIntent
from .state_machine import ConversationState, ResolutionOutcome

RESCUED_OUTCOMES = {
    ResolutionOutcome.REATTEMPT_SCHEDULED.value,
    ResolutionOutcome.ADDRESS_UPDATED.value,
    ResolutionOutcome.PREPAID_REQUESTED.value,
}


def compute_dashboard_metrics(db: Session) -> Dict[str, Any]:
    shipments: List[Shipment] = db.query(Shipment).all()
    ndrs: List[NdrEvent] = db.query(NdrEvent).all()
    convs: List[Conversation] = db.query(Conversation).all()
    writes: List[WriteIntent] = db.query(WriteIntent).all()

    total_ndr_events = len(ndrs)
    eligible_awbs = {n.awb for n in ndrs} | {s.awb for s in shipments}
    eligible_count = len(eligible_awbs)

    conversations_initiated = len(convs)
    contacted_awbs = {c.awb for c in convs if c.contacted_at is not None}
    customers_contacted = len(contacted_awbs)

    resolved_awbs = {
        c.awb for c in convs
        if c.state in {ConversationState.RESOLVED.value, ConversationState.REFUSED.value, ConversationState.OPTED_OUT.value, ConversationState.CLOSED.value}
    }
    rescued_awbs = {
        c.awb for c in convs
        if c.outcome in RESCUED_OUTCOMES and c.tms_writeback_status == "CONFIRMED"
    } | {s.awb for s in shipments if s.is_rescued}

    rto_awbs = {
        c.awb for c in convs if c.outcome == ResolutionOutcome.RTO_CONFIRMED.value
    } | {s.awb for s in shipments if s.status == "RTO_CONFIRMED"}

    escalated_count = sum(
        1 for c in convs
        if c.state == ConversationState.ESCALATED.value or c.human_takeover
    )
    opted_out_count = sum(1 for c in convs if c.opted_out)

    # Resolution times (minutes)
    res_minutes = []
    for c in convs:
        if c.resolved_at and c.initiated_at:
            diff = (c.resolved_at - c.initiated_at).total_seconds() / 60.0
            if diff >= 0:
                res_minutes.append(diff)

    avg_resolution_min = round(sum(res_minutes) / len(res_minutes), 2) if res_minutes else 0.0
    median_resolution_min = round(median(res_minutes), 2) if res_minutes else 0.0

    contact_rate = round((customers_contacted / eligible_count) * 100, 1) if eligible_count else 0.0
    rescue_rate = round((len(rescued_awbs) / eligible_count) * 100, 1) if eligible_count else 0.0

    total_cost_inr = round(sum(c.cost_inr or 0.0 for c in convs), 2)
    cost_per_rescued = round(total_cost_inr / len(rescued_awbs), 2) if rescued_awbs else 0.0
    estimated_freight_saved_inr = len(rescued_awbs) * 175  # midpoint of ₹150-₹200 RTO cost

    # Breakdowns for charts (all from persisted DB data)
    reason_counts = Counter(n.reason_code for n in ndrs)
    lang_counts = Counter(c.detected_language for c in convs) if convs else Counter(s.preferred_language or "unknown" for s in shipments)
    outcome_counts = Counter(c.outcome or c.state for c in convs)
    write_status_counts = Counter(w.status for w in writes)

    return {
        "total_ndr_events": total_ndr_events,
        "eligible_shipments": eligible_count,
        "conversations_initiated": conversations_initiated,
        "customers_contacted": customers_contacted,
        "successfully_resolved": len(resolved_awbs),
        "rescued_shipments": len(rescued_awbs),
        "rto_confirmed": len(rto_awbs),
        "pending_human_intervention": escalated_count,
        "opted_out_count": opted_out_count,
        "contact_rate_pct": contact_rate,
        "rescue_rate_pct": rescue_rate,
        "avg_resolution_minutes": avg_resolution_min,
        "median_resolution_minutes": median_resolution_min,
        "total_cost_inr": total_cost_inr,
        "cost_per_rescued_inr": cost_per_rescued,
        "estimated_freight_saved_inr": estimated_freight_saved_inr,
        "writeback_stats": {
            "total": len(writes),
            "confirmed": write_status_counts.get("CONFIRMED", 0),
            "uncertain": write_status_counts.get("UNCERTAIN", 0),
            "pending": write_status_counts.get("PENDING", 0),
            "failed": write_status_counts.get("FAILED", 0),
            "reconciled": sum(1 for w in writes if w.reconciled),
        },
        "by_reason": [{"name": k, "value": v} for k, v in reason_counts.most_common()],
        "by_language": [{"name": k, "value": v} for k, v in lang_counts.most_common()],
        "by_outcome": [{"name": k, "value": v} for k, v in outcome_counts.most_common()],
    }
