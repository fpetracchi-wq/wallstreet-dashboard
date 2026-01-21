"""
Database models and initialization for Wallstreet Trading Dashboard.
SQLAlchemy ORM models for operations, positions, and alerts.
"""

from datetime import datetime
from enum import Enum as PyEnum
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean, Enum, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import uuid

Base = declarative_base()

# Enums
class InstrumentType(PyEnum):
    CEDEAR = "CEDEAR"
    LECAP = "LECAP"
    BONO = "BONO"
    ACCION = "ACCION"
    CAUCION = "CAUCION"
    ON = "ON"

class OperationType(PyEnum):
    BUY = "BUY"
    SELL = "SELL"

class OperationStatus(PyEnum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"

class AlertType(PyEnum):
    LOSS_WARNING = "LOSS_WARNING"
    OPPORTUNITY = "OPPORTUNITY"
    INFO = "INFO"

class AlertSeverity(PyEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


# Models
class Operation(Base):
    __tablename__ = "operations"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    date = Column(DateTime, nullable=False, default=datetime.now)
    instrument = Column(String, nullable=False)  # ticker
    instrument_type = Column(Enum(InstrumentType), nullable=False)
    operation_type = Column(Enum(OperationType), nullable=False)
    quantity = Column(Integer, nullable=False)
    price = Column(Float, nullable=False)
    commission = Column(Float, default=0.0)
    total_cost = Column(Float, nullable=False)  # calculated: quantity * price + commission
    status = Column(Enum(OperationStatus), default=OperationStatus.OPEN)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.now)
    
    def __repr__(self):
        return f"<Operation {self.operation_type.value} {self.quantity} {self.instrument} @ ${self.price}>"


class Position(Base):
    __tablename__ = "positions"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    instrument = Column(String, nullable=False, unique=True)
    instrument_type = Column(Enum(InstrumentType), nullable=False)
    quantity = Column(Integer, nullable=False)
    avg_buy_price = Column(Float, nullable=False)
    current_price = Column(Float, nullable=False)
    current_value = Column(Float, nullable=False)  # quantity * current_price
    pnl_pesos = Column(Float, nullable=False)  # (current_price - avg_buy_price) * quantity
    pnl_percent = Column(Float, nullable=False)  # (current_price - avg_buy_price) / avg_buy_price * 100
    pnl_vs_mep = Column(Float, nullable=True)  # comparison vs MEP alternative
    last_updated = Column(DateTime, default=datetime.now)
    
    def __repr__(self):
        return f"<Position {self.instrument}: {self.quantity} @ ${self.current_price} (P&L: {self.pnl_percent:.2f}%)>"


class Alert(Base):
    __tablename__ = "alerts"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    timestamp = Column(DateTime, default=datetime.now)
    alert_type = Column(Enum(AlertType), nullable=False)
    severity = Column(Enum(AlertSeverity), nullable=False)
    message = Column(Text, nullable=False)
    related_position = Column(String, nullable=True)  # position.instrument
    acknowledged = Column(Boolean, default=False)
    
    def __repr__(self):
        return f"<Alert {self.severity.value}: {self.message[:30]}...>"


class Analysis(Base):
    __tablename__ = "analysis"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    timestamp = Column(DateTime, default=datetime.now)
    analysis_type = Column(String, nullable=False)  # "PRE_OPERATION", "POST_OPERATION", "GENERAL"
    instrument = Column(String, nullable=True)
    data = Column(Text, nullable=False)  # JSON-encoded analysis data
    recommendation = Column(Text, nullable=True)
    
    def __repr__(self):
        return f"<Analysis {self.analysis_type} for {self.instrument or 'GENERAL'}>"


# --- NEW AGENTIC ARCHITECTURE MODELS ---

class OpportunityStatus(PyEnum):
    DETECTED = "DETECTED"
    ANALYZED = "ANALYZED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXECUTED = "EXECUTED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"

class Opportunity(Base):
    """
    Represents a trading opportunity/signal detected by an agent (e.g., Quant).
    This is the core 'Unit of Work' for the agentic pipeline.
    """
    __tablename__ = "opportunities"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    timestamp = Column(DateTime, default=datetime.now)
    source = Column(String, nullable=False)  # e.g., "Agent_Quant_v1", "Scanner_RSI"
    ticker = Column(String, nullable=False)
    signal = Column(String, nullable=False)  # "BUY", "SELL"
    score = Column(Integer, default=0)       # 0-100 confidence/priority
    rationale = Column(Text, nullable=True)  # JSON with technical/fundamental reasoning
    
    status = Column(Enum(OpportunityStatus), default=OpportunityStatus.DETECTED)
    
    # Audit trails
    risk_check_id = Column(String, nullable=True) # Link to DecisionLog
    execution_id = Column(String, nullable=True)  # Link to Operation or DecisionLog
    
    def __repr__(self):
        return f"<Opportunity {self.ticker} {self.signal} ({self.status.value})>"


class DecisionLog(Base):
    """
    Audit log for EVERY decision made by an agent.
    If an agent changes an Opportunity status, it MUST log here.
    """
    __tablename__ = "decision_logs"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    timestamp = Column(DateTime, default=datetime.now)
    agent_name = Column(String, nullable=False)  # e.g., "RiskOfficer", "TraderBot"
    action = Column(String, nullable=False)      # e.g., "APPROVE", "REJECT", "EXECUTE_ERROR"
    related_id = Column(String, nullable=True)   # Opportunity ID or Operation ID
    
    reasoning = Column(Text, nullable=False)     # Natural language explanation
    context_snapshot = Column(Text, nullable=True) # JSON snapshot of relevant state (e.g. portfolio cash)
    
    def __repr__(self):
        return f"<Decision {self.agent_name}: {self.action}>"


# Database setup
DATABASE_URL = "sqlite:///./wallstreet.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    """Initialize database - create all tables"""
    Base.metadata.create_all(bind=engine)
    print("✓ Database initialized successfully")

def get_db():
    """Get database session for dependency injection"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
