from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean
from .database import Base


class Device(Base):
    __tablename__ = "devices"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, index=True, nullable=False)
    device_type = Column(String(30), nullable=False)   # LUZ, VENTILADOR, PUERTA, ALARMA, SENSOR
    state = Column(String(30), nullable=False)          # ENCENDIDO, APAGADO, ABIERTA, CERRADA, 32, etc.
    allowed_ops = Column(Text, nullable=False)          # JSON list
    valid_states = Column(Text, nullable=False)         # JSON list


class ExecutionHistory(Base):
    __tablename__ = "execution_history"

    id = Column(Integer, primary_key=True, index=True)
    command_text = Column(Text, nullable=False)
    success = Column(Boolean, default=True)
    output = Column(Text, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))