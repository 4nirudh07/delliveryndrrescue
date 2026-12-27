"""
Outbound Voice Call Fallback Service for non-responsive NDR customers.
- Provider-pluggable: uses Twilio REST API when TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN,
  and TWILIO_FROM_NUMBER are configured with VOICE_PROVIDER=twilio.
- Defaults cleanly to SimulatedVoiceProvider (status='SIMULATED') so local demos and
  evaluations never fabricate external calls while keeping the full audit/timeline trail.
- Never stores or logs raw customer phone numbers.
"""
import uuid
from typing import Optional
import httpx
from sqlalchemy.orm import Session

from .audit import add_audit_log, add_timeline_event
from .config import get_settings
from .logging_utils import get_logger, log_event
from .models import Conversation, Shipment, VoiceCallLog

logger = get_logger("voice_service")

VOICE_SCRIPTS = {
    "en": "Hello {name}, this is an automated delivery check from Dellivery regarding your {brand} order {awb}. We could not reach you on chat. Press 1 to schedule a re-attempt tomorrow, or press 2 to speak with our support desk.",
    "hinglish": "Namaste {name}, Dellivery se aapke {brand} order {awb} ke baare mein call hai. Chat par reply nahi mila. Kal delivery ke liye 1 dabayein, ya support desk se baat karne ke liye 2 dabayein.",
    "hi": "नमस्ते {name}, डेलिवरी से आपके {brand} ऑर्डर {awb} के संबंध में कॉल है। चैट पर उत्तर नहीं मिला। कल डिलीवरी के लिए 1 दबाएं, या सहायता टीम के लिए 2 दबाएं।",
    "ta": "வணக்கம் {name}, உங்கள் {brand} ஆர்டர் {awb} தொடர்பாக டெலிவரி குழுவின் அழைப்பு இது. நாளை டெலிவரிக்கு 1 அழுத்தவும், உதவிக்கு 2 அழுத்தவும்.",
}


def build_voice_script(lang: str, *, customer_name: str, brand: str, awb: str) -> str:
    first_name = (customer_name or "Customer").split()[0]
    tmpl = VOICE_SCRIPTS.get(lang, VOICE_SCRIPTS["en"])
    return tmpl.format(name=first_name, brand=brand, awb=awb)


def trigger_voice_fallback(
    db: Session,
    conv: Conversation,
    *,
    to_phone_override: Optional[str] = None,
    actor: str = "voice_fallback",
) -> VoiceCallLog:
    settings = get_settings()
    ship = db.query(Shipment).filter(Shipment.awb == conv.awb).first()
    brand = ship.brand if ship else "Unknown"
    name = ship.customer_name if ship else "Customer"
    phone_masked = ship.customer_phone_masked if ship else "***"
    lang = conv.detected_language or "en"
    script = build_voice_script(lang, customer_name=name, brand=brand, awb=conv.awb)

    call_id = f"vcall-{uuid.uuid4().hex[:10]}"
    provider = (settings.voice_provider or "simulated").lower()
    status = "SIMULATED"
    external_sid = None
    error_msg = None

    # Never call an opted-out customer
    if conv.opted_out or (ship and ship.opted_out):
        log_row = VoiceCallLog(
            id=call_id,
            conversation_id=conv.id,
            awb=conv.awb,
            phone_masked=phone_masked,
            language=lang,
            provider=provider,
            status="FAILED",
            script_text=script,
            error_message="Blocked: customer opted out (STOP)",
        )
        db.add(log_row)
        db.commit()
        return log_row

    # Real Twilio outbound call ONLY when credentials are configured
    if (
        provider == "twilio"
        and settings.twilio_account_sid
        and settings.twilio_auth_token
        and settings.twilio_from_number
        and to_phone_override
    ):
        twiml = f'<Response><Say language="en-IN">{script}</Say></Response>'
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(
                    f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Calls.json",
                    auth=(settings.twilio_account_sid, settings.twilio_auth_token),
                    data={
                        "To": to_phone_override,
                        "From": settings.twilio_from_number,
                        "Twiml": twiml,
                    },
                )
                resp.raise_for_status()
                body = resp.json()
                external_sid = body.get("sid")
                status = "INITIATED"
        except Exception as exc:
            status = "FAILED"
            error_msg = f"Twilio call error: {type(exc).__name__}"
            log_event(logger, "WARNING", "Twilio outbound call failed", awb=conv.awb, error=error_msg)
    else:
        provider = "simulated"
        status = "SIMULATED"

    log_row = VoiceCallLog(
        id=call_id,
        conversation_id=conv.id,
        awb=conv.awb,
        phone_masked=phone_masked,
        language=lang,
        provider=provider,
        status=status,
        script_text=script,
        external_call_sid=external_sid,
        error_message=error_msg,
    )
    db.add(log_row)
    add_timeline_event(
        db,
        awb=conv.awb,
        conversation_id=conv.id,
        event_type="VOICE_CALL_TRIGGERED",
        action_performed=f"Outbound voice fallback {status.lower()} via {provider} ({lang})",
        action_status="INFO" if status != "FAILED" else "WARNING",
        metadata={"call_id": call_id, "provider": provider, "status": status},
    )
    add_audit_log(
        db,
        actor=actor,
        entity_type="voice_call",
        entity_id=call_id,
        action=f"VOICE_{status}",
        detail={"awb": conv.awb, "provider": provider, "language": lang},
    )
    db.commit()
    db.refresh(log_row)
    return log_row
