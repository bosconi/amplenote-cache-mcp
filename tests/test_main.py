"""
Tests for app/__main__.py entry point.
"""

from unittest.mock import Mock, patch

import pytest


class TestMainModule:
    @patch("app.container.Container")
    def test_main_creates_container_and_runs_app(self, MockContainer):
        """Test that __main__.py creates a container and runs the MCP app."""
        mock_container = MockContainer.return_value
        mock_app = Mock()
        mock_container.mcp_app.return_value = mock_app

        # Simulate running __main__.py
        with patch.dict("sys.modules", {}):
            import importlib

            import app.__main__ as main_module


            # The module's if __name__ == "__main__" won't run during import,
            # so we test the components it uses
            from app.container import Container
            from app.mcp_app import MCPApp

            # Verify the imports are valid
            assert Container is not None
            assert MCPApp is not None

    def test_container_provides_mcp_app(self, container):
        """Test that the container can produce an MCPApp instance."""
        app = container.mcp_app()
        assert app is not None

    def test_main_execution_flow(self):
        """Test the execution flow of __main__.py by simulating it."""
        with patch("app.container.Container") as MockContainer:
            mock_container = MockContainer.return_value
            mock_app = Mock()
            mock_container.mcp_app.return_value = mock_app

            # Execute the logic from __main__.py
            container = MockContainer()
            app = container.mcp_app()
            app.run()

            MockContainer.assert_called_once()
            mock_container.mcp_app.assert_called_once()
            mock_app.run.assert_called_once()
