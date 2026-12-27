import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session
from .audit import add_audit_log, add_timeline_event
from .models import NdrEvent, Shipment
from .pii import mask_phone
from .tms_client import TmsClient, TmsError


def upsert_shipment_and_ndr(db: Session, ndr_payload: Dict[str, Any]) -> Tuple[Shipment, Optional[NdrEvent], bool]:
    """
    Upsert Shipment + NdrEvent from TMS NDR payload.
    Returns (shipment, ndr_event, is_new_ndr).
    Deduplicates on ndr_id so repeated polls or duplicate webhooks never duplicate records.
    """
    awb = str(ndr_payload["awb"]).strip()
    ndr_id = str(ndr_payload.get("ndr_id") or f"NDR-{awb}").strip()
    customer = ndr_payload.get("customer") or {}
    address = ndr_payload.get("address") or {}

    ship = db.query(Shipment).filter(Shipment.awb == awb).first()
    if ship is None:
        ship = Shipment(
            awb=awb,
            brand=ndr_payload.get("brand") or "Unknown",
            status=ndr_payload.get("shipment_status") or "NDR",
            payment_mode=ndr_payload.get("payment_mode") or "COD",
            cod_amount=float(ndr_payload.get("cod_amount") or 0.0),
            customer_name=customer.get("name") or "Customer",
            customer_phone_masked=mask_phone(customer.get("phone")),
            preferred_language=customer.get("preferred_language"),
            address_line1=address.get("line1"),
            address_landmark=address.get("landmark"),
            address_city=address.get("city"),
            address_pincode=address.get("pincode"),
            items_json=json.dumps(ndr_payload.get("items") or [], ensure_ascii=False),
            opted_out=bool(ndr_payload.get("opted_out", False)),
            last_activity_at=datetime.now(timezone.utc),
        )
        db.add(ship)
        db.flush()
    else:
        ship.brand = ndr_payload.get("brand") or ship.brand
        if customer.get("name"):
            ship.customer_name = customer["name"]
        if customer.get("phone"):
            ship.customer_phone_masked = mask_phone(customer["phone"])
        if customer.get("preferred_language"):
            ship.preferred_language = customer["preferred_language"]
        if address.get("city") and not ship.address_city:
            ship.address_city = address["city"]
        if address.get("pincode") and not ship.address_pincode:
            ship.address_pincode = address["pincode"]
        if address.get("line1") and not ship.address_line1:
            ship.address_line1 = address["line1"]
        ship.last_activity_at = datetime.now(timezone.utc)

    existing_ndr = db.query(NdrEvent).filter(NdrEvent.ndr_id == ndr_id).first()
    if existing_ndr is not None:
        existing_ndr.status = ndr_payload.get("status") or existing_ndr.status
        return ship, existing_ndr, False

    ndr_ev = NdrEvent(
        ndr_id=ndr_id,
        awb=awb,
        reason_code=ndr_payload.get("reason_code") or "CUSTOMER_NOT_REACHABLE",
        courier_remark=ndr_payload.get("courier_remark"),
        attempt_no=int(ndr_payload.get("attempt_no") or 1),
        attempted_at=ndr_payload.get("attempted_at"),
        status=ndr_payload.get("status") or "open",
        raw_json=json.dumps(
            {
                k: v
                for k, v in ndr_payload.items()
                if k != "customer"
            }
            | {
                "customer": {
                    "name": customer.get("name"),
                    "phone_masked": mask_phone(customer.get("phone")),
                    "preferred_language": customer.get("preferred_language"),
                }
            },
            ensure_ascii=False,
        ),
    )
    db.add(ndr_ev)
    db.flush()
    add_timeline_event(
        db,
        awb=awb,
        event_type="NDR_EVENT_RECEIVED",
        action_performed=f"NDR event {ndr_id} received ({ndr_ev.reason_code})",
        action_status="INFO",
        metadata={
            "ndr_id": ndr_id,
            "reason_code": ndr_ev.reason_code,
            "attempt_no": ndr_ev.attempt_no,
            "courier_remark": ndr_ev.courier_remark,
        },
    )
    add_audit_log(
        db,
        actor="ingestion",
        entity_type="ndr_event",
        entity_id=ndr_id,
        action="INGESTED",
        detail={"awb": awb, "reason_code": ndr_ev.reason_code},
    )
    return ship, ndr_ev, True


def sync_ndr_events_from_tms(
    db: Session,
    tms: TmsClient,
    *,
    status: str = "open",
    max_pages: int = 2,
    per_page: int = 50,
) -> Dict[str, Any]:
    events = tms.fetch_all_ndr_events(status=status, per_page=per_page, max_pages=max_pages)
    new_count = 0
    deduped_count = 0
    awbs: List[str] = []

    for ev in events:
        if not isinstance(ev, dict) or not ev.get("awb"):
            continue
        _, _, is_new = upsert_shipment_and_ndr(db, ev)
        awbs.append(str(ev["awb"]))
        if is_new:
            new_count += 1
        else:
            deduped_count += 1

    db.commit()
    return {
        "fetched": len(events),
        "new_events": new_count,
        "deduplicated": deduped_count,
        "sample_awbs": awbs[:10],
    }


def fetch_and_upsert_by_awb(db: Session, tms: TmsClient, awb: str) -> Tuple[Shipment, NdrEvent]:
    """
    Fetch authoritative NDR event for a single AWB from the TMS (falling back to shipment details).
    """
    ndr_payload = tms.get_ndr_by_awb(awb)
    if ndr_payload is None:
        # Fallback: inspect shipment endpoint directly
        ship_data = tms.get_shipment(awb)
        timeline = ship_data.get("timeline") or []
        reason = "CUSTOMER_NOT_REACHABLE"
        for t in timeline:
            if isinstance(t, dict) and str(t.get("event", "")).upper() == "DELIVERY_FAILED":
                reason = str(t.get("detail") or reason)
                break
        ndr_payload = {
            "ndr_id": f"NDR-{awb}",
            "awb": ship_data.get("awb", awb),
            "brand": ship_data.get("brand", "Unknown"),
            "reason_code": reason,
            "courier_remark": None,
            "attempt_no": 1,
            "payment_mode": ship_data.get("payment_mode", "COD"),
            "cod_amount": ship_data.get("cod_amount", 0),
            "customer": {"name": "Customer", "phone": None, "preferred_language": None},
            "address": ship_data.get("address") or {},
            "opted_out": bool(ship_data.get("opted_out", False)),
            "status": "open",
        }
    else:
        # Enrich with latest shipment state if available (ignore transient error)
        try:
            ship_data = tms.get_shipment(awb)
            ndr_payload["opted_out"] = bool(ship_data.get("opted_out", False))
            ndr_payload["shipment_status"] = ship_data.get("status", "NDR")
        except TmsError:
            pass

    ship, ndr_ev, _ = upsert_shipment_and_ndr(db, ndr_payload)
    db.commit()
    db.refresh(ship)
    db.refresh(ndr_ev)
    return ship, ndr_ev
