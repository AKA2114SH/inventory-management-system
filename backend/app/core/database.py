from sqlalchemy.ext.asyncio import (
    AsyncSession,
    create_async_engine,
    async_sessionmaker,
    AsyncEngine,
)
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base
from typing import AsyncGenerator
from app.core.config import settings

# Normalize PostgreSQL URLs for the asyncpg SQLAlchemy dialect.
db_url = settings.DATABASE_URL
if db_url:
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql+asyncpg://", 1)
    elif db_url.startswith("postgresql://"):
        db_url = db_url.replace("postgresql://", "postgresql+asyncpg://", 1)
    elif db_url.startswith("postgresql+asyncpg://"):
        pass

    # sslmode and channel_binding are libpq parameters, not asyncpg URL
    # parameters. Remove them from the URL and configure TLS via asyncpg's
    # supported "ssl" connect argument instead.
    parsed_url = make_url(db_url)
    query_params = dict(parsed_url.query)
    query_params.pop("sslmode", None)
    query_params.pop("channel_binding", None)
    db_url = str(parsed_url.set(query=query_params))

# Neon/PostgreSQL requires TLS. asyncpg accepts the "ssl" connect argument.
engine: AsyncEngine = create_async_engine(
    db_url,
    echo=settings.DEBUG,
    pool_size=settings.DATABASE_POOL_SIZE,
    max_overflow=settings.DATABASE_MAX_OVERFLOW,
    pool_pre_ping=True,
    connect_args={"ssl": "require"},
)

# Create async session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

# Base class for models
Base = declarative_base()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency to get database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
