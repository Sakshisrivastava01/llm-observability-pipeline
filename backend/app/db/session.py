import os
import ssl
from collections.abc import AsyncGenerator
from typing import Any

from app.core.config import settings
from app.core.logging import logger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


def create_ssl_context(
    ca_cert: str | None = None,
    enforce_verification: bool = True,
) -> ssl.SSLContext:
    """Creates a hardened, verified SSL context for PostgreSQL connections.

    - Uses system trust store by default.
    - Loads custom CA certificate bundle if configured via SSL_CA_CERT.
    - Strictly verifies certificates (ssl.CERT_REQUIRED).
    - Strictly verifies hostname identity (check_hostname = True).
    - NEVER disables verification or check_hostname.
    """
    ctx = ssl.create_default_context()

    if ca_cert:
        if not os.path.isfile(ca_cert):
            raise FileNotFoundError(
                f"Configured PostgreSQL SSL_CA_CERT file does not exist: {ca_cert}"
            )
        ctx.load_verify_locations(cafile=ca_cert)

    if enforce_verification:
        ctx.check_hostname = True
        ctx.verify_mode = ssl.CERT_REQUIRED

    return ctx


def get_engine_kwargs(
    database_url: str,
    environment: str = settings.ENVIRONMENT,
    ca_cert: str | None = settings.SSL_CA_CERT,
) -> dict[str, Any]:
    """Computes SQLAlchemy async engine configuration kwargs based on environment and

    database driver type.
    """
    kwargs: dict[str, Any] = {
        "pool_pre_ping": True,
        "future": True,
    }

    if "postgresql" in database_url:
        kwargs.update(
            {
                "pool_size": 20,
                "max_overflow": 10,
                "pool_recycle": 1800,
            }
        )

        is_production = environment.lower() == "production"
        requires_ssl = "ssl=require" in database_url.lower()

        # Enforce strict TLS certificate and hostname verification in production
        # or whenever ssl=require is explicitly requested in the connection string.
        if is_production or requires_ssl:
            ctx = create_ssl_context(ca_cert=ca_cert, enforce_verification=True)
            kwargs["connect_args"] = {"ssl": ctx}

    return kwargs


engine_kwargs = get_engine_kwargs(
    database_url=settings.DATABASE_URL,
    environment=settings.ENVIRONMENT,
    ca_cert=settings.SSL_CA_CERT,
)

engine = create_async_engine(
    settings.DATABASE_URL,
    **engine_kwargs,
)

async_session_factory = async_sessionmaker(
    bind=engine,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Generates an async database session context managed with safe commits, rollbacks,

    and strict session cleanup.
    """
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception as exc:
            await session.rollback()
            logger.error(
                "Database transaction rolled back due to error", error=str(exc)
            )
            raise
        finally:
            await session.close()
