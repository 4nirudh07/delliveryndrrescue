from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..ingestion import sync_ndr_events_from_tms, upsert_shipment_and_ndr
from ..models import WriteIntent
from ..reminder_engine import process_due_reminders
from ..schemas import CreateSandboxNdrRequest, SyncNdrRequest
from ..tms_client import TmsClient, TmsError
from ..writeback import reconcile_intent

router = APIRouter(prefix="/api/tms", tags=["tms"])


@router.post("/sync")
def sync_ndrs(payload: SyncNdrRequest, db: Session = Depends(get_db)):
    tms = TmsClient()
    try:
        result = sync_ndr_events_from_tms(db, tms, status=payload.status, max_pages=payload.max_pages)
    except TmsError as exc:
        raise HTTPException(status_code=502, detail=f"TMS sync failed: {exc}") from exc
    finally:
        tms.close()
    return result


@router.post("/sandbox/ndr")
def create_sandbox_ndr(payload: CreateSandboxNdrRequest, db: Session = Depends(get_db)):
    tms = TmsClient()
    try:
        created = tms.create_sandbox_ndr(
            reason_code=payload.reason_code,
            language=payload.language,
            customer_name=payload.customer_name,
        )
    except TmsError as exc:
        raise HTTPException(status_code=502, detail=f"Failed to create sandbox NDR: {exc}") from exc
    finally:
        tms.close()
    upsert_shipment_and_ndr(db, created)
    db.commit()
    return created


@router.get("/pincodes/{pincode}")
def check_pincode(pincode: str):
    tms = TmsClient()
    try:
        return tms.check_pincode(pincode)
    except TmsError as exc:
        raise HTTPException(status_code=502, detail=f"Pincode check failed: {exc}") from exc
    finally:
        tms.close()


@router.post("/webhooks/ndr")
def receive_ndr_webhook(body: Dict[str, Any], db: Session = Depends(get_db)):
    payload = body.get("data") if isinstance(body.get("data"), dict) else body
    if not isinstance(payload, dict) or not payload.get("awb"):
        raise HTTPException(status_code=400, detail="Invalid NDR webhook payload")
    ship, ndr_ev, is_new = upsert_shipment_and_ndr(db, payload)
    db.commit()
    return {"accepted": True, "awb": ship.awb, "ndr_id": ndr_ev.ndr_id if ndr_ev else None, "is_new": is_new}


@router.post("/write-intents/reconcile")
def reconcile_uncertain_writes(db: Session = Depends(get_db)):
    intents = db.query(WriteIntent).filter(WriteIntent.status.in_(["UNCERTAIN", "PENDING"])).all()
    if not intents:
        return {"checked": 0, "confirmed": 0, "still_uncertain": 0, "failed": 0}
    tms = TmsClient()
    confirmed = 0
    still_uncertain = 0
    failed = 0
    try:
        for intent in intents:
            res = reconcile_intent(db, tms, intent)
            if res.status == "CONFIRMED":
                confirmed += 1
            elif res.status == "FAILED":
                failed += 1
            else:
                still_uncertain += 1
    finally:
        tms.close()
    return {
        "checked": len(intents),
        "confirmed": confirmed,
        "still_uncertain": still_uncertain,
        "failed": failed,
    }


@router.post("/reminders/process")
def trigger_reminders(db: Session = Depends(get_db)):
    return process_due_reminders(db)
