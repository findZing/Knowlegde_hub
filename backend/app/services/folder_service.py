"""Nested folder hierarchy service with cycle protection and safe deletion modes."""

from typing import Literal
from uuid import UUID

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationError
from app.core.security import validate_color_value
from app.models.article import Article
from app.models.board import Board
from app.models.project import Folder
from app.models.storage import StorageSource
from app.repositories.folder_repo import FolderRepository
from app.schemas.common import ActorContext
from app.schemas.folder import FolderCreateRequest, FolderResponse, FolderUpdateRequest
from app.services.project_service import ProjectService, actor_to_summary
from app.services.sse_bus import get_sse_bus


class FolderService:
    """Manage multi-level folder trees for `storage`, `articles`, and `boards`."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = FolderRepository(session)
        self.project_svc = ProjectService(session)

    async def list_tree(
        self, actor: ActorContext, project_id: UUID, module: str
    ) -> list[FolderResponse]:
        """Return nested folder tree for a project module with item counts."""
        if module not in ("storage", "articles", "boards"):
            raise ValidationError("Invalid folder module. Must be storage, articles, or boards.")
        await self.project_svc.require_access(actor, project_id, min_role="viewer")

        folders = await self.repo.list_by_module(project_id, module)
        counts = await self.repo.get_item_counts(project_id, module)

        nodes: dict[UUID, FolderResponse] = {
            f.id: FolderResponse(
                id=f.id,
                project_id=f.project_id,
                module=f.module,
                parent_id=f.parent_id,
                name=f.name,
                color=f.color,
                icon=f.icon,
                sort_order=f.sort_order,
                item_count=counts.get(f.id, 0),
                children=[],
                created_at=f.created_at,
                updated_at=f.updated_at,
            )
            for f in folders
        }

        roots: list[FolderResponse] = []
        for f in folders:
            node = nodes[f.id]
            if f.parent_id is not None and f.parent_id in nodes:
                nodes[f.parent_id].children.append(node)
            else:
                roots.append(node)
        return roots

    async def create_folder(
        self, actor: ActorContext, project_id: UUID, payload: FolderCreateRequest
    ) -> FolderResponse:
        """Create a folder (or subfolder) inside a project module."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        if payload.parent_id is not None:
            parent = await self.repo.get_by_id(project_id, payload.parent_id)
            if parent is None or parent.module != payload.module:
                raise NotFoundError("Parent folder not found in this module.")

        folder = Folder(
            project_id=project_id,
            module=payload.module,
            parent_id=payload.parent_id,
            name=payload.name.strip(),
            color=validate_color_value(payload.color) or "neutral",
            icon=payload.icon,
            sort_order=payload.sort_order,
            created_by_user_id=actor.user_id,
            created_by_bot_id=actor.bot_id,
        )
        self.session.add(folder)
        await self.session.flush()
        await self.project_svc.record_activity(
            project_id=project_id,
            actor=actor,
            action="folder.created",
            entity_type="folder",
            entity_id=folder.id,
            entity_title=folder.name,
            metadata={"module": folder.module},
        )
        await self.session.commit()
        await self.session.refresh(folder)

        await get_sse_bus().publish(
            project_id=project_id,
            event_name="folder.changed",
            entity_type="folder",
            entity_id=folder.id,
            actor=actor_to_summary(actor),
            extra={"module": folder.module},
        )
        return FolderResponse(
            id=folder.id,
            project_id=folder.project_id,
            module=folder.module,
            parent_id=folder.parent_id,
            name=folder.name,
            color=folder.color,
            icon=folder.icon,
            sort_order=folder.sort_order,
            item_count=0,
            children=[],
            created_at=folder.created_at,
            updated_at=folder.updated_at,
        )

    async def update_folder(
        self, actor: ActorContext, project_id: UUID, folder_id: UUID, payload: FolderUpdateRequest
    ) -> FolderResponse:
        """Rename, recolor, reorder, or move a folder while preventing hierarchy cycles."""
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        folder = await self.repo.get_by_id(project_id, folder_id)
        if folder is None:
            raise NotFoundError("Folder not found.")

        if payload.move_to_root:
            folder.parent_id = None
        elif payload.parent_id is not None:
            if payload.parent_id == folder.id:
                raise ValidationError("A folder cannot be its own parent.")
            new_parent = await self.repo.get_by_id(project_id, payload.parent_id)
            if new_parent is None or new_parent.module != folder.module:
                raise NotFoundError("Target parent folder not found in this module.")

            # Walk ancestors of new_parent to reject cycles
            all_folders = {
                f.id: f for f in await self.repo.list_by_module(project_id, folder.module)
            }
            cursor: UUID | None = new_parent.id
            visited: set[UUID] = set()
            while cursor is not None:
                if cursor == folder.id:
                    raise ValidationError("Cannot move a folder inside its own descendant.")
                if cursor in visited:
                    break
                visited.add(cursor)
                parent_node = all_folders.get(cursor)
                cursor = parent_node.parent_id if parent_node else None
            folder.parent_id = new_parent.id

        if payload.name is not None:
            folder.name = payload.name.strip()
        if payload.color is not None:
            folder.color = validate_color_value(payload.color) or folder.color
        if payload.icon is not None:
            folder.icon = payload.icon
        if payload.sort_order is not None:
            folder.sort_order = payload.sort_order

        await self.session.commit()
        await self.session.refresh(folder)

        await get_sse_bus().publish(
            project_id=project_id,
            event_name="folder.changed",
            entity_type="folder",
            entity_id=folder.id,
            actor=actor_to_summary(actor),
            extra={"module": folder.module},
        )
        counts = await self.repo.get_item_counts(project_id, folder.module)
        return FolderResponse(
            id=folder.id,
            project_id=folder.project_id,
            module=folder.module,
            parent_id=folder.parent_id,
            name=folder.name,
            color=folder.color,
            icon=folder.icon,
            sort_order=folder.sort_order,
            item_count=counts.get(folder.id, 0),
            children=[],
            created_at=folder.created_at,
            updated_at=folder.updated_at,
        )

    async def delete_folder(
        self,
        actor: ActorContext,
        project_id: UUID,
        folder_id: UUID,
        *,
        mode: Literal["move_to_parent", "cascade_items"] = "move_to_parent",
    ) -> None:
        """Delete a folder safely (`move_to_parent` by default, or `cascade_items`).

        Args:
            actor: Caller context.
            project_id: Project UUID.
            folder_id: Folder UUID to delete.
            mode: `move_to_parent` promotes child folders and items up one level;
                  `cascade_items` deletes child folders and unfiles/moves items to root.
        """
        await self.project_svc.require_access(actor, project_id, min_role="editor")
        folder = await self.repo.get_by_id(project_id, folder_id)
        if folder is None:
            raise NotFoundError("Folder not found.")

        module = folder.module
        item_model: type[StorageSource] | type[Article] | type[Board]
        if module == "storage":
            item_model = StorageSource
        elif module == "articles":
            item_model = Article
        else:
            item_model = Board

        if mode == "move_to_parent":
            await self.session.execute(
                update(Folder)
                .where(Folder.project_id == project_id, Folder.parent_id == folder.id)
                .values(parent_id=folder.parent_id)
            )
            await self.session.execute(
                update(item_model)
                .where(item_model.project_id == project_id, item_model.folder_id == folder.id)
                .values(folder_id=folder.parent_id)
            )
        else:
            # Unfile items in deleted subtree so ON DELETE SET NULL or explicit unfile applies
            await self.session.execute(
                update(item_model)
                .where(item_model.project_id == project_id, item_model.folder_id == folder.id)
                .values(folder_id=None)
            )

        await self.session.delete(folder)
        await self.session.commit()

        await get_sse_bus().publish(
            project_id=project_id,
            event_name="folder.changed",
            entity_type="folder",
            entity_id=folder_id,
            actor=actor_to_summary(actor),
            extra={"module": module},
        )
