import pytest
from app.core.config import Settings
from httpx import AsyncClient


@pytest.mark.anyio
async def test_default_development_config_valid() -> None:
    """Verifies that the default development configuration instantiates successfully."""
    s = Settings(ENVIRONMENT="development")
    assert s.ENVIRONMENT == "development"
    assert s.JWT_SECRET_KEY is not None


@pytest.mark.anyio
async def test_production_rejects_missing_jwt_secret() -> None:
    """Verifies that production requires a JWT secret."""
    with pytest.raises(ValueError, match="Production JWT_SECRET_KEY must be set"):
        Settings(ENVIRONMENT="production", JWT_SECRET_KEY="")


@pytest.mark.anyio
async def test_production_rejects_short_jwt_secret() -> None:
    """Verifies that production rejects weak JWT secrets with fewer than 32 characters."""
    with pytest.raises(ValueError, match="at least 32 characters"):
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY="short-secret-under-32-chars",
        )


@pytest.mark.anyio
async def test_production_rejects_known_default_jwt_secrets() -> None:
    """Verifies that production rejects known committed default/placeholder secrets."""
    known_leaked = "3aef6678ab22cd4f11f43a992bc80918731558291a1a5b827e8a939f8df2d2b5"
    with pytest.raises(ValueError, match="cannot use a known default or placeholder"):
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY=known_leaked,
        )


@pytest.mark.anyio
async def test_production_accepts_strong_jwt_secret() -> None:
    """Verifies that production accepts a valid 256-bit high-entropy secret."""
    strong_key = "e87f1a94cb221a8d0528ef0a43bc9194218a55029419b48ef72183cfa11079ab"
    s = Settings(
        ENVIRONMENT="production",
        JWT_SECRET_KEY=strong_key,
    )
    assert s.JWT_SECRET_KEY == strong_key


@pytest.mark.anyio
async def test_production_rejects_insecure_admin_secrets() -> None:
    """Verifies that production rejects default administrative secrets."""
    strong_jwt = "e87f1a94cb221a8d0528ef0a43bc9194218a55029419b48ef72183cfa11079ab"
    with pytest.raises(ValueError, match="cannot use known default/placeholder"):
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY=strong_jwt,
            ADMIN_SECRET_KEY="seed-secret-2024",
        )


@pytest.mark.anyio
async def test_admin_seed_disabled_when_secret_unset(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verifies that /admin/seed is disabled when ADMIN_SECRET_KEY is empty."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "ADMIN_SECRET_KEY", "")
    response = await client.post(
        "/api/v1/admin/seed",
        headers={"X-Admin-Key": "some-random-key"},
    )
    assert response.status_code == 403
    assert "ADMIN_SECRET_KEY is not configured" in response.json()["detail"]


@pytest.mark.anyio
async def test_admin_seed_rejects_old_hardcoded_fallback(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verifies that the old hardcoded fallback 'seed-secret-2024' is no longer accepted."""
    from app.core.config import settings

    monkeypatch.setattr(
        settings, "ADMIN_SECRET_KEY", "real-configured-high-entropy-admin-key-1234"
    )
    response = await client.post(
        "/api/v1/admin/seed",
        headers={"X-Admin-Key": "seed-secret-2024"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Forbidden"


@pytest.mark.anyio
async def test_admin_seed_rejects_invalid_key(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verifies that invalid keys are rejected with 403."""
    from app.core.config import settings

    monkeypatch.setattr(
        settings, "ADMIN_SECRET_KEY", "real-configured-high-entropy-admin-key-1234"
    )
    response = await client.post(
        "/api/v1/admin/seed",
        headers={"X-Admin-Key": "wrong-key"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Forbidden"
