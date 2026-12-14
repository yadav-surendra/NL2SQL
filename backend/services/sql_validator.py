import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError
from sqlglot.optimizer.scope import traverse_scope

from database.schema import get_database_schema


# ============================================================
# CONFIGURATION
# ============================================================

ALLOWED_TABLES = {
    "customers",
    "products",
    "orders",
    "order_items",
}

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


# ============================================================
# SCHEMA HELPERS
# ============================================================

def normalize_schema(schema):
    """
    Convert the schema returned by get_database_schema()
    into this format:

    {
        "customers": {"customer_id", "name", "email", "city"},
        "orders": {"order_id", "customer_id", "order_date", "status"}
    }

    Supports common dictionary-based schema formats.
    """

    normalized = {}

    if not isinstance(schema, dict):
        return normalized

    tables = schema.get("tables", schema)

    if isinstance(tables, list):
        for table_info in tables:
            if not isinstance(table_info, dict):
                continue

            table_name = (
                table_info.get("table_name")
                or table_info.get("name")
            )

            columns = table_info.get("columns", [])

            if not table_name:
                continue

            column_names = set()

            for column in columns:
                if isinstance(column, str):
                    column_names.add(column.lower())

                elif isinstance(column, dict):
                    name = column.get("name") or column.get("column_name")

                    if name:
                        column_names.add(name.lower())

            normalized[table_name.lower()] = column_names

        return normalized

    if isinstance(tables, dict):
        for table_name, table_info in tables.items():

            if not isinstance(table_info, dict):
                if isinstance(table_info, list):
                    normalized[table_name.lower()] = {
                        str(column).lower()
                        for column in table_info
                    }
                continue

            columns = table_info.get("columns", [])
            column_names = set()

            for column in columns:
                if isinstance(column, str):
                    column_names.add(column.lower())

                elif isinstance(column, dict):
                    name = column.get("name") or column.get("column_name")

                    if name:
                        column_names.add(name.lower())

            normalized[table_name.lower()] = column_names

    return normalized


def get_identifier_name(identifier):
    """Safely extract a lowercase identifier name."""

    if identifier is None:
        return None

    if isinstance(identifier, exp.Identifier):
        return identifier.this.lower()

    if isinstance(identifier, str):
        return identifier.lower()

    return str(identifier).lower()


# ============================================================
# FUNCTION VALIDATION
# ============================================================


def validate_functions(parsed_sql):
    """Reject SQL functions that are not in the allowlist."""

    for function in parsed_sql.find_all(exp.Func):

        # EXISTS is a SQL predicate, not an ordinary SQL function.
        # Its nested SELECT is validated separately.
        if isinstance(function, exp.Exists):
            continue

        if isinstance(function, exp.Anonymous):
            function_name = function.name.upper()
        else:
            function_name = function.sql_name().upper()

        if function_name not in ALLOWED_FUNCTIONS:
            return False, f"SQL function '{function_name}' is not allowed."

    return True, "Functions are valid."


# ============================================================
# TABLE VALIDATION
# ============================================================


def validate_tables(parsed_sql):
    """
    Allow only approved physical database tables.

    Validate table references using their individual SQLGlot scopes.
    CTEs and subqueries are resolved separately, preventing global
    CTE-name shadowing from bypassing the table allowlist.
    """

    try:
        scopes = traverse_scope(parsed_sql)

        for scope in scopes:

            for alias, (source_node, source) in scope.selected_sources.items():

                # A Scope source represents a CTE or subquery,
                # not a physical database table.
                if not isinstance(source, exp.Table):
                    continue

                # source_node is the actual table reference in this scope.
                table = source_node

                if not isinstance(table, exp.Table):
                    continue

                table_name = table.name.lower()
                schema_name = table.db
                catalog_name = table.catalog

                # Reject cross-database references.
                if catalog_name:
                    return (
                        False,
                        "Cross-database table references are not allowed."
                    )

                # Only public schema is allowed.
                if schema_name and schema_name.lower() != "public":
                    return (
                        False,
                        f"Schema '{schema_name}' is not allowed."
                    )

                # Check physical table against the allowlist.
                if table_name not in ALLOWED_TABLES:
                    return (
                        False,
                        f"Table '{table_name}' is not allowed."
                    )

        return True, "Tables are valid."

    except Exception as error:
        return False, f"Table validation error: {error}"


# ============================================================
# COLUMN SOURCE HELPERS
# ============================================================


