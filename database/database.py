async def init_db():
    from database.models import Base

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

        await connection.execute(text("""
            ALTER TABLE users
            ADD COLUMN IF NOT EXISTS language_code VARCHAR(10)
            NOT NULL DEFAULT 'en'
        """))

        await connection.execute(text("""
            ALTER TABLE users
            ADD COLUMN IF NOT EXISTS language_source VARCHAR(10)
            NOT NULL DEFAULT 'auto'
        """))