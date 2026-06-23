"""
Tests for MCPApp class and MCP tool registration.
"""

from unittest.mock import MagicMock, Mock, patch

import pytest

from app.mcp_app import MCPApp
from app.notes import NotesService
from app.tasks import TasksService


@pytest.fixture
def mock_notes_service():
    """Create a mock NotesService."""
    return Mock(spec=NotesService)


@pytest.fixture
def mock_tasks_service():
    """Create a mock TasksService."""
    return Mock(spec=TasksService)


@pytest.fixture
def mcp_app(mock_notes_service, mock_tasks_service):
    """Create an MCPApp instance with mocked services."""
    return MCPApp(mock_notes_service, mock_tasks_service)


class TestMCPAppInit:
    def test_stores_services(self, mock_notes_service, mock_tasks_service):
        app = MCPApp(mock_notes_service, mock_tasks_service)
        assert app._notes_service is mock_notes_service
        assert app._tasks_service is mock_tasks_service

    def test_creates_fastmcp_instance(self, mcp_app):
        assert mcp_app._mcp is not None
        assert mcp_app._mcp.name == "Amplenote Cache"


class TestSetupNoteTools:
    def test_registers_all_note_tools(self, mcp_app):
        mcp_app._setup_note_tools()
        tools = mcp_app._mcp._tool_manager._tools
        assert "search_notes" in tools
        assert "get_note_by_uuid" in tools
        assert "get_note_by_name" in tools
        assert "list_notes" in tools
        assert "get_note_references" in tools

    def test_search_notes_delegates_to_service(self, mcp_app, mock_notes_service):
        mock_notes_service.search_notes.return_value = ["result1"]
        mcp_app._setup_note_tools()
        tool_fn = mcp_app._mcp._tool_manager._tools["search_notes"].fn
        result = tool_fn("test query", limit=5, offset=0)
        mock_notes_service.search_notes.assert_called_once_with("test query", 5)
        assert result == ["result1"]

    def test_get_note_by_uuid_delegates_to_service(self, mcp_app, mock_notes_service):
        mock_notes_service.get_note_by_uuid.return_value = {"uuid": "abc"}
        mcp_app._setup_note_tools()
        tool_fn = mcp_app._mcp._tool_manager._tools["get_note_by_uuid"].fn
        result = tool_fn("abc")
        mock_notes_service.get_note_by_uuid.assert_called_once_with("abc")
        assert result == {"uuid": "abc"}

    def test_get_note_by_name_delegates_to_service(self, mcp_app, mock_notes_service):
        mock_notes_service.get_note_by_name.return_value = {"name": "Test"}
        mcp_app._setup_note_tools()
        tool_fn = mcp_app._mcp._tool_manager._tools["get_note_by_name"].fn
        result = tool_fn("Test")
        mock_notes_service.get_note_by_name.assert_called_once_with("Test")
        assert result == {"name": "Test"}

    def test_list_notes_delegates_to_service(self, mcp_app, mock_notes_service):
        mock_notes_service.list_notes.return_value = []
        mcp_app._setup_note_tools()
        tool_fn = mcp_app._mcp._tool_manager._tools["list_notes"].fn
        result = tool_fn(limit=20, offset=0)
        mock_notes_service.list_notes.assert_called_once_with(20, 0)
        assert result == []

    def test_get_note_references_delegates_to_service(self, mcp_app, mock_notes_service):
        mock_notes_service.get_note_references.return_value = {"refs": []}
        mcp_app._setup_note_tools()
        tool_fn = mcp_app._mcp._tool_manager._tools["get_note_references"].fn
        result = tool_fn("uuid-1")
        mock_notes_service.get_note_references.assert_called_once_with("uuid-1")
        assert result == {"refs": []}


class TestSetupTaskTools:
    def test_registers_all_task_tools(self, mcp_app):
        mcp_app._setup_task_tools()
        tools = mcp_app._mcp._tool_manager._tools
        assert "search_tasks" in tools
        assert "list_tasks" in tools
        assert "get_tasks_by_note" in tools
        assert "query_tasks" in tools

    def test_search_tasks_delegates_to_service(self, mcp_app, mock_tasks_service):
        mock_tasks_service.search_tasks.return_value = []
        mcp_app._setup_task_tools()
        tool_fn = mcp_app._mcp._tool_manager._tools["search_tasks"].fn
        result = tool_fn("query", limit=20, offset=0)
        mock_tasks_service.search_tasks.assert_called_once_with("query", 20, 0)
        assert result == []

    def test_list_tasks_delegates_to_service(self, mcp_app, mock_tasks_service):
        mock_tasks_service.list_tasks.return_value = []
        mcp_app._setup_task_tools()
        tool_fn = mcp_app._mcp._tool_manager._tools["list_tasks"].fn
        result = tool_fn(limit=10, offset=5, include_deleted=True, include_done=False)
        mock_tasks_service.list_tasks.assert_called_once_with(10, 5, True, False)
        assert result == []

    def test_get_tasks_by_note_delegates_to_service(self, mcp_app, mock_tasks_service):
        mock_tasks_service.get_tasks_by_note.return_value = [{"uuid": "t1"}]
        mcp_app._setup_task_tools()
        tool_fn = mcp_app._mcp._tool_manager._tools["get_tasks_by_note"].fn
        result = tool_fn(note_uuid="note-1", include_deleted=False, include_done=True)
        mock_tasks_service.get_tasks_by_note.assert_called_once_with("note-1", False, True)
        assert result == [{"uuid": "t1"}]

    def test_query_tasks_delegates_to_service(self, mcp_app, mock_tasks_service):
        mock_tasks_service.query_tasks.return_value = []
        mcp_app._setup_task_tools()
        tool_fn = mcp_app._mcp._tool_manager._tools["query_tasks"].fn
        result = tool_fn(query={"limit": 5, "content_search": "test"})
        mock_tasks_service.query_tasks.assert_called_once()
        assert result == []


class TestMCPAppRun:
    @patch("app.mcp_app.FastMCP")
    def test_run_calls_setup_methods_and_starts_server(self, MockFastMCP, mock_notes_service, mock_tasks_service):
        mock_mcp_instance = MockFastMCP.return_value
        app = MCPApp(mock_notes_service, mock_tasks_service)

        app.run()

        mock_mcp_instance.run.assert_called_once()

    def test_run_sets_up_note_and_task_tools(self, mcp_app):
        with patch.object(mcp_app._mcp, "run"):
            mcp_app.run()

        tools = mcp_app._mcp._tool_manager._tools
        # Verify note tools
        assert "search_notes" in tools
        assert "get_note_by_uuid" in tools
        assert "get_note_by_name" in tools
        assert "list_notes" in tools
        assert "get_note_references" in tools
        # Verify task tools
        assert "search_tasks" in tools
        assert "list_tasks" in tools
        assert "get_tasks_by_note" in tools
        assert "query_tasks" in tools
