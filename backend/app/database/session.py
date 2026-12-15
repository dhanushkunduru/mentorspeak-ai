from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker
from app.core.config import settings

database_url = settings.database_url
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
elif database_url.startswith("postgresql://"):
    database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)
connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
engine = create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def ensure_sqlite_compatibility():
    if not settings.database_url.startswith("sqlite"):
        return
    inspector=inspect(engine)
    if "profiles" in inspector.get_table_names():
        columns={column["name"] for column in inspector.get_columns("profiles")}
        if "name" not in columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE profiles ADD COLUMN name VARCHAR(80) NOT NULL DEFAULT ''"))
        if "focus_areas" not in columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE profiles ADD COLUMN focus_areas JSON NOT NULL DEFAULT '[]'"))
    if "lesson_progress" in inspector.get_table_names():
        columns={column["name"] for column in inspector.get_columns("lesson_progress")}
        if "content" not in columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE lesson_progress ADD COLUMN content JSON NOT NULL DEFAULT '{}'"))
        if "lesson_id" not in columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE lesson_progress ADD COLUMN lesson_id INTEGER REFERENCES lessons(id) ON DELETE CASCADE"))
