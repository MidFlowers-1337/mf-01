import time
import sys
import os

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError


def wait_for_db(db_url: str, max_retries: int = 30, retry_interval: int = 2) -> bool:
    for i in range(max_retries):
        try:
            engine = create_engine(db_url)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            print("Database connection successful!")
            return True
        except OperationalError as e:
            print(f"Waiting for database... attempt {i+1}/{max_retries}")
            time.sleep(retry_interval)
    print("Failed to connect to database after max retries")
    return False


def run_migrations():
    print("Running Alembic migrations...")
    import alembic.config
    import alembic.command
    alembic_cfg = alembic.config.Config("alembic.ini")
    alembic.command.upgrade(alembic_cfg, "head")
    print("Migrations completed successfully!")


def main():
    db_url = os.environ.get("DATABASE_URL", "postgresql+psycopg2://postgres:postgres@db:5432/mock_server")

    if not wait_for_db(db_url):
        sys.exit(1)

    run_migrations()


if __name__ == "__main__":
    main()
