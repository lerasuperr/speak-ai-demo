from typing import Optional
from datetime import date, datetime
from sqlalchemy import BigInteger, CheckConstraint, String, Boolean, Text, Index, text, Date, UniqueConstraint, DateTime, func, Integer
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.ext.asyncio import AsyncAttrs

class Base(AsyncAttrs, DeclarativeBase):
    pass

class User(Base):
    __tablename__ = 'user'

    id: Mapped[int] = mapped_column(primary_key=True)
    tg_id = mapped_column(BigInteger, unique=True, index=True) 

    level: Mapped[str] = mapped_column(String(25))
    speed: Mapped[str] = mapped_column(String(25))
    voice: Mapped[str] = mapped_column(String(25))
    current_topic: Mapped[str | None] = mapped_column(Text, nullable=True)
    start: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    
    limit: Mapped[int] = mapped_column()
    subscription_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    subscription_plan: Mapped[str | None] = mapped_column(String(10), nullable=True)

    start_date: Mapped[str | None] = mapped_column(String(10), nullable=True)

    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True),
                                                      nullable=True,
                                                      server_default=func.now())

    __table_args__ = (
        CheckConstraint(
            "subscription_plan IN ('month','year') OR subscription_plan IS NULL",
            name="ck_user_subscription_plan",
        ),
    )

class CampaignSend(Base):
    __tablename__ = "campaign_send"

    id: Mapped[int] = mapped_column(primary_key=True)
    tg_id: Mapped[int] = mapped_column(BigInteger, index=True, nullable=False)

    campaign: Mapped[str] = mapped_column(String(50), nullable=False)   # например "survey_2025_12"
    status: Mapped[str] = mapped_column(String(20), nullable=False)     # "pending"|"sent"|"blocked"|"failed"
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    last_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
                                                      server_default=func.now(),
                                                      nullable=False)

    __table_args__ = (
        UniqueConstraint("tg_id", "campaign", name="uq_campaign_send_tg_id_campaign"),
    )

class UserNudgeState(Base):
    __tablename__ = "user_nudge_state"

    tg_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    step: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    next_send_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="active")  # active|blocked|done
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

class RecurringProfile(Base):
    __tablename__ = "recurring_profile"

    id: Mapped[int] = mapped_column(primary_key=True)

    tg_id: Mapped[int] = mapped_column(BigInteger, nullable=False, unique=True, index=True)

    payment_method_id: Mapped[str] = mapped_column(String(80), nullable=False)
    payment_method_type: Mapped[str | None] = mapped_column(String(30), nullable=True)

    plan: Mapped[str] = mapped_column(String(30), nullable=False)  # month|year
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="active")  # active|failed|blocked

    current_period_end: Mapped[date] = mapped_column(Date, nullable=False)

    tokens_used_in_period: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    last_payment_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    last_fail_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    blocked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

class Explanation(Base):
    __tablename__ = "explanation"
    __table_args__ = (
        Index("ix_explanation_chat_message", "chat_id", "message_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, index=True)     
    message_id: Mapped[int] = mapped_column(BigInteger, index=True) 

    original: Mapped[str] = mapped_column(Text)
    second:   Mapped[str] = mapped_column(Text)

class Translation(Base):
    __tablename__ = "translation"
    __table_args__ = (
        Index("ix_translation_chat_message", "chat_id", "message_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, index=True) 
    message_id: Mapped[int] = mapped_column(BigInteger, index=True)
    reply_message_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)

    original: Mapped[Optional[str]] = mapped_column(Text)
    translation_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)   

class ChatMessage(Base):
    __tablename__ = "chat_message"
    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, index=True)

    user: Mapped[Optional[str]] = mapped_column(Text)
    assistant: Mapped[Optional[str]] = mapped_column(Text) 

Index("ix_chat_message_chat_id_id", ChatMessage.chat_id, ChatMessage.id)