
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from pathlib import Path


# =====================================================
# DATABASE CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

DATABASE_URL = os.getenv("READONLY_DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("READONLY_DATABASE_URL is missing from .env")


engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=2,
    max_overflow=0,
)


# =====================================================
# SQL EXECUTION
# =====================================================

def execute_sql(sql: str, limit: int = 100) -> dict:
    """
    Execute validated, read-only SQL queries.

    Args:
        sql: SQL query that has passed SQL validation.
        limit: Maximum number of rows returned.

    Returns:
        Dictionary containing columns, rows and status.
    """

    if not sql or not sql.strip():
        return {
            "success": False,
            "columns": [],
            "rows": [],
            "row_count": 0,
            "message": "SQL query cannot be empty."
        }

    if not isinstance(limit, int) or not 1 <= limit <= 1000:
        return {
            "success": False,
            "columns": [],
            "rows": [],
            "row_count": 0,
            "message": "Limit must be an integer between 1 and 1000."
        }

    try:
        with engine.connect() as connection:

            # Enforce read-only mode for this transaction.
            with connection.begin():

                connection.exec_driver_sql(
                    "SET TRANSACTION READ ONLY"
                )

                result = connection.execute(text(sql))

                columns = list(result.keys())

                # Fetch one extra row to detect truncation.
                fetched_rows = result.fetchmany(limit + 1)

                truncated = len(fetched_rows) > limit

                rows = [
                    dict(row._mapping)
                    for row in fetched_rows[:limit]
                ]

                return {
                    "success": True,
                    "columns": columns,
                    "rows": rows,
                    "row_count": len(rows),
                    "truncated": truncated,
                    "message": "Query executed successfully."
                }

    except SQLAlchemyError as error:
        return {
            "success": False,
            "columns": [],
            "rows": [],
            "row_count": 0,
            "truncated": False,
            "message": f"Database execution error: {str(error)}"
        }


# =====================================================
# TESTING
# =====================================================

if __name__ == "__main__":

    test_queries = [

        "SELECT * FROM customers",

        "SELECT name, email FROM customers",

        """
        SELECT city, COUNT(*) AS total_customers
        FROM customers
        GROUP BY city
        """,

        """
        SELECT c.name, o.order_id
        FROM customers c
        JOIN orders o
        ON c.customer_id = o.customer_id
        """,

    ]

    for index, query in enumerate(test_queries, start=1):

        print("\n" + "=" * 60)
        print(f"EXECUTION TEST {index}")
        print("SQL:", query)

        result = execute_sql(query)

        print("\nSuccess:", result["success"])
        print("Columns:", result["columns"])
        print("Rows:", result["rows"])
        print("Row count:", result["row_count"])
        print("Message:", result["message"])