def get_source_columns(source, schema):
    """
    Get available columns from a physical table,
    CTE, or subquery.
    """

    # Case 1: Physical database table
    if isinstance(source, exp.Table):

        table_name = source.name.lower()

        if table_name not in schema:
            return set()

        table_columns = schema[table_name]

        if isinstance(table_columns, set):
            return {
                column.lower()
                for column in table_columns
            }

        if isinstance(table_columns, dict):
            return {
                column["name"].lower()
                for column in table_columns.get("columns", [])
                if isinstance(column, dict) and column.get("name")
            }

        return set()

    # Case 2: CTE or subquery
    if hasattr(source, "sources") and hasattr(source, "expression"):

        available_columns = set()

        for selected in source.expression.selects:

            # Handle SELECT *
            if isinstance(selected, exp.Star):

                for nested_source in source.sources.values():
                    available_columns.update(
                        get_source_columns(nested_source, schema)
                    )

                continue

            # Handle table.*
            if isinstance(selected, exp.Column) and selected.is_star:

                source_alias = selected.table.lower()

                nested_source = source.sources.get(source_alias)

                if nested_source is not None:
                    available_columns.update(
                        get_source_columns(nested_source, schema)
                    )

                continue

            # Handle normal columns and aliases
            output_name = selected.alias_or_name

            if output_name:
                available_columns.add(output_name.lower())

        # Explicit CTE column aliases override inferred names
        outer_columns = getattr(source, "outer_columns", None)

        if outer_columns:
            return {
                get_identifier_name(column)
                for column in outer_columns
            }

        return available_columns

    return set()



# ============================================================
# SELECT ALIAS DETECTION
# ============================================================

def get_explicit_select_aliases(select_expression):
    """
    Detect only explicitly declared SELECT aliases.

    Correct:
        SELECT name AS customer_name FROM customers

    Not an alias:
        SELECT name FROM customers

    This distinction prevents ordinary column names from
    being incorrectly skipped during column validation.
    """

    aliases = set()

    if not isinstance(select_expression, exp.Select):
        return aliases

    for selected in select_expression.expressions:

        if not isinstance(selected, exp.Alias):
            continue

        alias = selected.args.get("alias")

        alias_name = get_identifier_name(alias)

        if alias_name:
            aliases.add(alias_name)

    return aliases


def is_alias_reference(column, aliases):
    """
    Return True only when a column reference is an explicit
    SELECT alias used in ORDER BY or GROUP BY.

    SELECT aliases must not bypass validation in WHERE,
    JOIN conditions, or ordinary SELECT expressions.
    """

    column_name = column.name.lower()

    if column_name not in aliases:
        return False

    if column.table:
        return False

    order_parent = column.find_ancestor(exp.Order)
    group_parent = column.find_ancestor(exp.Group)

    return order_parent is not None or group_parent is not None


# ============================================================
# COLUMN VALIDATION
# ============================================================


