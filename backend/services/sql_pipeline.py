
import json

from services.sql_generator import generate_sql
from services.sql_validator import validate_sql
from database.executor import execute_sql


def process_question(question: str) -> dict:
    """
    Complete NL2SQL pipeline:

    1. Generate SQL using Gemini.
    2. Validate generated SQL.
    3. Execute validated SQL.
    4. Return actual database results.
    """

    if not question or not question.strip():
        return {
            "success": False,
            "question": question,
            "generated_sql": None,
            "validated_sql": None,
            "columns": [],
            "rows": [],
            "row_count": 0,
            "message": "Question cannot be empty."
        }

    generated_sql = None
    validated_sql = None

    try:
        # ==========================================
        # STEP 1: GENERATE SQL
        # ==========================================

        print("\n[1] Generating SQL...")

        generated_sql = generate_sql(question)
        if generated_sql.strip() == "UNSAFE_REQUEST":
            return {
                "success": False,
                "question": question,
                "generated_sql": None,
                "validated_sql": None,
                "columns": [],
                "rows": [],
                "row_count": 0,
                "truncated": False,
                "message": "Request rejected: Only read-only database queries are allowed."
            }

        if not generated_sql or not generated_sql.strip():
            return {
                "success": False,
                "question": question,
                "generated_sql": generated_sql,
                "validated_sql": None,
                "columns": [],
                "rows": [],
                "row_count": 0,
                "message": "SQL generation returned an empty result."
            }

        print("[1] SQL generation completed.")

        # ==========================================
        # STEP 2: VALIDATE SQL
        # ==========================================

        print("\n[2] Validating SQL...")

        is_valid, validation_result = validate_sql(generated_sql)

        if not is_valid:
            print("[2] SQL validation failed.")

            return {
                "success": False,
                "question": question,
                "generated_sql": generated_sql,
                "validated_sql": None,
                "columns": [],
                "rows": [],
                "row_count": 0,
                "message": f"SQL validation failed: {validation_result}"
            }

        validated_sql = validation_result

        print("[2] SQL validation successful.")

        # ==========================================
        # STEP 3: EXECUTE VALIDATED SQL
        # ==========================================

        print("\n[3] Executing SQL...")

        execution_result = execute_sql(validated_sql)

        print("[3] SQL execution completed.")

        # ==========================================
        # STEP 4: RETURN RESULTS
        # ==========================================

        if not execution_result["success"]:
            return {
                "success": False,
                "question": question,
                "generated_sql": generated_sql,
                "validated_sql": validated_sql,
                "columns": [],
                "rows": [],
                "row_count": 0,
                "message": execution_result["message"]
            }

        return {
            "success": True,
            "question": question,
            "generated_sql": generated_sql,
            "validated_sql": validated_sql,
            "columns": execution_result["columns"],
            "rows": execution_result["rows"],
            "row_count": execution_result["row_count"],
            "truncated": execution_result.get("truncated", False),
            "message": "Query generated, validated, and executed successfully."
        }

    except Exception as error:

        return {
            "success": False,
            "question": question,
            "generated_sql": generated_sql,
            "validated_sql": validated_sql,
            "columns": [],
            "rows": [],
            "row_count": 0,
            "message": f"Pipeline error: {str(error)}"
        }


# =====================================================
# TESTING
# =====================================================

if __name__ == "__main__":

    print("=" * 60)
    print("NATURAL LANGUAGE TO SQL SYSTEM")
    print("=" * 60)

    question = input("\nEnter your question: ")

    result = process_question(question)

    print("\n" + "=" * 60)
    print("FINAL PIPELINE RESULT")
    print("=" * 60)

    print(json.dumps(result, indent=4, default=str))
