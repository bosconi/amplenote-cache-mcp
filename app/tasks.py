import json
import logging

from datetime import datetime
from typing import Literal, Optional

from pydantic import ValidationError

from .database import DatabaseConnection
from .models import Task, TaskAttrs, TaskContent, TaskQuery


logger = logging.getLogger(__name__)

TASK_COLUMNS = """
    id, uuid, local_uuid, remote_uuid, deleted, calendar_sync_required, notify_at, attrs,
    content, due, done, is_scheduled_bullet, parent_uuid
"""

TASK_SELECT = f"SELECT {TASK_COLUMNS} FROM tasks"


def _bool_from_int(value: int) -> bool:
    return value != 0


def _timestamp_or_none(value: int | None) -> datetime | None:
    if value is None or value == 0:
        return None
    return datetime.fromtimestamp(value)


def _apply_deleted_done_filters(
    query: str,
    params: list,
    include_deleted: bool,
    include_done: bool,
) -> str:
    if not include_deleted:
        query += " AND (deleted IS NULL OR deleted = 0)"
    if not include_done:
        query += " AND (done IS NULL OR done = 0)"
    return query


def _match_flags_filter(
    flags: str,
    filter_type: Literal["urgent", "important", "both", "none", "any"],
) -> bool:
    has_urgent = "U" in flags
    has_important = "I" in flags

    if filter_type == "urgent":
        return has_urgent and not has_important
    elif filter_type == "important":
        return has_important and not has_urgent
    elif filter_type == "both":
        return has_urgent and has_important
    elif filter_type == "none":
        return not has_urgent and not has_important
    elif filter_type == "any":
        return has_urgent or has_important
    return False


