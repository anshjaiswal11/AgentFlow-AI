"""
File reader tool — reads text content from uploaded files (txt, md, pdf).
"""
from __future__ import annotations

import logging
import os
from typing import Any, Dict

from pydantic import BaseModel, Field

from app.config import settings
from app.tools.base import BaseTool, ToolResult

logger = logging.getLogger(__name__)

MAX_CHARS = 20_000  # Limit content to prevent huge LLM contexts


class FileReaderInput(BaseModel):
    filename: str = Field(
        ...,
        description="Name of the file to read (relative to the upload directory). E.g. 'report.pdf'.",
    )
    start_line: int = Field(1, ge=1, description="Line to start reading from (1-indexed, text files only).")
    max_lines: int = Field(200, ge=1, le=2000, description="Maximum number of lines to read.")


class FileReaderTool(BaseTool):
    name = "file_reader"
    description = (
        "Read the content of a text (.txt, .md, .csv) or PDF (.pdf) file "
        "that has been uploaded to the platform. "
        "Returns the text content of the file."
    )
    input_schema = FileReaderInput
    requires_approval = False

    async def execute(self, input_data: Dict[str, Any], user_id: str) -> ToolResult:
        validated = self.validate_input(input_data)

        # Security: prevent path traversal
        filename = os.path.basename(validated.filename)
        file_path = os.path.join(settings.UPLOAD_DIR, filename)

        if not os.path.exists(file_path):
            return ToolResult(
                success=False,
                output=None,
                error=f"File '{filename}' not found in upload directory.",
            )

        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

        try:
            if ext == "pdf":
                content = self._read_pdf(file_path)
            else:
                content = self._read_text(file_path, validated.start_line, validated.max_lines)

            # Truncate to avoid overflowing LLM context
            if len(content) > MAX_CHARS:
                content = content[:MAX_CHARS] + f"\n\n[... truncated at {MAX_CHARS} characters ...]"

            return ToolResult(
                success=True,
                output=content,
                metadata={
                    "filename": filename,
                    "extension": ext,
                    "char_count": len(content),
                },
            )
        except Exception as exc:
            logger.error("FileReaderTool error reading '%s': %s", filename, exc)
            return ToolResult(success=False, output=None, error=str(exc))

    @staticmethod
    def _read_text(path: str, start_line: int, max_lines: int) -> str:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        selected = lines[start_line - 1 : start_line - 1 + max_lines]
        return "".join(selected)

    @staticmethod
    def _read_pdf(path: str) -> str:
        import PyPDF2

        text_parts = []
        with open(path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                text_parts.append(page.extract_text() or "")
        return "\n".join(text_parts)