def validate_columns(parsed_sql):
    """
    Validate qualified and unqualified column references.

    Supports:
    - Physical tables
    - Table aliases and JOINs
    - CTEs and subqueries
    - Correlated subqueries
    - SELECT aliases in ORDER BY / GROUP BY
    - HAVING clause validation
    - Ambiguous unqualified columns
    """

    try:
        raw_schema = get_database_schema()
        schema = normalize_schema(raw_schema)

    except Exception as error:
        return False, f"Could not retrieve database schema: {error}"

    if not schema:
        return False, "Database schema is empty or could not be read."

    # Reject SELECT statements without selected expressions.
    for select in parsed_sql.find_all(exp.Select):
        if not select.expressions:
            return False, "SELECT must contain at least one column or expression."

    try:
        scopes = list(traverse_scope(parsed_sql))

        # Build available source columns for every scope.
        scope_sources = {}

        for scope in scopes:

            source_columns = {}

            for alias, (source_node, source) in scope.selected_sources.items():

                source_columns[alias.lower()] = get_source_columns(
                    source, schema
                )

            scope_sources[id(scope)] = source_columns

        # Validate every scope.
        for scope in scopes:

            source_columns = scope_sources[id(scope)]

            # Collect explicitly declared SELECT aliases.
            select_aliases = {
                selected.alias.lower()
                for selected in scope.expression.selects
                if isinstance(selected, exp.Alias) and selected.alias
            }

            # Collect HAVING columns belonging to this SELECT.
            having_columns = []

            having = scope.expression.args.get("having")

            if having:
                for column in having.find_all(exp.Column):

                    nearest_select = column.find_ancestor(exp.Select)

                    if nearest_select is scope.expression:
                        having_columns.append(column)

            columns_to_validate = list(scope.columns) + having_columns

            for column in columns_to_validate:

                if column.is_star:
                    continue

                column_name = column.name.lower()

                # Allow SELECT aliases in ORDER BY / GROUP BY only.
                is_alias_reference = (
                    column.find_ancestor(exp.Order) is not None
                    or column.find_ancestor(exp.Group) is not None
                )

                if column_name in select_aliases and is_alias_reference:
                    continue

                # --------------------------------------------
                # Qualified column: c.customer_id
                # --------------------------------------------

                if column.table:

                    table_alias = column.table.lower()

                    current_scope = scope
                    alias_found = False
                    column_valid = False

                    # Search current scope and then parent scopes.
                    while current_scope is not None:

                        current_sources = scope_sources.get(
                            id(current_scope), {}
                        )

                        if table_alias in current_sources:

                            alias_found = True

                            available_columns = current_sources[table_alias]

                            if column_name in available_columns:
                                column_valid = True
                            break

                        current_scope = current_scope.parent

                    if not alias_found:
                        return (
                            False,
                            f"Unknown table alias '{table_alias}' "
                            f"used with column '{column_name}'."
                        )

                    if not column_valid:
                        return (
                            False,
                            f"Column '{column_name}' does not exist "
                            f"in table alias '{table_alias}'."
                        )

                # --------------------------------------------
                # Unqualified column: customer_id
                # --------------------------------------------

                else:

                    current_scope = scope
                    column_found = False

                    # Search current scope first, then parent scopes.
                    while current_scope is not None:

                        current_sources = scope_sources.get(
                            id(current_scope), {}
                        )

                        matching_sources = [
                            alias
                            for alias, available_columns
                            in current_sources.items()
                            if column_name in available_columns
                        ]

                        if len(matching_sources) > 1:
                            return (
                                False,
                                f"Column '{column_name}' is ambiguous. "
                                f"Please specify the table alias."
                            )

                        if len(matching_sources) == 1:
                            column_found = True
                            break

                        current_scope = current_scope.parent

                    if not column_found:
                        return (
                            False,
                            f"Column '{column_name}' does not exist "
                            f"in the available tables."
                        )

        return True, "Columns are valid."

    except Exception as error:
        return False, f"Column validation error: {error}"


# ============================================================
# MAIN SQL VALIDATOR
# ============================================================

def validate_sql(sql: str) -> tuple[bool, str]:
    """
    Validate an SQL query before execution.

    Checks:
    1. Empty SQL
    2. SQL syntax
    3. Multiple statements
    4. Allowed statement type
    5. Forbidden SQL operations
    6. Allowed SQL functions
    7. Allowed tables
    8. Valid columns and aliases

    Returns:
        (True, validated_sql) if valid.
        (False, error_message) if invalid.
    """

    # --------------------------------------------------------
    # 1. Empty SQL check
    # --------------------------------------------------------

    if not sql or not sql.strip():
        return False, "SQL query cannot be empty."

    # --------------------------------------------------------
    # 2. Parse SQL
    # --------------------------------------------------------

    try:
        parsed_statements = sqlglot.parse(
            sql,
            read="postgres"
        )

    except ParseError as error:
        return False, f"Invalid SQL syntax: {error}"

    except Exception as error:
        return False, f"SQL parsing error: {error}"

    # Remove empty statements.
    parsed_statements = [
        statement
        for statement in parsed_statements
        if statement is not None
    ]

    # --------------------------------------------------------
    # 3. Multiple statement check
    # --------------------------------------------------------

    if len(parsed_statements) != 1:
        return False, "Multiple SQL statements are not allowed."

    parsed_sql = parsed_statements[0]

    # --------------------------------------------------------
    # 4. Allow only SELECT-based queries
    # --------------------------------------------------------

    allowed_roots = (
        exp.Select,
        exp.Union,
        exp.Intersect,
        exp.Except,
    )

    if not isinstance(parsed_sql, allowed_roots):
        return False, "Only SELECT queries are allowed."

    # --------------------------------------------------------
    # 5. Reject forbidden SQL operations
    # --------------------------------------------------------

    for node in parsed_sql.walk():

        node_name = node.__class__.__name__

        if node_name in FORBIDDEN_NODES:
            return (
                False,
                f"Forbidden SQL operation detected: {node_name}"
            )

    # --------------------------------------------------------
    # 6. Validate SQL functions
    # --------------------------------------------------------

    functions_valid, function_message = validate_functions(
        parsed_sql
    )

    if not functions_valid:
        return False, function_message

    # --------------------------------------------------------
    # 7. Validate tables
    # --------------------------------------------------------

    tables_valid, table_message = validate_tables(
        parsed_sql
    )

    if not tables_valid:
        return False, table_message

    # --------------------------------------------------------
    # 8. Validate columns
    # --------------------------------------------------------

    columns_valid, column_message = validate_columns(
        parsed_sql
    )

    if not columns_valid:
        return False, column_message

    # --------------------------------------------------------
    # 9. Return normalized PostgreSQL SQL
    # --------------------------------------------------------

    validated_sql = parsed_sql.sql(dialect="postgres")

    return True, validated_sql


