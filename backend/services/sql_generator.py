
import os
import json
import re
from pathlib import Path
import time

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

from database.schema import get_database_schema


# Load environment variables
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

api_key = os.getenv("GEMINI_API_KEY")
model_name = os.getenv("GEMINI_MODEL")

if not api_key:
    raise ValueError("GEMINI_API_KEY not found in .env")

if not model_name:
    raise ValueError("GEMINI_MODEL not found in .env")


# Initialize Gemini
llm = ChatGoogleGenerativeAI(
    model=model_name,
    google_api_key=api_key,
    thinking_level="low",
    timeout=90,
    max_retries=1,
    max_output_tokens=256
)

def extract_text(response):
    """Extract text from Gemini's response."""

    content = response.content

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        text_parts = []

        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                text_parts.append(block.get("text", ""))

            elif isinstance(block, str):
                text_parts.append(block)

        return "\n".join(text_parts).strip()

    raise ValueError("Unexpected Gemini response format")



def generate_sql(question: str) -> str:

    if not question or not question.strip():
        raise ValueError("Question cannot be empty")

    # Step 1: Extract database schema
    start = time.perf_counter()

    print("\n[1] Extracting database schema...")

    schema = get_database_schema()

    schema_time = time.perf_counter() - start
    print(f"[1] Schema extraction completed: {schema_time:.2f}s")

    # Step 2: Prepare schema for Gemini
    start = time.perf_counter()

    schema_text = json.dumps(schema, indent=2, default=str)

    prompt = f"""
You are an expert PostgreSQL SQL query generator.

Convert the user's question into a PostgreSQL SQL query.

DATABASE SCHEMA:
{schema_text}

USER QUESTION:
{question}


RULES:
1. Generate PostgreSQL-compatible SQL only.
2. Use only tables and columns in the supplied schema.
3. Use correct JOIN conditions based on foreign keys.
4. Never invent table or column names.
5. Generate only read-only SELECT queries or SELECT-based CTEs.
6. Never generate INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE, or other data-modifying statements.
7. If the user's request asks to modify, insert, update, delete, or destroy database data, DO NOT generate SQL.
8. For unsafe or data-modifying requests, return exactly: UNSAFE_REQUEST
9. For valid read-only requests, return only SQL without explanations or Markdown.

OUTPUT:

SQL QUERY:
"""

    prompt_time = time.perf_counter() - start
    print(f"[2] Prompt preparation completed: {prompt_time:.2f}s")

    # Step 3: Call Gemini
    start = time.perf_counter()

    print("[3] Waiting for Gemini response...")

    response = llm.invoke(prompt)

    gemini_time = time.perf_counter() - start
    print(f"[3] Gemini response received: {gemini_time:.2f}s")

    # Step 4: Extract SQL
    sql = extract_text(response)

    sql = re.sub(
        r"^```(?:sql)?\s*|\s*```$",
        "",
        sql,
        flags=re.IGNORECASE
    ).strip()

    print(f"\nTotal execution time: "
          f"{schema_time + prompt_time + gemini_time:.2f}s")

    return sql



if __name__ == "__main__":

    question = input("Enter your question: ")

    generated_sql = generate_sql(question)

    print("\nGenerated SQL:")
    print(generated_sql)
