
from sqlalchemy import inspect

from database.connection import engine


def get_database_schema():

    # Create inspector
    inspector = inspect(engine)

    # Get all table names
    tables = inspector.get_table_names()

    schema = {}

    for table in tables:

        # Get column information
        columns = inspector.get_columns(table)

        column_names = []

        for column in columns:
            column_names.append({
                "name": column["name"],
                "type": str(column["type"]),
                "nullable": column["nullable"]
            })

        # Get primary key
        primary_key = inspector.get_pk_constraint(table)

        # Get foreign keys
        foreign_keys = inspector.get_foreign_keys(table)

        schema[table] = {
            "columns": column_names,
            "primary_key": primary_key["constrained_columns"],
            "foreign_keys": foreign_keys
        }

    return schema


if __name__ == "__main__":

    database_schema = get_database_schema()

    import json

    print(json.dumps(database_schema, indent=4, default=str))
