from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine, AsyncSession
from app.config.settings import settings

engine = create_async_engine(settings.database_url,
                             echo=False,
                             future=True,
                             pool_size=10,     
                             max_overflow=20,
                             pool_recycle=1800,
                             pool_timeout=30,)

async_session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

async def async_main():
    async with engine.begin() as conn:
        await conn.execute(text("SELECT 1"))
