
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
)
from sqlalchemy import text

from app.config import settings


engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
)


SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db():
    from database.models import Base

    # Import activity models before create_all so their tables
    # are registered in SQLAlchemy metadata.
    try:
        import database.activity
    except ImportError:
        pass

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

        migrations = [
            """
            ALTER TABLE users
            ADD COLUMN IF NOT EXISTS language_code
            VARCHAR(10) NOT NULL DEFAULT 'en'
            """,
            """
            ALTER TABLE users
            ADD COLUMN IF NOT EXISTS language_source
            VARCHAR(10) NOT NULL DEFAULT 'auto'
            """,
            """
            ALTER TABLE memories
            ADD COLUMN IF NOT EXISTS title
            VARCHAR(200) NOT NULL DEFAULT 'Note'
            """,
            """
            ALTER TABLE memories
            ADD COLUMN IF NOT EXISTS category
            VARCHAR(50) NOT NULL DEFAULT 'general'
            """,
            """
            ALTER TABLE memories
            ADD COLUMN IF NOT EXISTS tags
            JSON NOT NULL DEFAULT '[]'
            """,
            """
            ALTER TABLE workflows
            ADD COLUMN IF NOT EXISTS chat_id BIGINT NULL
            """,
            """
            ALTER TABLE workflows
            ADD COLUMN IF NOT EXISTS scheduled_at
            TIMESTAMP WITH TIME ZONE NULL
            """,
            """
            ALTER TABLE workflows
            ADD COLUMN IF NOT EXISTS last_run_at
            TIMESTAMP WITH TIME ZONE NULL
            """,
            """
            CREATE INDEX IF NOT EXISTS
            ix_workflows_enabled_scheduled
            ON workflows (enabled, scheduled_at)
            """,
        ]

        for migration in migrations:
            await connection.execute(text(migration))


async def close_db():
    await engine.dispose()


async def check_db():
    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))
        return True
