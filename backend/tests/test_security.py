import pytest
from app.core.password import hash_password
from app.db.models.user import User
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.mark.anyio
async def test_secure_headers(client: AsyncClient) -> None:
    # Any GET request should have secure headers attached by middleware
    response = await client.get("/health")
    assert response.status_code == 200
    headers = response.headers
    assert headers.get("X-Frame-Options") == "DENY"
    assert "Strict-Transport-Security" in headers
    assert headers.get("X-Content-Type-Options") == "nosniff"
    assert "Content-Security-Policy" in headers


@pytest.mark.anyio
async def test_password_strength_validation(client: AsyncClient) -> None:
    # Too short
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": "strength@test.com", "password": "Sh1!", "name": "Strength"},
    )
    assert response.status_code == 422

    # No number
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "strength@test.com",
            "password": "SecurePassword!",
            "name": "Strength",
        },
    )
    assert response.status_code == 422

    # No special char
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "strength@test.com",
            "password": "SecurePassword123",
            "name": "Strength",
        },
    )
    assert response.status_code == 422


@pytest.mark.anyio
async def test_jwt_cookie_refresh_and_logout(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    # 1. Register and Login
    user = User(
        email="cookie@test.com",
        name="Cookie User",
        hashed_password=hash_password("SecurePass123!"),
    )
    db_session.add(user)
    await db_session.commit()

    # Login
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "cookie@test.com", "password": "SecurePass123!"},
    )
    assert response.status_code == 200
    # Verify secure cookie is set
    assert "refresh_token" in response.cookies

    # 2. Refresh token
    refresh_response = await client.post("/api/v1/auth/refresh")
    assert refresh_response.status_code == 200
    assert "access_token" in refresh_response.json()
    assert "refresh_token" in refresh_response.cookies

    # 3. Logout
    logout_response = await client.post("/api/v1/auth/logout")
    assert logout_response.status_code == 200