class TasksService:
    def __init__(self, db_connection: DatabaseConnection):
        self.db_connection = db_connection

    @staticmethod
    def _parse_task_attrs(attrs_json: str | None) -> TaskAttrs | None:
        if not attrs_json:
            return None
        try:
            data = json.loads(attrs_json)
            return TaskAttrs(**data)
        except (json.JSONDecodeError, ValidationError) as e:
            logger.warning("Failed to parse task attrs: %s", e)
            return None

    @staticmethod
    def _parse_task_content(content_json: str | None) -> TaskContent | None:
        if not content_json:
            return None
        try:
            data = json.loads(content_json)
            return TaskContent.model_validate(data)
        except (json.JSONDecodeError, ValidationError) as e:
            logger.warning("Failed to parse task content: %s", e)
            return None

    def _row_to_task(
        self,
        row: tuple,
        attrs_override: TaskAttrs | None = None,
        content_override: TaskContent | None = None,
    ) -> Task:
        return {
            "id": row[0],
            "uuid": row[1],
            "local_uuid": row[2],
            "remote_uuid": row[3],
            "deleted": _bool_from_int(row[4]),
            "calendar_sync_required": _bool_from_int(row[5]),
            "notify_at": _timestamp_or_none(row[6]),
            "attrs": attrs_override if attrs_override is not None else self._parse_task_attrs(row[7]),
            "content": content_override if content_override is not None else self._parse_task_content(row[8]),
            "due": _timestamp_or_none(row[9]),
            "done": _bool_from_int(row[10]),
            "is_scheduled_bullet": _bool_from_int(row[11]),
            "parent_uuid": row[12],
        }

    def search_tasks(
        self,
        query: str,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Task]:
        with self.db_connection.readonly_cursor() as cursor:
            sql_query = f"{TASK_SELECT} WHERE content LIKE ?"
            params: list = [f"%{query}%"]

            sql_query += " LIMIT ? OFFSET ?"
            params.extend([str(limit), str(offset)])
            cursor.execute(sql_query, params)

            return [self._row_to_task(row) for row in cursor.fetchall()]

    def list_tasks(
        self,
        limit: int = 20,
        offset: int = 0,
        include_deleted: bool = False,
        include_done: bool = False,
    ) -> list[Task]:
        with self.db_connection.readonly_cursor() as cursor:
            query = f"{TASK_SELECT} WHERE 1=1"
            params: list = []

            query = _apply_deleted_done_filters(query, params, include_deleted, include_done)

            query += " ORDER BY attrs->>'createdAt' LIMIT ? OFFSET ?"
            params.extend([limit, offset])

            cursor.execute(query, params)

            return [self._row_to_task(row) for row in cursor.fetchall()]

    def get_tasks_by_note(self, note_uuid: str, include_deleted: bool = False, include_done: bool = False) -> list[Task]:
        """Get all tasks associated with a specific note by searching task content."""
        with self.db_connection.readonly_cursor() as cursor:
            query = f"{TASK_SELECT} WHERE content LIKE ?"
            params: list = [f"%{note_uuid}%"]

            query = _apply_deleted_done_filters(query, params, include_deleted, include_done)
            query += " ORDER BY due ASC"

            cursor.execute(query, params)

            return [self._row_to_task(row) for row in cursor.fetchall()]

    def get_tasks_by_created_date(
        self,
        start_date: Optional[int] = None,
        end_date: Optional[int] = None,
        limit: int = 20,
        include_deleted: bool = False,
        include_done: bool = False
    ) -> list[Task]:
        """Get tasks filtered by creation date from the attrs JSON field."""
        with self.db_connection.readonly_cursor() as cursor:
            query = f"{TASK_SELECT} WHERE attrs IS NOT NULL"
            params: list = []

            query = _apply_deleted_done_filters(query, params, include_deleted, include_done)

            cursor.execute(query, params)

            results = []
            for row in cursor.fetchall():
                attrs = self._parse_task_attrs(row[7])

                if not attrs or attrs.created_at is None:
                    continue
                if start_date is not None and attrs.created_at < start_date:
                    continue
                if end_date is not None and attrs.created_at > end_date:
                    continue

                results.append(self._row_to_task(row, attrs_override=attrs))

            results.sort(key=lambda x: x["attrs"].created_at if x["attrs"] else 0, reverse=True)
            return results[:limit]

    def get_tasks_ordered_by_points(
        self,
        limit: int = 20,
        include_deleted: bool = False,
        include_done: bool = False,
        ascending: bool = False
    ) -> list[Task]:
        """Get tasks ordered by their point values from the attrs JSON field."""
        with self.db_connection.readonly_cursor() as cursor:
            query = f"{TASK_SELECT} WHERE attrs IS NOT NULL"
            params: list = []

            query = _apply_deleted_done_filters(query, params, include_deleted, include_done)

            cursor.execute(query, params)

            results = []
            for row in cursor.fetchall():
                attrs = self._parse_task_attrs(row[7])

                if not attrs or attrs.points is None:
                    continue

                results.append(self._row_to_task(row, attrs_override=attrs))

            results.sort(key=lambda x: x["attrs"].points if x["attrs"] else 0, reverse=not ascending)
            return results[:limit]

    def get_tasks_by_priority_flags(
        self,
        priority_filter: Literal["urgent", "important", "both", "none"],
        limit: int = 20,
        include_deleted: bool = False,
        include_done: bool = False
    ) -> list[Task]:
        """Get tasks filtered by priority flags (urgent, important) from the attrs JSON field."""
        with self.db_connection.readonly_cursor() as cursor:
            query = f"{TASK_SELECT} WHERE 1=1"
            params: list = []

            query = _apply_deleted_done_filters(query, params, include_deleted, include_done)

            cursor.execute(query, params)

            results = []
            for row in cursor.fetchall():
                attrs = self._parse_task_attrs(row[7])
                flags = attrs.flags if attrs and attrs.flags else ""

                if not _match_flags_filter(flags, priority_filter):
                    continue

                results.append(self._row_to_task(row, attrs_override=attrs))

            return results[:limit]

    def query_tasks(self, query: TaskQuery) -> list[Task]:
        """Advanced task querying with comprehensive filtering capabilities."""
        with self.db_connection.readonly_cursor() as cursor:
            sql_query = f"{TASK_SELECT} WHERE 1=1"
            params: list = []

            sql_query = _apply_deleted_done_filters(sql_query, params, query.include_deleted, query.include_done)

            if query.has_due_date is not None:
                if query.has_due_date:
                    sql_query += " AND due IS NOT NULL"
                else:
                    sql_query += " AND due IS NULL"

            if query.due_after is not None:
                sql_query += " AND due >= ?"
                params.append(query.due_after)

            if query.due_before is not None:
                sql_query += " AND due <= ?"
                params.append(query.due_before)

            if query.content_search:
                sql_query += " AND content LIKE ?"
                params.append(f"%{query.content_search}%")

            cursor.execute(sql_query, params)

            results = []
            for row in cursor.fetchall():
                attrs = self._parse_task_attrs(row[7])
                content = self._parse_task_content(row[8])

                # Apply attrs-based range filters
                if query.min_points is not None:
                    if not attrs or attrs.points is None or attrs.points < query.min_points:
                        continue
                if query.max_points is not None:
                    if not attrs or attrs.points is None or attrs.points > query.max_points:
                        continue

                if query.min_victory_value is not None:
                    if not attrs or attrs.victory_value is None or attrs.victory_value < query.min_victory_value:
                        continue
                if query.max_victory_value is not None:
                    if not attrs or attrs.victory_value is None or attrs.victory_value > query.max_victory_value:
                        continue

                if query.min_streak_count is not None:
                    if not attrs or attrs.streak_count is None or attrs.streak_count < query.min_streak_count:
                        continue
                if query.max_streak_count is not None:
                    if not attrs or attrs.streak_count is None or attrs.streak_count > query.max_streak_count:
                        continue

                if query.created_after is not None:
                    if not attrs or attrs.created_at is None or attrs.created_at < query.created_after:
                        continue
                if query.created_before is not None:
                    if not attrs or attrs.created_at is None or attrs.created_at > query.created_before:
                        continue

                if query.completed_after is not None:
                    if not attrs or attrs.completed_at is None or attrs.completed_at < query.completed_after:
                        continue
                if query.completed_before is not None:
                    if not attrs or attrs.completed_at is None or attrs.completed_at > query.completed_before:
                        continue

                if query.start_after is not None:
                    if not attrs or attrs.start_at is None or attrs.start_at < query.start_after:
                        continue
                if query.start_before is not None:
                    if not attrs or attrs.start_at is None or attrs.start_at > query.start_before:
                        continue

                # Apply flags filter
                if query.flags_filter is not None:
                    flags = attrs.flags if attrs and attrs.flags else ""
                    if not _match_flags_filter(flags, query.flags_filter):
                        continue

                if query.has_flags is not None:
                    flags = attrs.flags if attrs and attrs.flags else ""
                    if not all(flag in flags for flag in query.has_flags):
                        continue

                if query.has_duration is not None:
                    has_duration = attrs and attrs.duration is not None
                    if query.has_duration != has_duration:
                        continue

                if query.duration_equals is not None:
                    if not attrs or attrs.duration != query.duration_equals:
                        continue

                if query.is_recurring is not None:
                    is_recurring = attrs and attrs.repeat is not None
                    if query.is_recurring != is_recurring:
                        continue

                if query.has_references is not None:
                    has_references = attrs and attrs.references is not None and len(attrs.references) > 0
                    if query.has_references != has_references:
                        continue

                if query.references_uuid is not None:
                    if not attrs or not attrs.references or query.references_uuid not in attrs.references:
                        continue

                results.append(self._row_to_task(row, attrs_override=attrs, content_override=content))

            # Apply sorting
            if query.sort_by == "points":
                results.sort(
                    key=lambda x: x["attrs"].points if x["attrs"] and x["attrs"].points else 0,
                    reverse=query.sort_descending
                )
            elif query.sort_by == "created":
                results.sort(
                    key=lambda x: x["attrs"].created_at if x["attrs"] and x["attrs"].created_at else 0,
                    reverse=query.sort_descending
                )
            elif query.sort_by == "completed":
                results.sort(
                    key=lambda x: x["attrs"].completed_at if x["attrs"] and x["attrs"].completed_at else 0,
                    reverse=query.sort_descending
                )
            elif query.sort_by == "victory_value":
                results.sort(
                    key=lambda x: x["attrs"].victory_value if x["attrs"] and x["attrs"].victory_value else 0,
                    reverse=query.sort_descending
                )
            elif query.sort_by == "streak_count":
                results.sort(
                    key=lambda x: x["attrs"].streak_count if x["attrs"] and x["attrs"].streak_count else 0,
                    reverse=query.sort_descending
                )
            else:
                results.sort(
                    key=lambda x: x["due"].timestamp() if x["due"] else float('inf'),
                    reverse=query.sort_descending
                )

            start_idx = query.offset
            end_idx = start_idx + query.limit
            return results[start_idx:end_idx]
