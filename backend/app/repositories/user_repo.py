"""Repository for User and Project persistence."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.project import Project
from app.models.user import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        result = await self._session.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        result = await self._session.execute(select(User).where(User.email == email.lower()))
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        email: str,
        full_name: str,
        password_hash: str,
        role: str,
    ) -> User:
        user = User(
            email=email.lower(),
            full_name=full_name,
            password_hash=password_hash,
            role=role,
            is_active=True,
        )
        self._session.add(user)
        await self._session.flush()
        return user

    async def get_or_create_default_project(self, owner: User) -> Project:
        result = await self._session.execute(
            select(Project)
            .where(Project.owner_id == owner.id)
            .order_by(Project.created_at)
            .limit(1)
        )
        project = result.scalar_one_or_none()
        if project is not None:
            return project
        project = Project(
            name=f"{owner.full_name}'s Workspace",
            description="Default workspace created automatically.",
            owner_id=owner.id,
        )
        self._session.add(project)
        await self._session.flush()
        return project

    async def get_project_by_id(self, project_id: uuid.UUID) -> Project | None:
        result = await self._session.execute(select(Project).where(Project.id == project_id))
        return result.scalar_one_or_none()
