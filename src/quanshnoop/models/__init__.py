"""
SQLAlchemy database models for Quanshnoop.

This module defines the database schema for activity logging and
configuration persistence.

Models:
    - Activity: Radio activity detection records
    - SurveySignal: Aggregated signal records for survey mode
    - SignalDetection: Individual detection events for detailed analysis
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

# Base class for all models
Base = declarative_base()

# Import models after Base is defined to avoid circular imports
from .activity import Activity  # noqa: E402
from .survey import SignalDetection, SurveySignal  # noqa: E402

__all__ = ["Base", "Activity", "SurveySignal", "SignalDetection", "init_db"]


def init_db(database_url: str) -> sessionmaker[Session]:
    """
    Initialize database connection and create tables.

    Args:
        database_url: SQLAlchemy database URL

    Returns:
        Configured sessionmaker for creating database sessions
    """
    engine = create_engine(database_url, echo=False)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)
