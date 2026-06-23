"""
Amplenote MCP Server

A FastMCP server that provides access to your Amplenote SQLite database cache.
"""
import logging
import sqlite3

from fastmcp import FastMCP
from pydantic import ValidationError

from .models import Note, NoteBasic, NoteReferences, NoteSearchResult, Task, TaskQuery
from .notes import NotesService
from .tasks import TasksService


logger = logging.getLogger(__name__)


class MCPApp:
    def __init__(self, notes_service: NotesService, tasks_service: TasksService):
        self._notes_service = notes_service
        self._tasks_service = tasks_service
        self._mcp = FastMCP("Amplenote Cache")

    def _setup_note_tools(self):
        mcp = self._mcp

        @mcp.tool()
        def search_notes(query: str, limit: int = 10, offset: int = 0) -> list[NoteSearchResult]:
            try:
                return self._notes_service.search_notes(query, limit)
            except sqlite3.OperationalError as e:
                logger.error("search_notes failed for query %r: %s", query, e)
                raise ValueError(f"Search query failed: {e}") from e

        @mcp.tool()
        def get_note_by_uuid(uuid: str) -> Note | None:
            try:
                return self._notes_service.get_note_by_uuid(uuid)
            except Exception as e:
                logger.error("get_note_by_uuid failed for %s: %s", uuid, e)
                raise

        @mcp.tool()
        def get_note_by_name(name: str) -> Note | None:
            try:
                return self._notes_service.get_note_by_name(name)
            except Exception as e:
                logger.error("get_note_by_name failed for %r: %s", name, e)
                raise

        @mcp.tool()
        def list_notes(limit: int = 20, offset: int = 0) -> list[NoteBasic]:
            try:
                return self._notes_service.list_notes(limit, offset)
            except Exception as e:
                logger.error("list_notes failed: %s", e)
                raise

        @mcp.tool()
        def get_note_references(uuid: str) -> NoteReferences:
            try:
                return self._notes_service.get_note_references(uuid)
            except Exception as e:
                logger.error("get_note_references failed for %s: %s", uuid, e)
                raise

    def _setup_task_tools(self):
        mcp = self._mcp

        @mcp.tool()
        def search_tasks(query: str, limit: int = 20, offset: int = 0) -> list[Task]:
            try:
                return self._tasks_service.search_tasks(query, limit, offset)
            except sqlite3.OperationalError as e:
                logger.error("search_tasks failed for query %r: %s", query, e)
                raise ValueError(f"Search query failed: {e}") from e

        @mcp.tool()
        def list_tasks(
            limit: int = 20,
            offset: int = 0,
            include_deleted: bool = False,
            include_done: bool = False,
        ) -> list[Task]:
            try:
                return self._tasks_service.list_tasks(limit, offset, include_deleted, include_done)
            except Exception as e:
                logger.error("list_tasks failed: %s", e)
                raise

        @mcp.tool()
        def get_tasks_by_note(
            note_uuid: str,
            include_deleted: bool = False,
            include_done: bool = False
        ) -> list[Task]:
            try:
                return self._tasks_service.get_tasks_by_note(note_uuid, include_deleted, include_done)
            except Exception as e:
                logger.error("get_tasks_by_note failed for %s: %s", note_uuid, e)
                raise

        @mcp.tool()
        def query_tasks(query: dict) -> list[Task]:
            try:
                task_query = TaskQuery(**query)
            except ValidationError as e:
                logger.warning("Invalid query_tasks input: %s", e)
                raise ValueError(f"Invalid query parameters: {e}") from e
            try:
                return self._tasks_service.query_tasks(task_query)
            except Exception as e:
                logger.error("query_tasks failed: %s", e)
                raise

    def run(self):
        logger.debug('Initializing MCP Server note tools')
        self._setup_note_tools()

        logger.debug('Initializing MCP Server task tools')
        self._setup_task_tools()

        logger.info('Starting MCP Server')
        self._mcp.run()
