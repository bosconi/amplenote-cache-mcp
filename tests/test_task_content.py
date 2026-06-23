"""
Tests for TaskContent model and its to_plain_text() method.
"""

import pytest

from app.models.task_content import (
    HardBreakNode,
    LinkAttrs,
    LinkNode,
    ParagraphNode,
    TaskContent,
    TextMark,
    TextNode,
)


class TestTaskContentToPlainText:
    def test_simple_text(self):
        content = TaskContent(root=[
            ParagraphNode(type="paragraph", content=[
                TextNode(type="text", text="Hello world")
            ])
        ])
        assert content.to_plain_text() == "Hello world"

    def test_multiple_text_nodes(self):
        content = TaskContent(root=[
            ParagraphNode(type="paragraph", content=[
                TextNode(type="text", text="Hello "),
                TextNode(type="text", text="world"),
            ])
        ])
        assert content.to_plain_text() == "Hello world"

    def test_link_node_extracts_text(self):
        content = TaskContent(root=[
            ParagraphNode(type="paragraph", content=[
                LinkNode(
                    type="link",
                    attrs=LinkAttrs(href="https://example.com"),
                    content=[TextNode(type="text", text="click here")]
                )
            ])
        ])
        assert content.to_plain_text() == "click here"

    def test_link_node_with_multiple_text_nodes(self):
        content = TaskContent(root=[
            ParagraphNode(type="paragraph", content=[
                LinkNode(
                    type="link",
                    attrs=LinkAttrs(href="https://example.com", description="desc"),
                    content=[
                        TextNode(type="text", text="click "),
                        TextNode(type="text", text="here"),
                    ]
                )
            ])
        ])
        assert content.to_plain_text() == "click here"

    def test_hard_break_node_produces_newline(self):
        """Test that HardBreakNode produces a newline in plain text (covers lines 51-52)."""
        content = TaskContent(root=[
            ParagraphNode(type="paragraph", content=[
                TextNode(type="text", text="line one"),
                HardBreakNode(type="hard_break"),
                TextNode(type="text", text="line two"),
            ])
        ])
        assert content.to_plain_text() == "line one\nline two"

    def test_hard_break_with_marks(self):
        """Test HardBreakNode with marks still produces a newline."""
        content = TaskContent(root=[
            ParagraphNode(type="paragraph", content=[
                TextNode(type="text", text="before"),
                HardBreakNode(type="hard_break", marks=[TextMark(type="em")]),
                TextNode(type="text", text="after"),
            ])
        ])
        assert content.to_plain_text() == "before\nafter"

    def test_mixed_content(self):
        """Test paragraph with text, links, and hard breaks."""
        content = TaskContent(root=[
            ParagraphNode(type="paragraph", content=[
                TextNode(type="text", text="Visit "),
                LinkNode(
                    type="link",
                    attrs=LinkAttrs(href="https://example.com"),
                    content=[TextNode(type="text", text="example")]
                ),
                HardBreakNode(type="hard_break"),
                TextNode(type="text", text="Done"),
            ])
        ])
        assert content.to_plain_text() == "Visit example\nDone"

    def test_multiple_paragraphs(self):
        content = TaskContent(root=[
            ParagraphNode(type="paragraph", content=[
                TextNode(type="text", text="First paragraph")
            ]),
            ParagraphNode(type="paragraph", content=[
                TextNode(type="text", text="Second paragraph")
            ]),
        ])
        assert content.to_plain_text() == "First paragraphSecond paragraph"

    def test_empty_paragraph_list(self):
        content = TaskContent(root=[])
        assert content.to_plain_text() == ""

    def test_text_with_marks(self):
        content = TaskContent(root=[
            ParagraphNode(type="paragraph", content=[
                TextNode(type="text", text="bold text", marks=[TextMark(type="strong")]),
            ])
        ])
        assert content.to_plain_text() == "bold text"


class TestLinkAttrs:
    def test_href_only(self):
        attrs = LinkAttrs(href="https://example.com")
        assert attrs.href == "https://example.com"
        assert attrs.description is None
        assert attrs.media is None

    def test_all_fields(self):
        attrs = LinkAttrs(href="https://example.com", description="Desc", media="image")
        assert attrs.description == "Desc"
        assert attrs.media == "image"
