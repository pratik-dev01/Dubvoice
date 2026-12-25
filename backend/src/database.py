import os
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BACKEND_DIR / "dubvoice.db"


def get_database_path() -> Path:
    """Return the configured SQLite database path."""
    env_path = os.getenv("DUBVOICE_DB_PATH")
    return Path(env_path).expanduser().resolve() if env_path else DEFAULT_DB_PATH


def get_database_url(db_path: Path | None = None) -> str:
    """Build a SQLAlchemy SQLite connection URL."""
    resolved = db_path if db_path is not None else get_database_path()
    return f"sqlite:///{resolved}"


DATABASE_PATH = get_database_path()
DATABASE_URL = get_database_url(DATABASE_PATH)

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)


@event.listens_for(engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session and closes it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Ensure the database directory exists and create all registered tables."""
    import models  # noqa: F401 - registers ORM models with Base.metadata

    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)


def verify_connection() -> bool:
    """Verify SQLite connectivity by running a lightweight SELECT 1 query."""
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1")).scalar_one()
            return result == 1
    except SQLAlchemyError as exc:
        raise RuntimeError(f"Database connection failed for {DATABASE_PATH}: {exc}") from exc


if __name__ == "__main__":
    init_db()
    ok = verify_connection()
    print(f"Database path: {DATABASE_PATH}")
    print(f"Connection OK: {ok}")
