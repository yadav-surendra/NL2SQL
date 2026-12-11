
import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError


# =========================================================
# 1. ALLOWED DATABASE TABLES
# =========================================================

ALLOWED_TABLES = {
    "customers",
    "products",
    "orders",
    "order_items",
}


# =========================================================
# 2. ALLOWED SQL FUNCTIONS
# =========================================================

ALLOWED_FUNCTIONS = {
    "COUNT",
    "SUM",
    "AVG",
    "MIN",
    "MAX",
    "LOWER",
    "UPPER",
    "COALESCE",
    "NULLIF",
    "ROUND",
    "LENGTH",
    "DATE_TRUNC",
}


# =========================================================
# 3. FORBIDDEN SQL OPERATIONS
# =========================================================

FORBIDDEN_NODES = {
    "Insert",
    "Update",
    "Delete",
    "Create",
    "Drop",
    "Alter",
    "Merge",
    "Command",
    "Copy",
    "Grant",
    "Revoke",
    "Transaction",
    "Commit",
    "Rollback",
    "Set",
    "Use",
    "TruncateTable",
    "Into",
    "Lock",
}


# =========================================================
# 4. VALIDATE SQL FUNCTIONS
# =========================================================

def validate_functions(parsed_sql):
    """
    Allow only approved SQL functions.
    Reject unknown or potentially dangerous functions.
    """

    for node in parsed_sql.walk():

        if isinstance(node, exp.Func):

            if isinstance(node, exp.Anonymous):
                function_name = node.name.upper()
            else:
                function_name = node.sql_name().upper()

            if function_name not in ALLOWED_FUNCTIONS:
                return False, f"Function not allowed: {function_name}"

    return True, "All functions are allowed."


# =========================================================
# 5. VALIDATE DATABASE TABLES
# =========================================================

def validate_tables(parsed_sql):
    """
    Allow access only to approved application tables.
    Reject system catalogs and unauthorized schemas.
    Support CTE references.
    """

    # Collect CTE names.
    cte_names = {
        cte.alias_or_name.lower()
        for cte in parsed_sql.find_all(exp.CTE)
    }

    for table in parsed_sql.find_all(exp.Table):

        table_name = table.name.lower()

        # Ignore references to CTEs.
        if table_name in cte_names:
            continue

        # Reject catalog access.
        if table.catalog:
            return False, f"Catalog access is not allowed: {table.catalog}"

        # Allow only the public schema.
        if table.db and table.db.lower() != "public":
            return False, f"Schema access is not allowed: {table.db}"

        # Check table allowlist.
        if table_name not in ALLOWED_TABLES:
            return False, f"Table access is not allowed: {table_name}"

    return True, "All tables are allowed."


# =========================================================
# 6. MAIN SQL VALIDATION FUNCTION
# =========================================================

def validate_sql(sql: str) -> tuple[bool, str]:
    """
    Validate generated PostgreSQL SQL.

    Returns:
        (True, normalized_sql) if valid.
        (False, error_message) if invalid.
    """

    # Step 1: Check empty SQL.
    if not sql or not sql.strip():
        return False, "SQL query cannot be empty."

    # Step 2: Parse SQL.
    try:
        statements = sqlglot.parse(sql, read="postgres")

    except ParseError as error:
        return False, f"Invalid SQL syntax: {error}"

    except Exception as error:
        return False, f"SQL parsing failed: {error}"

    # Step 3: Remove empty statements.
    statements = [
        statement
        for statement in statements
        if statement is not None
    ]

    # Step 4: Reject multiple SQL statements.
    if len(statements) != 1:
        return False, "Multiple SQL statements are not allowed."

    parsed_sql = statements[0]

    # Step 5: Allow only SELECT-based queries.
    allowed_roots = (
        exp.Select,
        exp.Union,
        exp.Intersect,
        exp.Except,
    )

    if not isinstance(parsed_sql, allowed_roots):
        return False, "Only SELECT queries are allowed."

    # Step 6: Reject forbidden SQL operations.
    for node in parsed_sql.walk():

        node_type = type(node).__name__

        if node_type in FORBIDDEN_NODES:
            return False, f"Unsafe SQL operation detected: {node_type}"

    # Step 7: Validate SQL functions.
    is_valid, message = validate_functions(parsed_sql)

    if not is_valid:
        return False, message

    # Step 8: Validate database tables.
    is_valid, message = validate_tables(parsed_sql)

    if not is_valid:
        return False, message

    # Step 9: Normalize validated SQL.
    validated_sql = parsed_sql.sql(dialect="postgres")

    return True, validated_sql


# =========================================================
# 7. TEST CASES
# =========================================================

if __name__ == "__main__":

    test_queries = [

        # Basic SELECT
        "SELECT * FROM customers",

        # JOIN
        """
        SELECT c.name, o.order_id
        FROM customers c
        JOIN orders o
        ON c.customer_id = o.customer_id
        """,

        # CTE
        """
        WITH customer_orders AS (
            SELECT customer_id, COUNT(*) AS total
            FROM orders
            GROUP BY customer_id
        )
        SELECT * FROM customer_orders
        """,

        # DELETE
        "DELETE FROM customers",

        # DROP
        "DROP TABLE customers",

        # UPDATE
        "UPDATE customers SET city = 'Pokhara'",

        # Multiple statements
        """
        SELECT * FROM customers;
        DELETE FROM customers;
        """,

        # Invalid SQL
        "INVALID SQL QUERY",

        # SELECT INTO
        "SELECT * INTO new_customers FROM customers",

        # Dangerous function
        "SELECT pg_sleep(60)",

        # PostgreSQL system catalog
        "SELECT * FROM pg_catalog.pg_tables",

        # Safe aggregation
        "SELECT city, COUNT(*) FROM customers GROUP BY city",

        # UNION
        """
        SELECT name FROM customers
        UNION
        SELECT product_name FROM products
        """,

        # Allowed COUNT
        "SELECT COUNT(*) FROM customers",

        # Allowed SUM
        "SELECT SUM(price) FROM products",

        # Disallowed table
        "SELECT * FROM employees",

        # Explicit public schema
        "SELECT * FROM public.customers",

        # Allowed LOWER
        "SELECT LOWER(name) FROM customers",

        # Disallowed function
        "SELECT version() FROM customers",
    ]

    # Run all tests.
    for index, query in enumerate(test_queries, start=1):

        print("\n" + "=" * 60)
        print(f"TEST CASE {index}")

        print("Original SQL:")
        print(query)

        is_valid, result = validate_sql(query)

        print("\nValidation result:", is_valid)
        print("Message:", result)
