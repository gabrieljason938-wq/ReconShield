import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple, Union
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.models.role import Role
from backend.app.models.user import User


class UserRepository:
    @staticmethod
    async def get_by_id(session: AsyncSession, user_id: str) -> Optional[User]:
        stmt = select(User).where(User.id == user_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_email(session: AsyncSession, email: str) -> Optional[User]:
        stmt = select(User).where(User.email == email.lower().strip())
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def create(session: AsyncSession, user: User) -> User:
        session.add(user)
        await session.flush()
        return user

    @staticmethod
    async def update_last_login(session: AsyncSession, user_id: Union[str, uuid.UUID]) -> None:
        stmt = (
            update(User)
            .where(User.id == user_id)
            .values(last_login_at=datetime.now(timezone.utc))
        )
        await session.execute(stmt)
        await session.flush()

    @staticmethod
    async def update_password(session: AsyncSession, user_id: Union[str, uuid.UUID], new_password_hash: str) -> None:
        stmt = (
            update(User)
            .where(User.id == user_id)
            .values(password_hash=new_password_hash)
        )
        await session.execute(stmt)
        await session.flush()

    @staticmethod
    async def get_role_by_name(session: AsyncSession, role_name: str) -> Optional[Role]:
        norm = role_name.upper().strip()
        if norm in ("SECURITY_ASSESSOR", "SECURITY ASSESSOR"):
            norm = "ASSESSOR"
        stmt = select(Role).where(Role.name == norm)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def count_active_admins(session: AsyncSession) -> int:
        stmt = (
            select(func.count(User.id))
            .join(User.roles)
            .where(Role.name == "ADMIN", User.is_active.is_(True))
        )
        result = await session.execute(stmt)
        return result.scalar_one() or 0

    @staticmethod
    async def list_users(
        session: AsyncSession,
        page: int = 1,
        page_size: int = 20,
        role: Optional[str] = None,
        is_active: Optional[bool] = None,
        search: Optional[str] = None,
    ) -> Tuple[List[User], int]:
        stmt = select(User)
        count_stmt = select(func.count(User.id))

        if role:
            norm_role = role.upper().strip()
            if norm_role in ("SECURITY_ASSESSOR", "SECURITY ASSESSOR"):
                norm_role = "ASSESSOR"
            stmt = stmt.join(User.roles).where(Role.name == norm_role)
            count_stmt = count_stmt.join(User.roles).where(Role.name == norm_role)

        if is_active is not None:
            stmt = stmt.where(User.is_active == is_active)
            count_stmt = count_stmt.where(User.is_active == is_active)

        if search:
            search_pattern = f"%{search.strip()}%"
            filter_expr = User.full_name.ilike(search_pattern) | User.email.ilike(search_pattern)
            stmt = stmt.where(filter_expr)
            count_stmt = count_stmt.where(filter_expr)

        total_res = await session.execute(count_stmt)
        total = total_res.scalar_one() or 0

        offset = (page - 1) * page_size
        stmt = stmt.order_by(User.created_at.desc()).offset(offset).limit(page_size)
        res = await session.execute(stmt)
        users = list(res.scalars().all())

        return users, total

    @staticmethod
    async def update_role(session: AsyncSession, user: User, role: Role) -> User:
        user.roles = [role]
        await session.flush()
        return user

    @staticmethod
    async def update_status(session: AsyncSession, user: User, is_active: bool) -> User:
        user.is_active = is_active
        await session.flush()
        return user

