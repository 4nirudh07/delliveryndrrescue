from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Index,
)
from sqlalchemy.orm import relationship
from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Shipment(Base):
    __tablename__ = "shipments"

    awb = Column(String(64), primary_key=True, index=True)
    brand = Column(String(120), nullable=False, default="Unknown")
    status = Column(String(64), nullable=False, default="NDR")
    payment_mode = Column(String(32), nullable=False, default="COD")
    cod_amount = Column(Float, nullable=False, default=0.0)

    customer_name = Column(String(120), nullable=False, default="Customer")
    customer_phone_masked = Column(String(32), nullable=False, default="***")
    preferred_language = Column(String(16), nullable=True)

    address_line1 = Column(String(255), nullable=True)
    address_landmark = Column(String(255), nullable=True)
    address_city = Column(String(120), nullable=True)
    address_pincode = Column(String(16), nullable=True)

    next_attempt_date = Column(String(16), nullable=True)
    next_attempt_slot = Column(String(32), nullable=True)
    payment_link = Column(String(512), nullable=True)
    opted_out = Column(Boolean, nullable=False, default=False)
    items_json = Column(Text, nullable=True)
    is_rescued = Column(Boolean, nullable=False, default=False)

    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_activity_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    ndr_events = relationship("NdrEvent", back_populates="shipment", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="shipment", cascade="all, delete-orphan")


class NdrEvent(Base):
    __tablename__ = "ndr_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ndr_id = Column(String(64), unique=True, nullable=False, index=True)
    awb = Column(String(64), ForeignKey("shipments.awb", ondelete="CASCADE"), nullable=False, index=True)
    reason_code = Column(String(64), nullable=False, index=True)
    courier_remark = Column(String(255), nullable=True)
    attempt_no = Column(Integer, nullable=False, default=1)
    attempted_at = Column(String(64), nullable=True)
    status = Column(String(32), nullable=False, default="open", index=True)
    raw_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    shipment = relationship("Shipment", back_populates="ndr_events")


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(String(64), primary_key=True, index=True)
    awb = Column(String(64), ForeignKey("shipments.awb", ondelete="CASCADE"), nullable=False, index=True)
    ndr_id = Column(String(64), nullable=True, index=True)
    reason_code = Column(String(64), nullable=False, index=True)
    courier_remark = Column(String(255), nullable=True)
    strategy = Column(String(64), nullable=False)

    state = Column(String(48), nullable=False, default="INITIATED", index=True)
    detected_language = Column(String(16), nullable=False, default="en", index=True)
    preferred_language = Column(String(16), nullable=True)
    outcome = Column(String(64), nullable=True, index=True)

    pending_action_json = Column(Text, nullable=True)
    collected_data_json = Column(Text, nullable=True)

    human_takeover = Column(Boolean, nullable=False, default=False, index=True)
    assigned_operator = Column(String(120), nullable=True)
    opted_out = Column(Boolean, nullable=False, default=False)
    is_active = Column(Boolean, nullable=False, default=True, index=True)

    turn_count = Column(Integer, nullable=False, default=0)
    reminder_count = Column(Integer, nullable=False, default=0)
    cost_inr = Column(Float, nullable=False, default=0.0)
    tms_writeback_status = Column(String(32), nullable=False, default="NONE")
    source = Column(String(24), nullable=False, default="ops")

    # Scoped TMS tenant reference (never exposed in API responses or logs)
    tms_api_key_ref = Column(String(255), nullable=True)
    tenant_key_hash = Column(String(32), nullable=True, index=True)

    initiated_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    contacted_at = Column(DateTime(timezone=True), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    last_activity_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    shipment = relationship("Shipment", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan", order_by="Message.id")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(String(64), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    sender = Column(String(24), nullable=False)  # agent | customer | human_operator | system
    text = Column(Text, nullable=False)
    language = Column(String(16), nullable=True)
    intent = Column(String(64), nullable=True)
    metadata_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    conversation = relationship("Conversation", back_populates="messages")


class WriteIntent(Base):
    __tablename__ = "write_intents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    idempotency_key = Column(String(128), unique=True, nullable=False, index=True)
    conversation_id = Column(String(64), ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True, index=True)
    awb = Column(String(64), nullable=False, index=True)
    action_type = Column(String(32), nullable=False)  # reattempt | address | payment_mode | rto | opt_out
    payload_json = Column(Text, nullable=False)

    status = Column(String(24), nullable=False, default="PENDING", index=True)  # PENDING | CONFIRMED | UNCERTAIN | FAILED
    attempts = Column(Integer, nullable=False, default=0)
    last_http_status = Column(Integer, nullable=True)
    last_error = Column(Text, nullable=True)
    tms_response_json = Column(Text, nullable=True)
    reconciled = Column(Boolean, nullable=False, default=False)

    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    confirmed_at = Column(DateTime(timezone=True), nullable=True)


class ReminderJob(Base):
    __tablename__ = "reminder_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(String(64), ForeignKey("conversations.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    awb = Column(String(64), nullable=False, index=True)
    scheduled_for = Column(DateTime(timezone=True), nullable=False, index=True)
    status = Column(String(24), nullable=False, default="SCHEDULED", index=True)  # SCHEDULED | SENT | CANCELLED | SKIPPED
    sent_at = Column(DateTime(timezone=True), nullable=True)
    skip_reason = Column(String(120), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class TimelineEvent(Base):
    __tablename__ = "timeline_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    awb = Column(String(64), nullable=False, index=True)
    conversation_id = Column(String(64), nullable=True, index=True)
    event_type = Column(String(64), nullable=False)
    action_performed = Column(String(255), nullable=False)
    action_status = Column(String(32), nullable=False, default="INFO")
    metadata_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    actor = Column(String(64), nullable=False, default="system")
    entity_type = Column(String(64), nullable=False)
    entity_id = Column(String(64), nullable=False, index=True)
    action = Column(String(64), nullable=False)
    detail_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class BrandConfig(Base):
    __tablename__ = "brand_configs"

    brand = Column(String(120), primary_key=True, index=True)
    tone = Column(String(24), nullable=False, default="friendly")  # friendly | formal | concise
    allowed_actions_json = Column(Text, nullable=False, default='["reattempt","address","prepaid","rto"]')
    allowed_languages_json = Column(Text, nullable=False, default='["en","hi","hinglish","ta"]')
    prepaid_enabled = Column(Boolean, nullable=False, default=True)
    reminder_delay_minutes = Column(Integer, nullable=False, default=30)
    voice_fallback_enabled = Column(Boolean, nullable=False, default=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class VoiceCallLog(Base):
    __tablename__ = "voice_call_logs"

    id = Column(String(64), primary_key=True, index=True)
    conversation_id = Column(String(64), ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True, index=True)
    awb = Column(String(64), nullable=False, index=True)
    phone_masked = Column(String(32), nullable=False, default="***")
    language = Column(String(16), nullable=False, default="en")
    provider = Column(String(32), nullable=False, default="simulated")  # simulated | twilio
    status = Column(String(24), nullable=False, default="SIMULATED")  # QUEUED | INITIATED | SIMULATED | FAILED
    script_text = Column(Text, nullable=False)
    external_call_sid = Column(String(128), nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


Index("ix_conv_awb_active", Conversation.awb, Conversation.is_active)
