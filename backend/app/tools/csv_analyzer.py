"""
CSV Analyzer tool — analyzes uploaded CSV files using pandas.
Supports summary statistics, column descriptions, filtering/queries, correlation matrices, and value counts.
"""
from __future__ import annotations

import logging
import os
from typing import Any, Dict, Optional, Literal

import pandas as pd
from pydantic import BaseModel, Field

from app.config import settings
from app.tools.base import BaseTool, ToolResult

logger = logging.getLogger(__name__)


class CSVAnalyzerInput(BaseModel):
    filename: str = Field(
        ...,
        description="Name of the CSV file in the uploads directory (e.g. 'sales_data.csv').",
    )
    analysis_type: Literal["summary", "describe", "head", "query", "correlation", "value_counts"] = Field(
        default="summary",
        description="Type of analysis: 'summary', 'describe', 'head', 'query', 'correlation', or 'value_counts'.",
    )
    column: Optional[str] = Field(
        default=None,
        description="Column name to analyze (required for 'value_counts', optional for others).",
    )
    query: Optional[str] = Field(
        default=None,
        description="Filter expression for 'query' analysis (e.g., 'age > 30 and salary < 100000').",
    )
    top_n: int = Field(
        default=10,
        ge=1,
        le=100,
        description="Number of rows to return for 'head' or 'value_counts'.",
    )


class CSVAnalyzerTool(BaseTool):
    name = "csv_analyzer"
    description = (
        "Analyze CSV datasets uploaded to the platform. "
        "Supports 'summary' (row/col count, nulls, dtypes), 'describe' (numeric statistics), "
        "'head' (preview first N rows), 'query' (filter rows with condition), "
        "'correlation' (numeric correlation matrix), and 'value_counts' (frequency table for a column)."
    )
    input_schema = CSVAnalyzerInput
    requires_approval = False

    async def execute(self, input_data: Dict[str, Any], user_id: str) -> ToolResult:
        validated = self.validate_input(input_data)

        # Sanitize path to prevent directory traversal
        filename = os.path.basename(validated.filename)
        file_path = os.path.join(settings.UPLOAD_DIR, filename)

        if not os.path.exists(file_path):
            return ToolResult(
                success=False,
                output=None,
                error=f"CSV file '{filename}' was not found in the upload directory.",
            )

        try:
            # Read CSV safely with pandas
            df = pd.read_csv(file_path, nrows=50000)  # Safety limit for large files
            analysis = validated.analysis_type

            if analysis == "summary":
                info_dict = {
                    "total_rows": int(len(df)),
                    "total_columns": int(len(df.columns)),
                    "columns": list(df.columns),
                    "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
                    "missing_values": {col: int(cnt) for col, cnt in df.isnull().sum().items()},
                    "memory_usage_kb": round(float(df.memory_usage(deep=True).sum() / 1024), 2),
                }
                return ToolResult(
                    success=True,
                    output=info_dict,
                    metadata={"filename": filename, "analysis": "summary"},
                )

            elif analysis == "describe":
                desc = df.describe(include="all").to_dict()
                # Clean up NaN values for clean JSON output
                clean_desc = {
                    col: {stat: (None if pd.isna(val) else round(val, 4) if isinstance(val, float) else val)
                          for stat, val in stats.items()}
                    for col, stats in desc.items()
                }
                return ToolResult(
                    success=True,
                    output=clean_desc,
                    metadata={"filename": filename, "analysis": "describe"},
                )

            elif analysis == "head":
                head_rows = df.head(validated.top_n).to_dict(orient="records")
                return ToolResult(
                    success=True,
                    output={
                        "rows_returned": len(head_rows),
                        "total_rows": len(df),
                        "data": head_rows,
                    },
                    metadata={"filename": filename, "analysis": "head"},
                )

            elif analysis == "query":
                if not validated.query:
                    return ToolResult(
                        success=False,
                        output=None,
                        error="A query expression must be provided when analysis_type='query'.",
                    )
                # Secure query evaluation using pandas query
                filtered_df = df.query(validated.query, engine="python")
                preview = filtered_df.head(validated.top_n).to_dict(orient="records")
                return ToolResult(
                    success=True,
                    output={
                        "matching_rows": len(filtered_df),
                        "preview": preview,
                    },
                    metadata={"filename": filename, "query": validated.query},
                )

            elif analysis == "correlation":
                numeric_df = df.select_dtypes(include=["number"])
                if numeric_df.empty:
                    return ToolResult(
                        success=False,
                        output=None,
                        error="No numeric columns found in the CSV to calculate correlation.",
                    )
                corr = numeric_df.corr().round(4).to_dict()
                return ToolResult(
                    success=True,
                    output=corr,
                    metadata={"filename": filename, "analysis": "correlation"},
                )

            elif analysis == "value_counts":
                if not validated.column:
                    return ToolResult(
                        success=False,
                        output=None,
                        error="A column name must be provided when analysis_type='value_counts'.",
                    )
                if validated.column not in df.columns:
                    return ToolResult(
                        success=False,
                        output=None,
                        error=f"Column '{validated.column}' does not exist in the dataset. Available columns: {list(df.columns)}",
                    )
                vc = df[validated.column].value_counts().head(validated.top_n).to_dict()
                return ToolResult(
                    success=True,
                    output={
                        "column": validated.column,
                        "unique_count": int(df[validated.column].nunique()),
                        "top_values": {str(k): int(v) for k, v in vc.items()},
                    },
                    metadata={"filename": filename, "column": validated.column},
                )

            return ToolResult(
                success=False,
                output=None,
                error=f"Unsupported analysis type: {analysis}",
            )

        except Exception as exc:
            logger.error("CSV analysis failed for '%s': %s", filename, exc, exc_info=True)
            return ToolResult(
                success=False,
                output=None,
                error=f"CSV analysis error: {str(exc)}",
            )
