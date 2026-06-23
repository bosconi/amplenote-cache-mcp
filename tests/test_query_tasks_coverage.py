"""
Tests for uncovered branches in TasksService.query_tasks().

Targets coverage gaps in app/tasks.py for:
- has_due_date filter (lines 473-476)
- due_after / due_before filters (lines 480-481, 484-485)
- min/max_victory_value filters (lines 510-514)
- min/max_streak_count filters (lines 518-522)
- completed_before filter (lines 537-538)
- start_after / start_before filters (lines 542-546)
- flags_filter: "important", "both", "none" (lines 556, 558, 560, 562)
- has_references / references_uuid filters (lines 593-600)
- sort_by: "completed", "streak_count" (lines 631, 641)
- list_tasks with JSON arrow operator workaround (lines 118-137)
"""

import json
import sqlite3

from unittest.mock import Mock

import pytest

from app.models import TaskQuery
from app.tasks import TasksService


def _create_tasks_db(task_data):
    """Helper to create an in-memory test DB with tasks.

    task_data: list of (uuid, attrs_dict, content_text, due, done, deleted) tuples
    """
    conn = sqlite3.connect(":memory:")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE tasks (
            id INTEGER PRIMARY KEY,
            uuid CHARACTER(36),
            local_uuid CHARACTER(36),
            remote_uuid CHARACTER(36),
            deleted INTEGER DEFAULT 0,
            calendar_sync_required INTEGER DEFAULT 0,
            notify_at INTEGER,
            attrs TEXT,
            content TEXT,
            due INTEGER,
            done INTEGER DEFAULT 0,
            is_scheduled_bullet INTEGER DEFAULT 0,
            parent_uuid CHARACTER(36)
        )
    """)

    for uuid, attrs_dict, content_text, due, done, deleted in task_data:
        content = json.dumps([{"type": "paragraph", "content": [{"type": "text", "text": content_text}]}])
        attrs = json.dumps(attrs_dict)
        cursor.execute("""
            INSERT INTO tasks (uuid, local_uuid, remote_uuid, attrs, content, due, done, deleted, calendar_sync_required, is_scheduled_bullet)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 0)
        """, (uuid, f"local-{uuid}", f"remote-{uuid}", attrs, content, due, done, deleted))

    conn.commit()
    return conn


def _make_service(task_data):
    """Create TasksService with mock DB returning data from task_data."""
    mock_db = Mock()
    mock_db.get_readonly_connection.side_effect = lambda: _create_tasks_db(task_data)
    return TasksService(mock_db)


# ============================================================================
# has_due_date filter tests (lines 473-476)
# ============================================================================

class TestHasDueDateFilter:
    def test_has_due_date_true_returns_tasks_with_due(self):
        service = _make_service([
            ("t1", {"createdAt": 1700000000}, "With due", 1700100000, 0, 0),
            ("t2", {"createdAt": 1700000001}, "No due", None, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(has_due_date=True, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t1"

    def test_has_due_date_false_returns_tasks_without_due(self):
        service = _make_service([
            ("t1", {"createdAt": 1700000000}, "With due", 1700100000, 0, 0),
            ("t2", {"createdAt": 1700000001}, "No due", None, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(has_due_date=False, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t2"


# ============================================================================
# due_after / due_before filter tests (lines 480-485)
# ============================================================================

class TestDueDateRangeFilters:
    def test_due_after_filters_correctly(self):
        service = _make_service([
            ("t1", {"createdAt": 1700000000}, "Early", 1700000000, 0, 0),
            ("t2", {"createdAt": 1700000001}, "Late", 1700200000, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(due_after=1700100000, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t2"

    def test_due_before_filters_correctly(self):
        service = _make_service([
            ("t1", {"createdAt": 1700000000}, "Early", 1700000000, 0, 0),
            ("t2", {"createdAt": 1700000001}, "Late", 1700200000, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(due_before=1700100000, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t1"

    def test_due_after_and_before_combined(self):
        service = _make_service([
            ("t1", {"createdAt": 1700000000}, "Too early", 1700000000, 0, 0),
            ("t2", {"createdAt": 1700000001}, "In range", 1700150000, 0, 0),
            ("t3", {"createdAt": 1700000002}, "Too late", 1700300000, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(due_after=1700100000, due_before=1700200000, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t2"


# ============================================================================
# min/max_victory_value filter tests (lines 510-514)
# ============================================================================

class TestVictoryValueFilters:
    def test_min_victory_value(self):
        service = _make_service([
            ("t1", {"createdAt": 1700000000, "victoryValue": 5.0}, "Low", None, 0, 0),
            ("t2", {"createdAt": 1700000001, "victoryValue": 15.0}, "High", None, 0, 0),
            ("t3", {"createdAt": 1700000002}, "No victory", None, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(min_victory_value=10.0, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t2"

    def test_max_victory_value(self):
        service = _make_service([
            ("t1", {"createdAt": 1700000000, "victoryValue": 5.0}, "Low", None, 0, 0),
            ("t2", {"createdAt": 1700000001, "victoryValue": 15.0}, "High", None, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(max_victory_value=10.0, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t1"

    def test_victory_value_range(self):
        service = _make_service([
            ("t1", {"createdAt": 1700000000, "victoryValue": 2.0}, "Low", None, 0, 0),
            ("t2", {"createdAt": 1700000001, "victoryValue": 7.0}, "Mid", None, 0, 0),
            ("t3", {"createdAt": 1700000002, "victoryValue": 20.0}, "High", None, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(min_victory_value=5.0, max_victory_value=10.0, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t2"

    def test_min_victory_value_excludes_none_attrs(self):
        """Tasks with no attrs or no victory_value should be excluded."""
        service = _make_service([
            ("t1", {"createdAt": 1700000000}, "No victory_value field", None, 0, 0),
            ("t2", {"createdAt": 1700000001, "victoryValue": 10.0}, "Has victory", None, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(min_victory_value=1.0, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t2"


# ============================================================================
# min/max_streak_count filter tests (lines 518-522)
# ============================================================================

class TestStreakCountFilters:
    def test_min_streak_count(self):
        service = _make_service([
            ("t1", {"createdAt": 1700000000, "streakCount": 2}, "Low", None, 0, 0),
            ("t2", {"createdAt": 1700000001, "streakCount": 8}, "High", None, 0, 0),
            ("t3", {"createdAt": 1700000002}, "None", None, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(min_streak_count=5, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t2"

    def test_max_streak_count(self):
        service = _make_service([
            ("t1", {"createdAt": 1700000000, "streakCount": 2}, "Low", None, 0, 0),
            ("t2", {"createdAt": 1700000001, "streakCount": 8}, "High", None, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(max_streak_count=5, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t1"

    def test_streak_count_range(self):
        service = _make_service([
            ("t1", {"createdAt": 1700000000, "streakCount": 1}, "Low", None, 0, 0),
            ("t2", {"createdAt": 1700000001, "streakCount": 5}, "Mid", None, 0, 0),
            ("t3", {"createdAt": 1700000002, "streakCount": 10}, "High", None, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(min_streak_count=3, max_streak_count=7, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t2"


# ============================================================================
# completed_before filter (line 537-538)
# ============================================================================

class TestCompletedBeforeFilter:
    def test_completed_before(self):
        service = _make_service([
            ("t1", {"createdAt": 1700000000, "completedAt": 1700100000}, "Early", None, 0, 0),
            ("t2", {"createdAt": 1700000001, "completedAt": 1700300000}, "Late", None, 0, 0),
            ("t3", {"createdAt": 1700000002}, "Not completed", None, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(completed_before=1700200000, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t1"

    def test_completed_after_and_before_range(self):
        service = _make_service([
            ("t1", {"createdAt": 1700000000, "completedAt": 1700050000}, "Too early", None, 0, 0),
            ("t2", {"createdAt": 1700000001, "completedAt": 1700150000}, "In range", None, 0, 0),
            ("t3", {"createdAt": 1700000002, "completedAt": 1700350000}, "Too late", None, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(completed_after=1700100000, completed_before=1700200000, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t2"


# ============================================================================
# start_after / start_before filters (lines 542-546)
# ============================================================================

class TestStartAtFilters:
    def test_start_after(self):
        service = _make_service([
            ("t1", {"createdAt": 1700000000, "startAt": 1700100000}, "Early start", None, 0, 0),
            ("t2", {"createdAt": 1700000001, "startAt": 1700300000}, "Late start", None, 0, 0),
            ("t3", {"createdAt": 1700000002}, "No start", None, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(start_after=1700200000, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t2"

    def test_start_before(self):
        service = _make_service([
            ("t1", {"createdAt": 1700000000, "startAt": 1700100000}, "Early start", None, 0, 0),
            ("t2", {"createdAt": 1700000001, "startAt": 1700300000}, "Late start", None, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(start_before=1700200000, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t1"

    def test_start_range(self):
        service = _make_service([
            ("t1", {"createdAt": 1700000000, "startAt": 1700050000}, "Too early", None, 0, 0),
            ("t2", {"createdAt": 1700000001, "startAt": 1700150000}, "In range", None, 0, 0),
            ("t3", {"createdAt": 1700000002, "startAt": 1700350000}, "Too late", None, 0, 0),
        ])
        results = service.query_tasks(TaskQuery(start_after=1700100000, start_before=1700200000, limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t2"


# ============================================================================
# flags_filter: "important", "both", "none" (lines 556, 558, 560, 562)
# ============================================================================

class TestFlagsFilterBranches:
    @pytest.fixture
    def flags_service(self):
        return _make_service([
            ("t-urgent", {"createdAt": 1700000000, "flags": "U"}, "Urgent only", None, 0, 0),
            ("t-important", {"createdAt": 1700000001, "flags": "I"}, "Important only", None, 0, 0),
            ("t-both", {"createdAt": 1700000002, "flags": "IU"}, "Both", None, 0, 0),
            ("t-none", {"createdAt": 1700000003, "flags": ""}, "No flags", None, 0, 0),
            ("t-delegated", {"createdAt": 1700000004, "flags": "D"}, "Delegated", None, 0, 0),
        ])

    def test_flags_filter_important_only(self, flags_service):
        """important = has I but NOT U"""
        results = flags_service.query_tasks(TaskQuery(flags_filter="important", limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t-important"

    def test_flags_filter_both(self, flags_service):
        """both = has both I and U"""
        results = flags_service.query_tasks(TaskQuery(flags_filter="both", limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t-both"

    def test_flags_filter_none(self, flags_service):
        """none = has neither I nor U"""
        results = flags_service.query_tasks(TaskQuery(flags_filter="none", limit=10))
        uuids = {r["uuid"] for r in results}
        assert uuids == {"t-none", "t-delegated"}

    def test_flags_filter_any(self, flags_service):
        """any = has at least one of I or U"""
        results = flags_service.query_tasks(TaskQuery(flags_filter="any", limit=10))
        uuids = {r["uuid"] for r in results}
        assert uuids == {"t-urgent", "t-important", "t-both"}

    def test_flags_filter_urgent_only(self, flags_service):
        """urgent = has U but NOT I"""
        results = flags_service.query_tasks(TaskQuery(flags_filter="urgent", limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t-urgent"


# ============================================================================
# has_references / references_uuid filters (lines 593-600)
# ============================================================================

class TestReferencesFilters:
    @pytest.fixture
    def refs_service(self):
        return _make_service([
            ("t1", {"createdAt": 1700000000, "references": ["ref-aaa", "ref-bbb"]}, "Has refs", None, 0, 0),
            ("t2", {"createdAt": 1700000001, "references": ["ref-ccc"]}, "One ref", None, 0, 0),
            ("t3", {"createdAt": 1700000002}, "No refs", None, 0, 0),
            ("t4", {"createdAt": 1700000003, "references": []}, "Empty refs", None, 0, 0),
        ])

    def test_has_references_true(self, refs_service):
        results = refs_service.query_tasks(TaskQuery(has_references=True, limit=10))
        uuids = {r["uuid"] for r in results}
        assert uuids == {"t1", "t2"}

    def test_has_references_false(self, refs_service):
        results = refs_service.query_tasks(TaskQuery(has_references=False, limit=10))
        uuids = {r["uuid"] for r in results}
        assert uuids == {"t3", "t4"}

    def test_references_uuid_found(self, refs_service):
        results = refs_service.query_tasks(TaskQuery(references_uuid="ref-bbb", limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t1"

    def test_references_uuid_not_found(self, refs_service):
        results = refs_service.query_tasks(TaskQuery(references_uuid="ref-zzz", limit=10))
        assert len(results) == 0

    def test_references_uuid_excludes_tasks_without_refs(self, refs_service):
        results = refs_service.query_tasks(TaskQuery(references_uuid="ref-ccc", limit=10))
        assert len(results) == 1
        assert results[0]["uuid"] == "t2"


# ============================================================================
# sort_by: "completed" and "streak_count" (lines 631, 641)
# ============================================================================

class TestSortByCompletedAndStreak:
    @pytest.fixture
    def sort_service(self):
        return _make_service([
            ("t1", {"createdAt": 1700000000, "completedAt": 1700300000, "streakCount": 5}, "Task 1", None, 0, 0),
            ("t2", {"createdAt": 1700000001, "completedAt": 1700100000, "streakCount": 2}, "Task 2", None, 0, 0),
            ("t3", {"createdAt": 1700000002, "completedAt": 1700200000, "streakCount": 8}, "Task 3", None, 0, 0),
        ])

    def test_sort_by_completed_ascending(self, sort_service):
        results = sort_service.query_tasks(TaskQuery(sort_by="completed", sort_descending=False, limit=10))
        assert results[0]["uuid"] == "t2"  # completedAt=1700100000
        assert results[1]["uuid"] == "t3"  # completedAt=1700200000
        assert results[2]["uuid"] == "t1"  # completedAt=1700300000

    def test_sort_by_completed_descending(self, sort_service):
        results = sort_service.query_tasks(TaskQuery(sort_by="completed", sort_descending=True, limit=10))
        assert results[0]["uuid"] == "t1"  # completedAt=1700300000
        assert results[2]["uuid"] == "t2"  # completedAt=1700100000

    def test_sort_by_streak_count_ascending(self, sort_service):
        results = sort_service.query_tasks(TaskQuery(sort_by="streak_count", sort_descending=False, limit=10))
        assert results[0]["uuid"] == "t2"  # streak=2
        assert results[1]["uuid"] == "t1"  # streak=5
        assert results[2]["uuid"] == "t3"  # streak=8

    def test_sort_by_streak_count_descending(self, sort_service):
        results = sort_service.query_tasks(TaskQuery(sort_by="streak_count", sort_descending=True, limit=10))
        assert results[0]["uuid"] == "t3"  # streak=8
        assert results[2]["uuid"] == "t2"  # streak=2


# ============================================================================
# list_tasks (lines 118-137) - SQLite JSON arrow operator issue
# Note: The production code uses `attrs->>'createdAt'` which requires SQLite 3.38+
# We test it with a mocked connection that supports it.
# ============================================================================

class TestListTasks:
    def test_list_tasks_basic(self):
        """Test list_tasks returns results when using a compatible SQLite version."""
        conn = sqlite3.connect(":memory:")
        cursor = conn.cursor()

        # Check if SQLite version supports ->> operator
        sqlite_version = sqlite3.sqlite_version_info
        if sqlite_version < (3, 38, 0):
            pytest.skip("SQLite version too old for ->> operator")

        cursor.execute("""
            CREATE TABLE tasks (
                id INTEGER PRIMARY KEY,
                uuid CHARACTER(36),
                local_uuid CHARACTER(36),
                remote_uuid CHARACTER(36),
                deleted INTEGER DEFAULT 0,
                calendar_sync_required INTEGER DEFAULT 0,
                notify_at INTEGER,
                attrs TEXT,
                content TEXT,
                due INTEGER,
                done INTEGER DEFAULT 0,
                is_scheduled_bullet INTEGER DEFAULT 0,
                parent_uuid CHARACTER(36)
            )
        """)

        content = json.dumps([{"type": "paragraph", "content": [{"type": "text", "text": "Test task"}]}])
        attrs = json.dumps({"createdAt": 1700000000, "points": 5.0})
        cursor.execute("""
            INSERT INTO tasks (uuid, local_uuid, remote_uuid, attrs, content, deleted, done, calendar_sync_required, is_scheduled_bullet)
            VALUES (?, ?, ?, ?, ?, 0, 0, 0, 0)
        """, ("test-uuid", "local-1", "remote-1", attrs, content))
        conn.commit()

        mock_db = Mock()
        mock_db.get_readonly_connection.return_value = conn

        service = TasksService(mock_db)
        results = service.list_tasks(limit=10)
        assert len(results) == 1
        assert results[0]["uuid"] == "test-uuid"

    def test_list_tasks_excludes_deleted(self):
        """Test that list_tasks excludes deleted tasks by default."""
        conn = sqlite3.connect(":memory:")
        sqlite_version = sqlite3.sqlite_version_info
        if sqlite_version < (3, 38, 0):
            pytest.skip("SQLite version too old for ->> operator")

        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE tasks (
                id INTEGER PRIMARY KEY,
                uuid CHARACTER(36),
                local_uuid CHARACTER(36),
                remote_uuid CHARACTER(36),
                deleted INTEGER DEFAULT 0,
                calendar_sync_required INTEGER DEFAULT 0,
                notify_at INTEGER,
                attrs TEXT,
                content TEXT,
                due INTEGER,
                done INTEGER DEFAULT 0,
                is_scheduled_bullet INTEGER DEFAULT 0,
                parent_uuid CHARACTER(36)
            )
        """)

        content = json.dumps([{"type": "paragraph", "content": [{"type": "text", "text": "Active"}]}])
        attrs = json.dumps({"createdAt": 1700000000})
        cursor.execute("""
            INSERT INTO tasks (uuid, local_uuid, remote_uuid, attrs, content, deleted, done, calendar_sync_required, is_scheduled_bullet)
            VALUES ('active', 'l1', 'r1', ?, ?, 0, 0, 0, 0)
        """, (attrs, content))
        cursor.execute("""
            INSERT INTO tasks (uuid, local_uuid, remote_uuid, attrs, content, deleted, done, calendar_sync_required, is_scheduled_bullet)
            VALUES ('deleted', 'l2', 'r2', ?, ?, 1, 0, 0, 0)
        """, (attrs, content))
        conn.commit()

        mock_db = Mock()
        mock_db.get_readonly_connection.return_value = conn
        service = TasksService(mock_db)

        results = service.list_tasks(limit=10, include_deleted=False)
        assert len(results) == 1
        assert results[0]["uuid"] == "active"

    def test_list_tasks_includes_deleted(self):
        """Test list_tasks can include deleted tasks."""
        conn = sqlite3.connect(":memory:")
        sqlite_version = sqlite3.sqlite_version_info
        if sqlite_version < (3, 38, 0):
            pytest.skip("SQLite version too old for ->> operator")

        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE tasks (
                id INTEGER PRIMARY KEY,
                uuid CHARACTER(36),
                local_uuid CHARACTER(36),
                remote_uuid CHARACTER(36),
                deleted INTEGER DEFAULT 0,
                calendar_sync_required INTEGER DEFAULT 0,
                notify_at INTEGER,
                attrs TEXT,
                content TEXT,
                due INTEGER,
                done INTEGER DEFAULT 0,
                is_scheduled_bullet INTEGER DEFAULT 0,
                parent_uuid CHARACTER(36)
            )
        """)

        content = json.dumps([{"type": "paragraph", "content": [{"type": "text", "text": "Task"}]}])
        attrs = json.dumps({"createdAt": 1700000000})
        cursor.execute("""
            INSERT INTO tasks (uuid, local_uuid, remote_uuid, attrs, content, deleted, done, calendar_sync_required, is_scheduled_bullet)
            VALUES ('active', 'l1', 'r1', ?, ?, 0, 0, 0, 0)
        """, (attrs, content))
        cursor.execute("""
            INSERT INTO tasks (uuid, local_uuid, remote_uuid, attrs, content, deleted, done, calendar_sync_required, is_scheduled_bullet)
            VALUES ('deleted', 'l2', 'r2', ?, ?, 1, 0, 0, 0)
        """, (attrs, content))
        conn.commit()

        mock_db = Mock()
        mock_db.get_readonly_connection.return_value = conn
        service = TasksService(mock_db)

        results = service.list_tasks(limit=10, include_deleted=True)
        assert len(results) == 2


# ============================================================================
# get_tasks_by_note - ensure the note UUID search works (line 176)
# ============================================================================

class TestGetTasksByNote:
    def test_get_tasks_by_note_finds_matching(self):
        """Ensure get_tasks_by_note matches tasks whose content includes the note UUID."""
        note_uuid = "abc-123-def"
        conn = sqlite3.connect(":memory:")
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE tasks (
                id INTEGER PRIMARY KEY,
                uuid CHARACTER(36),
                local_uuid CHARACTER(36),
                remote_uuid CHARACTER(36),
                deleted INTEGER DEFAULT 0,
                calendar_sync_required INTEGER DEFAULT 0,
                notify_at INTEGER,
                attrs TEXT,
                content TEXT,
                due INTEGER,
                done INTEGER DEFAULT 0,
                is_scheduled_bullet INTEGER DEFAULT 0,
                parent_uuid CHARACTER(36)
            )
        """)

        content_match = json.dumps([{"type": "paragraph", "content": [{"type": "text", "text": f"See note {note_uuid} here"}]}])
        content_no_match = json.dumps([{"type": "paragraph", "content": [{"type": "text", "text": "Unrelated"}]}])
        attrs = json.dumps({"createdAt": 1700000000})

        cursor.execute("""
            INSERT INTO tasks (uuid, local_uuid, remote_uuid, attrs, content, deleted, done, calendar_sync_required, is_scheduled_bullet)
            VALUES ('match', 'l1', 'r1', ?, ?, 0, 0, 0, 0)
        """, (attrs, content_match))
        cursor.execute("""
            INSERT INTO tasks (uuid, local_uuid, remote_uuid, attrs, content, deleted, done, calendar_sync_required, is_scheduled_bullet)
            VALUES ('nomatch', 'l2', 'r2', ?, ?, 0, 0, 0, 0)
        """, (attrs, content_no_match))
        conn.commit()

        mock_db = Mock()
        mock_db.get_readonly_connection.return_value = conn
        service = TasksService(mock_db)

        results = service.get_tasks_by_note(note_uuid)
        assert len(results) == 1
        assert results[0]["uuid"] == "match"
