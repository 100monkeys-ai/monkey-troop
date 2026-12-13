"""Database models and connection management."""

import os
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    JSON,
    BigInteger,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    create_engine,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("DATABASE_URL environment variable is not set")


def normalize_database_url(url: str) -> str:
    """Pin a bare PostgreSQL URL to the psycopg2 driver.

    SQLAlchemy 2.1 resolves ``postgresql://`` to psycopg 3, which is not installed here; the
    deployed DATABASE_URL (bin/setup-coordinator-stack.sh) is a bare ``postgresql://``. An
    explicit driver (``postgresql+<driver>://``) and every other database are left as they are.
    """
    for bare in ("postgresql://", "postgres://"):
        if url.startswith(bare):
            return url.replace(bare, "postgresql+psycopg2://", 1)
    return url


# Use dynamic engine creation to allow easier testing overrides
def create_db_engine(url: Optional[str] = None):
    return create_engine(normalize_database_url(url or DATABASE_URL))


engine = create_db_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class AuditLog(Base):
    """Audit log entries stored in PostgreSQL."""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True, nullable=False)
    event_type = Column(String(50), index=True, nullable=False)
    user_id = Column(String(255), index=True, nullable=True)
    ip_address = Column(String(45), nullable=True)
    details = Column(JSON, nullable=True)


class User(Base):
    """User account with credit balance."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    public_key = Column(String, unique=True, nullable=False)  # Wallet address
    balance_seconds = Column(BigInteger, default=3600)  # Start with 1 free hour
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    nodes = relationship(
        "Node",
        primaryjoin="User.id == foreign(Node.owner_id)",
        back_populates="owner",
    )
    transactions_sent = relationship(
        "Transaction",
        primaryjoin="User.id == foreign(Transaction.requester_id)",
        back_populates="requester",
    )


class Node(Base):
    """GPU node in the network."""

    __tablename__ = "nodes"

    id = Column(Integer, primary_key=True, index=True)
    node_id = Column(String(50), unique=True, nullable=False)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    owner_public_key = Column(String, nullable=False, index=True)
    tailscale_ip = Column(String(45), nullable=True)
    status = Column(String(20), default="IDLE")
    models = Column(String, nullable=True)  # Comma-separated list

    multiplier = Column(Float, default=1.0)  # Credit multiplier based on hardware
    benchmark_score = Column(Float)  # Seconds to complete standard task
    trust_score = Column(Integer, default=100)  # Reputation
    total_jobs_completed = Column(Integer, default=0)
    hardware_model = Column(String, nullable=True)
    last_benchmark = Column(DateTime, nullable=True)

    # Relationships
    owner = relationship(
        "User",
        primaryjoin="User.id == foreign(Node.owner_id)",
        back_populates="nodes",
    )
    transactions = relationship(
        "Transaction",
        primaryjoin="Node.id == foreign(Transaction.worker_node_id)",
        back_populates="worker_node",
    )


class Transaction(Base):
    """Credit transaction ledger."""

    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(String, nullable=True)  # Can be null for system grants

    requester_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    worker_node_id = Column(Integer, ForeignKey("nodes.id"), nullable=True)

    from_user = Column(String, index=True, nullable=True)  # Public Key
    to_user = Column(String, index=True, nullable=True)  # Public Key

    requester_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=True)
    worker_node_id = Column(Integer, ForeignKey("nodes.id"), index=True, nullable=True)

    node_id = Column(String, nullable=True)

    duration_seconds = Column(Integer, nullable=False)
    credits_transferred = Column(Float, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    meta_data = Column(JSON, nullable=True)

    # Relationships
    requester = relationship(
        "User",
        primaryjoin="User.id == foreign(Transaction.requester_id)",
        back_populates="transactions_sent",
    )
    worker_node = relationship(
        "Node",
        primaryjoin="Node.id == foreign(Transaction.worker_node_id)",
        back_populates="transactions",
    )


class NodeReputationModel(Base):
    """Node reputation tracking data."""

    __tablename__ = "node_reputations"

    id = Column(Integer, primary_key=True, index=True)
    node_id = Column(
        String(50), ForeignKey("nodes.node_id"), unique=True, nullable=False, index=True
    )
    score = Column(Float, default=0.5, nullable=False)
    availability = Column(Float, default=1.0, nullable=False)
    reliability = Column(Float, default=1.0, nullable=False)
    performance = Column(Float, default=1.0, nullable=False)
    total_jobs = Column(Integer, default=0, nullable=False)
    successful_jobs = Column(Integer, default=0, nullable=False)
    failed_jobs = Column(Integer, default=0, nullable=False)
    total_heartbeats_expected = Column(Integer, default=0, nullable=False)
    total_heartbeats_received = Column(Integer, default=0, nullable=False)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow)


def init_db():
    """Initialize database tables."""
    Base.metadata.create_all(bind=engine)


def get_db():
    """Dependency to get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
