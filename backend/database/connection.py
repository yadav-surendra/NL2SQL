
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# Load environment variables
load_dotenv()

# Read database URL
DATABASE_URL = os.getenv("DATABASE_URL")

# Create database engine
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)

# Test database connection
try:
    with engine.connect() as connection:
        result = connection.execute(text("SELECT version()"))

        print("Database connected successfully!")
        print(result.scalar())

except Exception as e:
    print("Database connection failed!")
    print(e)
