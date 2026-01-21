"""
Database initialization script.
Run this once to create the SQLite database and tables.
"""

from database import init_db

if __name__ == "__main__":
    print("Initializing Wallstreet Trading Dashboard database...")
    init_db()
    print("✓ Database ready!")
