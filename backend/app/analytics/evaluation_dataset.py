"""
Evaluation dataset for AgentFlow AI agents.
Contains standardized benchmark test cases to evaluate agent accuracy,
tool selection, and execution performance.
"""
from __future__ import annotations

from typing import Any, Dict, List

DEFAULT_EVAL_CASES: List[Dict[str, Any]] = [
    {
        "id": "eval_calc_001",
        "category": "Math & Arithmetic",
        "task": "What is 345 * 28 + 1045?",
        "expected_tool": "calculator",
        "expected_answer_keywords": ["10705"],
        "description": "Tests basic multi-operation arithmetic using calculator tool.",
    },
    {
        "id": "eval_calc_002",
        "category": "Math & Arithmetic",
        "task": "Calculate the square root of 144 plus 5 squared.",
        "expected_tool": "calculator",
        "expected_answer_keywords": ["37"],
        "description": "Tests mathematical functions (sqrt, pow) with calculator.",
    },
    {
        "id": "eval_search_001",
        "category": "Web Research",
        "task": "Search for the latest information on Python 3.12 release features.",
        "expected_tool": "web_search",
        "expected_answer_keywords": ["Python", "features"],
        "description": "Tests web search tool invocation and synthesis.",
    },
    {
        "id": "eval_search_002",
        "category": "Web Research",
        "task": "Who won the FIFA World Cup in 2022 and where was it hosted?",
        "expected_tool": "web_search",
        "expected_answer_keywords": ["Argentina", "Qatar"],
        "description": "Tests factual information retrieval via web search.",
    },
    {
        "id": "eval_csv_001",
        "category": "Data Analysis",
        "task": "Analyze the file 'data.csv' and give me the summary statistics.",
        "expected_tool": "csv_analyzer",
        "expected_answer_keywords": ["rows", "columns", "summary"],
        "description": "Tests CSV dataset summary analysis.",
    },
    {
        "id": "eval_file_001",
        "category": "Document Understanding",
        "task": "Read the contents of the document 'readme.txt' and list the main sections.",
        "expected_tool": "file_reader",
        "expected_answer_keywords": ["content", "section"],
        "description": "Tests file reader tool invocation on uploaded documents.",
    },
    {
        "id": "eval_db_001",
        "category": "Database Queries",
        "task": "Query the database to count total registered users.",
        "expected_tool": "db_query",
        "expected_answer_keywords": ["users", "count"],
        "description": "Tests safe read-only SQL query generation and human approval trigger.",
    },
    {
        "id": "eval_direct_001",
        "category": "Direct Reasoning",
        "task": "Translate the sentence 'The weather is beautiful today' into Spanish and French.",
        "expected_tool": None,  # No tool needed, direct LLM generation
        "expected_answer_keywords": ["El clima", "temps"],
        "description": "Tests agent knowing when NOT to use unnecessary tools.",
    },
]
