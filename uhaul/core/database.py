"""Database connection and session management for U-Haul.

Provides SQLAlchemy engine, session factory, and utilities for database operations.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from uhaul.core.models import Base
from uhaul.core.logging import get_logger

logger = get_logger(__name__)


class Database:
    """Database connection manager."""

    def __init__(self, database_url: str, echo: bool = False):
        """Initialize database connection.

        Args:
            database_url: SQLAlchemy database URL
            echo: Whether to echo SQL statements (for debugging)
        """
        self.database_url = database_url
        self.echo = echo
        self._engine = None  # type: ignore
        self._session_factory = None  # type: ignore

    @property
    def engine(self):
        """Get or create the SQLAlchemy engine."""
        if self._engine is None:
            logger.info(f"Creating database engine: {self.database_url}")
            self._engine = create_engine(
                self.database_url,
                echo=self.echo,
                connect_args={"check_same_thread": False}
                if "sqlite" in self.database_url
                else {},
            )
            # Enable foreign keys for SQLite
            if "sqlite" in self.database_url:
                @event.listens_for(self._engine, "connect")
                def set_sqlite_pragma(dbapi_connection, connection_record):
                    cursor = dbapi_connection.cursor()
                    cursor.execute("PRAGMA foreign_keys=ON")
                    cursor.close()

        return self._engine

    @property
    def session_factory(self):
        """Get or create the session factory."""
        if self._session_factory is None:
            self._session_factory = sessionmaker(
                bind=self.engine,
                expire_on_commit=False,
            )
        return self._session_factory

    def create_tables(self) -> None:
        """Create all tables in the database."""
        logger.info("Creating database tables")
        Base.metadata.create_all(self.engine)
        logger.info("Database tables created successfully")

    def drop_tables(self) -> None:
        """Drop all tables from the database."""
        logger.warning("Dropping all database tables")
        Base.metadata.drop_all(self.engine)
        logger.info("Database tables dropped")

    @contextmanager
    def session(self) -> Generator[Session, None, None]:
        """Context manager for database sessions.

        Yields:
            SQLAlchemy session

        Example:
            with db.session() as session:
                session.add(obj)
                session.commit()
        """
        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


# Module-level singleton (initialized lazily)
_db: Database | None = None


def init_database(database_url: str, echo: bool = False) -> Database:
    """Initialize the database connection.

    Args:
        database_url: SQLAlchemy database URL
        echo: Whether to echo SQL statements

    Returns:
        Database instance
    """
    global _db
    _db = Database(database_url, echo)
    return _db


def get_database() -> Database:
    """Get the current database instance.

    Returns:
        Database instance

    Raises:
        RuntimeError: If database not initialized
    """
    global _db
    if _db is None:
        raise RuntimeError("Database not initialized. Call init_database() first.")
    return _db


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """Get a database session (convenience function).

    Yields:
        SQLAlchemy session
    """
    db = get_database()
    with db.session() as session:
        yield session
