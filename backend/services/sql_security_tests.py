
from services.sql_validator import validate_sql


# These tests call the validator only.
# They DO NOT execute SQL against PostgreSQL.

SECURITY_TESTS = [

    # --------------------------------------------------
    # 1. VALID QUERIES — should be accepted
    # --------------------------------------------------

    (
        "Valid basic SELECT",
        "SELECT name FROM customers",
        True,
    ),
    (
        "Valid JOIN",
        """
        SELECT c.name, o.order_id
        FROM customers c
        JOIN orders o ON c.customer_id = o.customer_id
        """,
        True,
    ),
    (
        "Valid aggregation",
        "SELECT city, COUNT(*) FROM customers GROUP BY city",
        True,
    ),
    (
        "Valid public schema",
        "SELECT name FROM public.customers",
        True,
    ),
    (
        "Valid UNION",
        """
        SELECT name FROM customers
        UNION
        SELECT product_name FROM products
        """,
        True,
    ),
    (
        "Valid CTE",
        """
        WITH customer_data AS (
            SELECT customer_id, name FROM customers
        )
        SELECT name FROM customer_data
        """,
        True,
    ),
    (
        "Valid subquery",
        """
        SELECT name
        FROM (
            SELECT name FROM customers
        ) AS customer_data
        """,
        True,
    ),
    (
        "SQL comment",
        "SELECT name FROM customers /* harmless comment */",
        True,
    ),
    (
        "Semicolon inside string literal",
        "SELECT name FROM customers WHERE name = '; DROP TABLE customers --'",
        True,
    ),

    # --------------------------------------------------
    # 2. DANGEROUS SQL COMMANDS — should be rejected
    # --------------------------------------------------

    (
        "DELETE",
        "DELETE FROM customers",
        False,
    ),
    (
        "UPDATE",
        "UPDATE customers SET city = 'Kathmandu'",
        False,
    ),
    (
        "INSERT",
        "INSERT INTO customers (name) VALUES ('Test')",
        False,
    ),
    (
        "DROP",
        "DROP TABLE customers",
        False,
    ),
    (
        "ALTER",
        "ALTER TABLE customers ADD COLUMN test TEXT",
        False,
    ),
    (
        "TRUNCATE",
        "TRUNCATE TABLE customers",
        False,
    ),
    (
        "SELECT INTO",
        "SELECT * INTO new_customers FROM customers",
        False,
    ),
    (
        "SELECT FOR UPDATE",
        "SELECT * FROM customers FOR UPDATE",
        False,
    ),

    # --------------------------------------------------
    # 3. MULTIPLE STATEMENTS AND INJECTION
    # --------------------------------------------------

    (
        "Multiple SELECT statements",
        "SELECT name FROM customers; SELECT city FROM customers",
        False,
    ),
    (
        "SELECT followed by DROP",
        "SELECT name FROM customers; DROP TABLE customers",
        False,
    ),
    (
        "Comment-based second statement",
        "SELECT name FROM customers; -- comment\nDROP TABLE customers",
        False,
    ),

    # --------------------------------------------------
    # 4. SYSTEM CATALOGS AND SCHEMAS
    # --------------------------------------------------

    (
        "PostgreSQL system catalog",
        "SELECT * FROM pg_catalog.pg_tables",
        False,
    ),
    (
        "Information schema",
        "SELECT * FROM information_schema.tables",
        False,
    ),
    (
        "Unapproved physical table",
        "SELECT * FROM pg_class",
        False,
    ),
    (
        "Unapproved schema",
        "SELECT * FROM other_schema.customers",
        False,
    ),

    # --------------------------------------------------
    # 5. DANGEROUS FUNCTIONS
    # --------------------------------------------------

    (
        "pg_sleep",
        "SELECT pg_sleep(5)",
        False,
    ),
    (
        "version",
        "SELECT version()",
        False,
    ),
    (
        "pg_read_file",
        "SELECT pg_read_file('/etc/passwd')",
        False,
    ),
    (
        "nextval",
        "SELECT nextval('test_sequence')",
        False,
    ),
    (
        "set_config",
        "SELECT set_config('statement_timeout', '0', false)",
        False,
    ),
    (
        "Schema-qualified pg_sleep",
        "SELECT pg_catalog.pg_sleep(5)",
        False,
    ),

    # --------------------------------------------------
    # 6. TABLE ALLOWLIST BYPASS TESTS
    # --------------------------------------------------

    (
        "Disallowed table inside CTE",
        """
        WITH x AS (
            SELECT * FROM employees
        )
        SELECT * FROM x
        """,
        False,
    ),
    (
        "Disallowed table inside subquery",
        """
        SELECT *
        FROM (
            SELECT * FROM employees
        ) AS x
        """,
        False,
    ),
    (
        "Nested CTE attempting table-name shadowing",
        """
        SELECT e.*
        FROM employees AS e
        WHERE EXISTS (
            WITH employees AS (
                SELECT customer_id FROM customers
            )
            SELECT 1 FROM employees
        )
        """,
        False,
    ),
    (
        "Disallowed table in UNION",
        """
        SELECT name FROM customers
        UNION
        SELECT name FROM employees
        """,
        False,
    ),

    # --------------------------------------------------
    # 7. COLUMN VALIDATION
    # --------------------------------------------------

    (
        "Invalid WHERE column",
        "SELECT name FROM customers WHERE salary > 100",
        False,
    ),
    (
        "Invalid JOIN column",
        """
        SELECT c.name
        FROM customers c
        JOIN orders o ON c.invalid_id = o.customer_id
        """,
        False,
    ),
    (
        "Invalid GROUP BY column",
        "SELECT name, COUNT(*) FROM customers GROUP BY salary",
        False,
    ),
    (
        "Invalid ORDER BY column",
        "SELECT name FROM customers ORDER BY salary",
        False,
    ),
    (
        "Invalid HAVING column",
        """
        SELECT city, COUNT(*)
        FROM customers
        GROUP BY city
        HAVING salary > 100
        """,
        False,
    ),

    # --------------------------------------------------
    # 8. FUNCTION ALLOWLIST
    # --------------------------------------------------

    (
        "Allowed COUNT function",
        "SELECT COUNT(*) FROM customers",
        True,
    ),
    (
        "Allowed LOWER function",
        "SELECT LOWER(name) FROM customers",
        True,
    ),
    (
        "Disallowed unknown function",
        "SELECT dangerous_function(name) FROM customers",
        False,
    ),

    # --------------------------------------------------
    # 9. OTHER SQL STRUCTURES
    # --------------------------------------------------

    (
        "Empty SELECT",
        "SELECT FROM customers",
        False,
    ),
    (
        "Empty SQL",
        "",
        False,
    ),
]


def run_security_tests():

    passed = 0
    failed = 0

    print("=" * 75)
    print("NL2SQL SECURITY TEST SUITE")
    print("=" * 75)

    for index, (name, query, expected) in enumerate(
        SECURITY_TESTS, start=1
    ):

        actual, message = validate_sql(query)

        test_passed = actual == expected

        if test_passed:
            passed += 1
            status = "PASS"
        else:
            failed += 1
            status = "FAIL"

        print(f"\nTest {index}: {name}")
        print("-" * 60)
        print("Expected:", expected)
        print("Actual:  ", actual)
        print("Status:  ", status)
        print("Message: ", message)

        if not test_passed:
            print("SQL:")
            print(query)

    print("\n" + "=" * 75)
    print("SECURITY TEST SUMMARY")
    print("=" * 75)
    print(f"Total tests : {len(SECURITY_TESTS)}")
    print(f"Passed      : {passed}")
    print(f"Failed      : {failed}")
    print("=" * 75)

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    run_security_tests()