# ============================================================
# TEST CASES
# ============================================================

if __name__ == "__main__":

    test_queries = [
        # 1. Basic SELECT
        "SELECT name FROM customers",

        # 2. SELECT all columns
        "SELECT * FROM customers",

        # 3. Valid WHERE
        "SELECT name FROM customers WHERE city = 'Pokhara'",

        # 4. Valid JOIN
        """
        SELECT c.name, o.order_id
        FROM customers c
        JOIN orders o
        ON c.customer_id = o.customer_id
        """,

        # 5. Valid aggregation
        "SELECT COUNT(*) FROM customers",

        # 6. Valid GROUP BY
        "SELECT city, COUNT(*) FROM customers GROUP BY city",

        # 7. Valid ORDER BY
        "SELECT name FROM customers ORDER BY name",

        # 8. Valid explicit SELECT alias
        "SELECT name AS customer_name FROM customers",

        # 9. Alias in ORDER BY
        """
        SELECT name AS customer_name
        FROM customers
        ORDER BY customer_name
        """,

        # 10. Alias in GROUP BY
        """
        SELECT city AS customer_city, COUNT(*)
        FROM customers
        GROUP BY customer_city
        """,

        # 11. Valid CTE
        """
        WITH customer_data AS (
            SELECT customer_id, name
            FROM customers
        )
        SELECT name
        FROM customer_data
        """,

        # 12. Valid subquery
        """
        SELECT name
        FROM (
            SELECT name
            FROM customers
        ) AS customer_data
        """,

        # 13. Invalid table
        "SELECT name FROM employees",

        # 14. Invalid column
        "SELECT salary FROM customers",

        # 15. Invalid qualified column
        "SELECT c.salary FROM customers c",

        # 16. Invalid table alias
        "SELECT x.name FROM customers c",

        # 17. Ambiguous unqualified column
        """
        SELECT customer_id
        FROM customers c
        JOIN orders o
        ON c.customer_id = o.customer_id
        """,

        # 18. Valid qualified column in JOIN
        """
        SELECT c.customer_id, o.order_id
        FROM customers c
        JOIN orders o
        ON c.customer_id = o.customer_id
        """,

        # 19. Invalid column inside CTE
        """
        WITH customer_data AS (
            SELECT salary
            FROM customers
        )
        SELECT salary
        FROM customer_data
        """,

        # 20. Invalid column selected from CTE
        """
        WITH customer_data AS (
            SELECT name
            FROM customers
        )
        SELECT salary
        FROM customer_data
        """,

        # 21. Valid nested CTE
        """
        WITH customer_data AS (
            SELECT customer_id, name
            FROM customers
        ),
        order_data AS (
            SELECT customer_id, order_id
            FROM orders
        )
        SELECT customer_data.name, order_data.order_id
        FROM customer_data
        JOIN order_data
        ON customer_data.customer_id = order_data.customer_id
        """,

        # 22. DELETE should be rejected
        "DELETE FROM customers",

        # 23. UPDATE should be rejected
        "UPDATE customers SET city = 'Kathmandu'",

        # 24. DROP should be rejected
        "DROP TABLE customers",

        # 25. INSERT should be rejected
        """
        INSERT INTO customers (name)
        VALUES ('Test')
        """,

        # 26. Multiple statements should be rejected
        "SELECT name FROM customers; SELECT city FROM customers",

        # 27. Invalid SQL syntax
        "SELECT FROM customers",

        # 28. Empty SQL
        "",
    ]

    print("=" * 70)
    print("SQL VALIDATOR TEST RESULTS")
    print("=" * 70)

    passed = 0
    failed = 0

    for index, query in enumerate(test_queries, start=1):

        is_valid, result = validate_sql(query)

        print(f"\nTest Case {index}")
        print("-" * 50)
        print("Original SQL:")
        print(query)
        print("\nValidation result:", is_valid)
        print("Message:", result)

        if is_valid:
            passed += 1
        else:
            failed += 1

    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    print(f"Total tests : {len(test_queries)}")
    print(f"Accepted    : {passed}")
    print(f"Rejected    : {failed}")
    print("=" * 70)