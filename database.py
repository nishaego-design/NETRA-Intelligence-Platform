
import sqlite3
from pathlib import Path

# Database location
BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "data" / "netra.db"


def get_connection():
    connection = sqlite3.connect(DATABASE, timeout=10)
    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")

    return connection

def initialize_database():

    DATABASE.parent.mkdir(parents=True, exist_ok=True)

    connection = get_connection()
    cursor = connection.cursor()

    # Entities table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS entities (
            entity_id INTEGER PRIMARY KEY AUTOINCREMENT,
            display_name TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            description TEXT,
            is_synthetic INTEGER DEFAULT 1
        )
    """)

    # Relationships table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS relationships (
            relationship_id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_entity_id INTEGER NOT NULL,
            target_entity_id INTEGER NOT NULL,
            relationship_type TEXT NOT NULL,
            evidence_note TEXT,
            confidence REAL CHECK(confidence >= 0 AND confidence <= 1),

            FOREIGN KEY(source_entity_id)
                REFERENCES entities(entity_id),

            FOREIGN KEY(target_entity_id)
                REFERENCES entities(entity_id),

            CHECK(source_entity_id != target_entity_id)
        )
    """)

    # Insert fictional demonstration entities
    cursor.execute("SELECT COUNT(*) FROM entities")

    if cursor.fetchone()[0] == 0:

        entities = [
            ("Entity A", "Individual", "Fictional sample entity"),
            ("Entity B", "Individual", "Fictional sample entity"),
            ("Entity C", "Organization", "Fictional sample organization"),
            ("Entity D", "Individual", "Fictional sample entity"),
            ("Entity E", "Organization", "Fictional sample organization")
        ]

        cursor.executemany("""
            INSERT INTO entities
            (display_name, entity_type, description)
            VALUES (?, ?, ?)
        """, entities)

        relationships = [
            (1, 2, "Association", "Synthetic demonstration", 0.90),
            (2, 3, "Affiliation", "Synthetic demonstration", 0.85),
            (3, 4, "Association", "Synthetic demonstration", 0.75),
            (4, 5, "Affiliation", "Synthetic demonstration", 0.80),
            (1, 5, "Association", "Synthetic demonstration", 0.70)
        ]

        cursor.executemany("""
            INSERT INTO relationships
            (
                source_entity_id,
                target_entity_id,
                relationship_type,
                evidence_note,
                confidence
            )
            VALUES (?, ?, ?, ?, ?)
        """, relationships)

    connection.commit()
    connection.close()

    print("NETRA DATABASE INITIALIZED SUCCESSFULLY!")
    print("Entities and relationships are ready.")


if __name__ == "__main__":
    initialize_database()
