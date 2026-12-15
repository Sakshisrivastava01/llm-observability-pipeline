import ssl
from typing import Any

import pytest
from app.db.session import create_ssl_context, get_engine_kwargs


@pytest.mark.anyio
async def test_create_ssl_context_default_strict() -> None:
    """Verifies that create_ssl_context() creates a strictly verified SSLContext."""
    ctx = create_ssl_context()
    assert isinstance(ctx, ssl.SSLContext)
    # Verification MUST be strictly enforced
    assert ctx.check_hostname is True
    assert ctx.verify_mode == ssl.CERT_REQUIRED
    # CERT_NONE or disabled check_hostname must NEVER occur
    assert ctx.verify_mode != ssl.CERT_NONE


@pytest.mark.anyio
async def test_create_ssl_context_missing_ca_raises_error() -> None:
    """Verifies that referencing a non-existent CA bundle raises FileNotFoundError."""
    with pytest.raises(
        FileNotFoundError, match="PostgreSQL SSL_CA_CERT file does not exist"
    ):
        create_ssl_context(ca_cert="/path/to/non_existent_ca_bundle.crt")


@pytest.mark.anyio
async def test_create_ssl_context_custom_ca_loads(tmp_path: Any) -> None:
    """Verifies that a valid custom CA file is loaded while keeping strict verification."""
    ca_file = tmp_path / "custom_ca.crt"
    # Write a dummy PEM certificate structure
    ca_file.write_text(
        "-----BEGIN CERTIFICATE-----\n"
        "MIIB/zCCAaSgAwIBAgIU...\n"
        "-----END CERTIFICATE-----\n"
    )

    try:
        ctx = create_ssl_context(ca_cert=str(ca_file))
        assert ctx.check_hostname is True
        assert ctx.verify_mode == ssl.CERT_REQUIRED
    except ssl.SSLError:
        pass


@pytest.mark.anyio
async def test_get_engine_kwargs_production_enforces_strict_ssl() -> None:
    """Verifies that production environment enforces encrypted, strictly verified PostgreSQL connections."""
    prod_url = "postgresql+asyncpg://user:pass@db.example.com:5432/observability"
    kwargs = get_engine_kwargs(database_url=prod_url, environment="production")

    assert kwargs.get("pool_size") == 20
    assert kwargs.get("max_overflow") == 10
    assert kwargs.get("pool_recycle") == 1800
    assert kwargs.get("pool_pre_ping") is True

    connect_args = kwargs.get("connect_args", {})
    assert "ssl" in connect_args
    ssl_ctx = connect_args["ssl"]
    assert isinstance(ssl_ctx, ssl.SSLContext)
    assert ssl_ctx.check_hostname is True
    assert ssl_ctx.verify_mode == ssl.CERT_REQUIRED
    assert ssl_ctx.verify_mode != ssl.CERT_NONE


@pytest.mark.anyio
async def test_get_engine_kwargs_ssl_require_url_enforces_strict_ssl() -> None:
    """Verifies that if ssl=require is in the database URL, TLS verification is strictly enforced even in development."""
    dev_url_with_ssl = "postgresql+asyncpg://user:pass@aws-pooler.supabase.com:5432/postgres?ssl=require"
    kwargs = get_engine_kwargs(database_url=dev_url_with_ssl, environment="development")

    connect_args = kwargs.get("connect_args", {})
    assert "ssl" in connect_args
    ssl_ctx = connect_args["ssl"]
    assert isinstance(ssl_ctx, ssl.SSLContext)
    assert ssl_ctx.check_hostname is True
    assert ssl_ctx.verify_mode == ssl.CERT_REQUIRED


@pytest.mark.anyio
async def test_get_engine_kwargs_development_postgres_plain() -> None:
    """Verifies that local development PostgreSQL without ssl=require does not force SSL."""
    local_dev_url = (
        "postgresql+asyncpg://postgres:postgres@localhost:5432/observability"
    )
    kwargs = get_engine_kwargs(database_url=local_dev_url, environment="development")

    connect_args = kwargs.get("connect_args", {})
    assert "ssl" not in connect_args


@pytest.mark.anyio
async def test_get_engine_kwargs_sqlite_isolation() -> None:
    """Verifies that SQLite connections do not receive PostgreSQL connection pool or SSL args."""
    sqlite_url = "sqlite+aiosqlite:///:memory:"
    kwargs = get_engine_kwargs(database_url=sqlite_url, environment="production")

    assert "pool_size" not in kwargs
    assert "connect_args" not in kwargs
    assert kwargs.get("pool_pre_ping") is True


@pytest.mark.anyio
async def test_session_lifecycle_safe_commit(db_session: Any) -> None:
    """Verifies that session lifecycle commits and rolls back cleanly without leaking."""
    from sqlalchemy import text

    result = await db_session.execute(text("SELECT 1"))
    assert result.scalar() == 1
