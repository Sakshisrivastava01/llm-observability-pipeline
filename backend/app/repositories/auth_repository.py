from datetime import datetime, timezone
from uuid import UUID

from app.db.models.password_reset import PasswordResetToken
from app.db.models.refresh_token import RefreshToken
from app.db.models.user import User
from app.repositories.base_repository import BaseRepository
from sqlalchemy import delete, select


class AuthRepository(BaseRepository):
    async def create_password_reset_token(
        self, token: PasswordResetToken
    ) -> PasswordResetToken:
        self.db.add(token)
        await self.db.flush()
        return token

    async def delete_unused_tokens_by_user(self, user_id: UUID) -> None:
        stmt = delete(PasswordResetToken).where(
            PasswordResetToken.user_id == user_id,
            PasswordResetToken.used.is_(False),
        )
        await self.db.execute(stmt)

    async def get_active_token_by_email_and_otp(
        self, email: str, otp: str
    ) -> PasswordResetToken | None:
        stmt = (
            select(PasswordResetToken)
            .join(User, PasswordResetToken.user_id == User.id)
            .where(
                User.email == email,
                PasswordResetToken.otp == otp,
                PasswordResetToken.used.is_(False),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalars().first()

    async def delete_expired_tokens(self) -> None:
        now = datetime.now(timezone.utc)
        stmt = delete(PasswordResetToken).where(PasswordResetToken.expires_at < now)
        await self.db.execute(stmt)

    async def create_refresh_token(self, token: RefreshToken) -> RefreshToken:
        self.db.add(token)
        await self.db.flush()
        return token

    async def get_refresh_token(self, token_str: str) -> RefreshToken | None:
        stmt = select(RefreshToken).where(
            RefreshToken.token == token_str, RefreshToken.revoked.is_(False)
        )
        result = await self.db.execute(stmt)
        return result.scalars().first()

    async def revoke_refresh_tokens_by_user(self, user_id: UUID) -> None:
        stmt = select(RefreshToken).where(
            RefreshToken.user_id == user_id, RefreshToken.revoked.is_(False)
        )
        result = await self.db.execute(stmt)
        tokens = result.scalars().all()
        for t in tokens:
            t.revoked = True
        await self.db.flush()

    async def revoke_refresh_token(self, token_str: str) -> None:
        stmt = select(RefreshToken).where(
            RefreshToken.token == token_str, RefreshToken.revoked.is_(False)
        )
        result = await self.db.execute(stmt)
        token = result.scalars().first()
        if token:
            token.revoked = True
            await self.db.flush()
