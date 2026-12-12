
def analyze_data(connection):
    """
    Performs explainable analysis on the NETRA database.
    """

    # Total records
    entity_count = connection.execute(
        "SELECT COUNT(*) FROM entities"
    ).fetchone()[0]

    relationship_count = connection.execute(
        "SELECT COUNT(*) FROM relationships"
    ).fetchone()[0]

    # Entity type distribution
    entity_types = connection.execute("""
        SELECT entity_type, COUNT(*)
        FROM entities
        GROUP BY entity_type
    """).fetchall()

    # Relationship type distribution
    relationship_types = connection.execute("""
        SELECT relationship_type, COUNT(*)
        FROM relationships
        GROUP BY relationship_type
    """).fetchall()

    # Count connections for each entity
    connections = connection.execute("""
        SELECT
            e.display_name,
            COUNT(r.relationship_id) AS connection_count
        FROM entities e
        LEFT JOIN relationships r
        ON e.entity_id = r.source_entity_id
        OR e.entity_id = r.target_entity_id
        GROUP BY e.entity_id, e.display_name
        ORDER BY connection_count DESC
    """).fetchall()

    # Generate observations
    observations = []

    if entity_count == 0:
        observations.append("No entities available for analysis.")

    if relationship_count == 0:
        observations.append("No relationships available for analysis.")

    if entity_count > 0 and relationship_count > 0:
        observations.append(
            "Entity and relationship records are available for analysis."
        )

    if connections:
        highest = connections[0]

        observations.append(
            f"{highest['display_name']} has the highest "
            f"number of recorded connections: "
            f"{highest['connection_count']}."
        )

    return {
        "entity_count": entity_count,
        "relationship_count": relationship_count,
        "entity_types": entity_types,
        "relationship_types": relationship_types,
        "connections": connections,
        "observations": observations
    }
