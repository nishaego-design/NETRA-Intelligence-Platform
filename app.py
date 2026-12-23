
from flask_wtf.csrf import CSRFProtect
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    make_response
)

from database import get_connection, initialize_database
from modules.ai_analysis import analyze_data
from config import Config

import csv
import io


# ==========================================
# APPLICATION CONFIGURATION
# ==========================================

app = Flask(__name__)
app.config.from_object(Config)

csrf = CSRFProtect(app)

initialize_database()


# ==========================================
# DASHBOARD
# ==========================================

@app.route("/")
def home():

    connection = get_connection()

    try:
        entity_count = connection.execute(
            "SELECT COUNT(*) FROM entities"
        ).fetchone()[0]

        relationship_count = connection.execute(
            "SELECT COUNT(*) FROM relationships"
        ).fetchone()[0]

        return render_template(
            "index.html",
            entity_count=entity_count,
            relationship_count=relationship_count,
            total_records=entity_count + relationship_count
        )

    finally:
        connection.close()


# ==========================================
# ADD ENTITY
# ==========================================

@app.route("/entities/add", methods=["GET", "POST"])
def add_entity():

    if request.method == "GET":
        return render_template("add_entity.html")

    display_name = request.form.get(
        "display_name", ""
    ).strip()

    entity_type = request.form.get(
        "entity_type", ""
    ).strip()

    description = request.form.get(
        "description", ""
    ).strip()

    if not display_name or len(display_name) > 100:
        return "Invalid entity name.", 400

    if entity_type not in ["Individual", "Organization"]:
        return "Invalid entity type.", 400

    if len(description) > 1000:
        return "Description is too long.", 400

    connection = get_connection()

    try:
        existing = connection.execute("""
            SELECT entity_id
            FROM entities
            WHERE display_name = ?
            AND entity_type = ?
        """, (display_name, entity_type)).fetchone()

        if existing:
            return "This entity already exists.", 409

        connection.execute("""
            INSERT INTO entities
            (display_name, entity_type, description, is_synthetic)
            VALUES (?, ?, ?, 1)
        """, (display_name, entity_type, description))

        connection.commit()

        return redirect(url_for("entities"))

    except Exception:
        connection.rollback()
        app.logger.exception("Unable to add entity")
        return "Unable to add entity.", 500

    finally:
        connection.close()


# ==========================================
# EDIT ENTITY
# ==========================================

@app.route("/entities/edit/<int:entity_id>", methods=["GET", "POST"])
def edit_entity(entity_id):

    connection = get_connection()

    try:
        entity = connection.execute("""
            SELECT entity_id, display_name, entity_type, description
            FROM entities
            WHERE entity_id = ?
        """, (entity_id,)).fetchone()

        if entity is None:
            return "Entity not found.", 404

        if request.method == "GET":
            return render_template(
                "edit_entity.html",
                entity=entity
            )

        display_name = request.form.get(
            "display_name", ""
        ).strip()

        entity_type = request.form.get(
            "entity_type", ""
        ).strip()

        description = request.form.get(
            "description", ""
        ).strip()

        if not display_name or len(display_name) > 100:
            return "Invalid entity name.", 400

        if entity_type not in ["Individual", "Organization"]:
            return "Invalid entity type.", 400

        if len(description) > 1000:
            return "Description is too long.", 400

        duplicate = connection.execute("""
            SELECT entity_id
            FROM entities
            WHERE display_name = ?
            AND entity_type = ?
            AND entity_id != ?
        """, (
            display_name,
            entity_type,
            entity_id
        )).fetchone()

        if duplicate:
            return "Another entity already exists.", 409

        connection.execute("""
            UPDATE entities
            SET display_name = ?,
                entity_type = ?,
                description = ?
            WHERE entity_id = ?
        """, (
            display_name,
            entity_type,
            description,
            entity_id
        ))

        connection.commit()

        return redirect(url_for("entities"))

    except Exception:
        connection.rollback()
        app.logger.exception("Unable to edit entity")
        return "Unable to edit entity.", 500

    finally:
        connection.close()


# ==========================================
# ENTITY EXPLORER
# ==========================================

@app.route("/entities")
def entities():

    connection = get_connection()

    try:
        records = connection.execute("""
            SELECT
                e.entity_id,
                e.display_name,
                e.entity_type,
                e.description,
                (
                    SELECT COUNT(*)
                    FROM relationships r
                    WHERE r.source_entity_id = e.entity_id
                    OR r.target_entity_id = e.entity_id
                ) AS connection_count
            FROM entities e
            ORDER BY e.entity_id
        """).fetchall()

        individual_count = connection.execute("""
            SELECT COUNT(*)
            FROM entities
            WHERE entity_type = 'Individual'
        """).fetchone()[0]

        organization_count = connection.execute("""
            SELECT COUNT(*)
            FROM entities
            WHERE entity_type = 'Organization'
        """).fetchone()[0]

        return render_template(
            "entities.html",
            entities=records,
            individual_count=individual_count,
            organization_count=organization_count
        )

    finally:
        connection.close()


# ==========================================
# RELATIONSHIP EXPLORER
# ==========================================

@app.route("/relationships", methods=["GET", "POST"])
def relationships():

    connection = get_connection()

    try:
        if request.method == "POST":

            source_id = request.form.get(
                "source_entity_id", ""
            ).strip()

            target_id = request.form.get(
                "target_entity_id", ""
            ).strip()

            relationship_type = request.form.get(
                "relationship_type", ""
            ).strip()

            confidence = request.form.get(
                "confidence", "0.5"
            ).strip()

            evidence_note = request.form.get(
                "evidence_note", ""
            ).strip()

            allowed_types = [
                "Association",
                "Affiliation",
                "Communication",
                "Collaboration",
                "Other"
            ]

            if not source_id or not target_id:
                flash("Please select both entities.", "error")
                return redirect(url_for("relationships"))

            if source_id == target_id:
                flash(
                    "Source and target entities must be different.",
                    "error"
                )
                return redirect(url_for("relationships"))

            if relationship_type not in allowed_types:
                flash("Invalid relationship type.", "error")
                return redirect(url_for("relationships"))

            if len(evidence_note) > 1000:
                flash(
                    "Evidence note must be under 1000 characters.",
                    "error"
                )
                return redirect(url_for("relationships"))

            try:
                confidence_value = float(confidence)
            except ValueError:
                flash("Invalid confidence value.", "error")
                return redirect(url_for("relationships"))

            if not 0 <= confidence_value <= 1:
                flash(
                    "Confidence must be between 0 and 1.",
                    "error"
                )
                return redirect(url_for("relationships"))

            source_exists = connection.execute(
                "SELECT entity_id FROM entities WHERE entity_id = ?",
                (source_id,)
            ).fetchone()

            target_exists = connection.execute(
                "SELECT entity_id FROM entities WHERE entity_id = ?",
                (target_id,)
            ).fetchone()

            if not source_exists or not target_exists:
                flash("Selected entity does not exist.", "error")
                return redirect(url_for("relationships"))

            connection.execute("""
                INSERT INTO relationships (
                    source_entity_id,
                    target_entity_id,
                    relationship_type,
                    evidence_note,
                    confidence
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                source_id,
                target_id,
                relationship_type,
                evidence_note,
                confidence_value
            ))

            connection.commit()

            flash("Relationship added successfully.", "success")
            return redirect(url_for("relationships"))

        records = connection.execute("""
            SELECT
                r.relationship_id,
                r.source_entity_id,
                r.target_entity_id,
                r.relationship_type,
                r.evidence_note,
                r.confidence,
                source.display_name AS source_name,
                target.display_name AS target_name
            FROM relationships r
            JOIN entities source
                ON r.source_entity_id = source.entity_id
            JOIN entities target
                ON r.target_entity_id = target.entity_id
            ORDER BY r.relationship_id DESC
        """).fetchall()

        entity_records = connection.execute("""
            SELECT entity_id, display_name
            FROM entities
            ORDER BY display_name
        """).fetchall()

        return render_template(
            "relationships.html",
            relationships=records,
            entities=entity_records
        )

    except Exception:
        connection.rollback()
        app.logger.exception("Relationship Explorer failed")
        return "Unable to load relationships.", 500

    finally:
        connection.close()


# ==========================================
# EDIT RELATIONSHIP
# ==========================================

@app.route(
    "/relationships/edit/<int:relationship_id>",
    methods=["GET", "POST"]
)
def edit_relationship(relationship_id):

    connection = get_connection()

    try:
        relationship = connection.execute("""
            SELECT *
            FROM relationships
            WHERE relationship_id = ?
        """, (relationship_id,)).fetchone()

        if not relationship:
            flash("Relationship not found.", "error")
            return redirect(url_for("relationships"))

        entity_records = connection.execute("""
            SELECT entity_id, display_name
            FROM entities
            ORDER BY display_name
        """).fetchall()

        if request.method == "POST":

            source_id = request.form.get(
                "source_entity_id", ""
            ).strip()

            target_id = request.form.get(
                "target_entity_id", ""
            ).strip()

            relationship_type = request.form.get(
                "relationship_type", ""
            ).strip()

            confidence = request.form.get(
                "confidence", "0.5"
            ).strip()

            evidence_note = request.form.get(
                "evidence_note", ""
            ).strip()

            allowed_types = [
                "Association",
                "Affiliation",
                "Communication",
                "Collaboration",
                "Other"
            ]

            if not source_id or not target_id or source_id == target_id:
                flash(
                    "Please select two different entities.",
                    "error"
                )
                return redirect(url_for(
                    "edit_relationship",
                    relationship_id=relationship_id
                ))

            if relationship_type not in allowed_types:
                flash("Invalid relationship type.", "error")
                return redirect(url_for(
                    "edit_relationship",
                    relationship_id=relationship_id
                ))

            if len(evidence_note) > 1000:
                flash("Evidence note is too long.", "error")
                return redirect(url_for(
                    "edit_relationship",
                    relationship_id=relationship_id
                ))

            try:
                confidence_value = float(confidence)
            except ValueError:
                flash("Invalid confidence value.", "error")
                return redirect(url_for(
                    "edit_relationship",
                    relationship_id=relationship_id
                ))

            if not 0 <= confidence_value <= 1:
                flash(
                    "Confidence must be between 0 and 1.",
                    "error"
                )
                return redirect(url_for(
                    "edit_relationship",
                    relationship_id=relationship_id
                ))

            for selected_id in (source_id, target_id):

                exists = connection.execute(
                    "SELECT entity_id FROM entities WHERE entity_id = ?",
                    (selected_id,)
                ).fetchone()

                if not exists:
                    flash(
                        "Selected entity does not exist.",
                        "error"
                    )
                    return redirect(url_for(
                        "edit_relationship",
                        relationship_id=relationship_id
                    ))

            connection.execute("""
                UPDATE relationships
                SET
                    source_entity_id = ?,
                    target_entity_id = ?,
                    relationship_type = ?,
                    evidence_note = ?,
                    confidence = ?
                WHERE relationship_id = ?
            """, (
                source_id,
                target_id,
                relationship_type,
                evidence_note,
                confidence_value,
                relationship_id
            ))

            connection.commit()

            flash("Relationship updated successfully.", "success")
            return redirect(url_for("relationships"))

        return render_template(
            "edit_relationship.html",
            relationship=relationship,
            entities=entity_records
        )

    except Exception:
        connection.rollback()
        app.logger.exception("Edit relationship failed")
        return "Unable to edit relationship.", 500

    finally:
        connection.close()


# ==========================================
# DELETE RELATIONSHIP
# ==========================================

@app.route(
    "/relationships/delete/<int:relationship_id>",
    methods=["POST"]
)
def delete_relationship(relationship_id):

    connection = get_connection()

    try:
        existing = connection.execute("""
            SELECT relationship_id
            FROM relationships
            WHERE relationship_id = ?
        """, (relationship_id,)).fetchone()

        if not existing:
            flash("Relationship not found.", "error")
            return redirect(url_for("relationships"))

        connection.execute("""
            DELETE FROM relationships
            WHERE relationship_id = ?
        """, (relationship_id,))

        connection.commit()

        flash("Relationship deleted successfully.", "success")

    except Exception:
        connection.rollback()
        app.logger.exception("Delete relationship failed")
        flash("Unable to delete relationship.", "error")

    finally:
        connection.close()

    return redirect(url_for("relationships"))


# ==========================================
# NETWORK VISUALIZATION
# ==========================================

@app.route("/network")
def network():

    connection = get_connection()

    try:
        entities_data = connection.execute("""
            SELECT entity_id, display_name, entity_type
            FROM entities
            ORDER BY entity_id
        """).fetchall()

        relationships_data = connection.execute("""
            SELECT
                relationship_id,
                source_entity_id,
                target_entity_id,
                relationship_type
            FROM relationships
            ORDER BY relationship_id
        """).fetchall()

        nodes = [
            {
                "id": entity["entity_id"],
                "label": entity["display_name"],
                "group": entity["entity_type"]
            }
            for entity in entities_data
        ]

        edges = [
            {
                "id": relationship["relationship_id"],
                "from": relationship["source_entity_id"],
                "to": relationship["target_entity_id"],
                "label": relationship["relationship_type"]
            }
            for relationship in relationships_data
        ]

        return render_template(
            "network.html",
            nodes=nodes,
            edges=edges
        )

    except Exception:
        app.logger.exception("Network visualization failed")
        return "Unable to load network visualization.", 500

    finally:
        connection.close()


# ==========================================
# ANALYTICS
# ==========================================

@app.route("/analytics")
def analytics():

    connection = get_connection()

    try:
        entity_count = connection.execute(
            "SELECT COUNT(*) FROM entities"
        ).fetchone()[0]

        relationship_count = connection.execute(
            "SELECT COUNT(*) FROM relationships"
        ).fetchone()[0]

        entity_types = connection.execute("""
            SELECT entity_type, COUNT(*)
            FROM entities
            GROUP BY entity_type
            ORDER BY entity_type
        """).fetchall()

        relationship_types = connection.execute("""
            SELECT relationship_type, COUNT(*)
            FROM relationships
            GROUP BY relationship_type
            ORDER BY relationship_type
        """).fetchall()

        entity_labels = [
            row[0] for row in entity_types
        ]

        entity_values = [
            row[1] for row in entity_types
        ]

        relationship_labels = [
            row[0] for row in relationship_types
        ]

        relationship_values = [
            row[1] for row in relationship_types
        ]

        individual_count = connection.execute("""
            SELECT COUNT(*)
            FROM entities
            WHERE entity_type = 'Individual'
        """).fetchone()[0]

        organization_count = connection.execute("""
            SELECT COUNT(*)
            FROM entities
            WHERE entity_type = 'Organization'
        """).fetchone()[0]

        return render_template(
            "analytics.html",
            entity_count=entity_count,
            relationship_count=relationship_count,
            total_entities=entity_count,
            total_relationships=relationship_count,
            individual_count=individual_count,
            organization_count=organization_count,
            entity_types=entity_types,
            relationship_types=relationship_types,
            entity_labels=entity_labels,
            entity_values=entity_values,
            relationship_labels=relationship_labels,
            relationship_values=relationship_values
        )

    except Exception:
        app.logger.exception("Analytics failed")
        return "Unable to load analytics.", 500

    finally:
        connection.close()


# ==========================================
# REPORTS
# ==========================================

@app.route("/reports")
def reports():
    return render_template("reports.html")


# ==========================================
# CSV EXPORT HELPER
# ==========================================

def safe_csv_value(value):

    if value is None:
        return ""

    value = str(value)

    if value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value

    return value


# ==========================================
# EXPORT ENTITIES CSV
# ==========================================

@app.route("/export/entities")
def export_entities():

    connection = get_connection()

    try:
        records = connection.execute("""
            SELECT
                entity_id,
                display_name,
                entity_type,
                description
            FROM entities
            ORDER BY entity_id
        """).fetchall()

        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "Entity ID",
            "Display Name",
            "Entity Type",
            "Description"
        ])

        for record in records:
            writer.writerow([
                record["entity_id"],
                safe_csv_value(record["display_name"]),
                safe_csv_value(record["entity_type"]),
                safe_csv_value(record["description"])
            ])

        response = make_response("\ufeff" + output.getvalue())

        response.headers["Content-Type"] = (
            "text/csv; charset=utf-8"
        )

        response.headers["Content-Disposition"] = (
            "attachment; filename=NETRA_Entities.csv"
        )

        return response

    except Exception:
        app.logger.exception("Entity export failed")
        return "Unable to export entities.", 500

    finally:
        connection.close()


# ==========================================
# EXPORT RELATIONSHIPS CSV
# ==========================================

@app.route("/export/relationships")
def export_relationships():

    connection = get_connection()

    try:
        records = connection.execute("""
            SELECT
                r.relationship_id,
                source.display_name AS source_name,
                r.relationship_type,
                target.display_name AS target_name,
                r.evidence_note,
                r.confidence
            FROM relationships r
            JOIN entities source
                ON r.source_entity_id = source.entity_id
            JOIN entities target
                ON r.target_entity_id = target.entity_id
            ORDER BY r.relationship_id
        """).fetchall()

        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "Relationship ID",
            "Source Entity",
            "Relationship Type",
            "Target Entity",
            "Evidence Note",
            "Confidence"
        ])

        for record in records:
            writer.writerow([
                record["relationship_id"],
                safe_csv_value(record["source_name"]),
                safe_csv_value(record["relationship_type"]),
                safe_csv_value(record["target_name"]),
                safe_csv_value(record["evidence_note"]),
                record["confidence"]
            ])

        response = make_response("\ufeff" + output.getvalue())

        response.headers["Content-Type"] = (
            "text/csv; charset=utf-8"
        )

        response.headers["Content-Disposition"] = (
            "attachment; filename=NETRA_Relationships.csv"
        )

        return response

    except Exception:
        app.logger.exception("Relationship export failed")
        return "Unable to export relationships.", 500

    finally:
        connection.close()


# ==========================================
# AI ANALYSIS
# ==========================================

@app.route("/ai-analysis")
def ai_analysis():

    connection = get_connection()

    try:
        analysis = analyze_data(connection)

        return render_template(
            "ai_analysis.html",
            analysis=analysis
        )

    except Exception:
        app.logger.exception("AI analysis failed")
        return "Unable to perform AI analysis.", 500

    finally:
        connection.close()


# ==========================================
# CSV VALIDATION HELPER
# ==========================================

def validate_csv_file(uploaded_file, connection):

    if not uploaded_file or not uploaded_file.filename:
        return None, "Please select a CSV file."

    if not uploaded_file.filename.lower().endswith(".csv"):
        return None, "Only CSV files are supported."

    raw_data = uploaded_file.read()

    if not raw_data:
        return None, "The uploaded file is empty."

    decoded_data = None

    for encoding in ("utf-8-sig", "utf-16", "cp1252"):

        try:
            decoded_data = raw_data.decode(encoding)
            break

        except UnicodeDecodeError:
            continue

    if decoded_data is None:
        return None, "Unable to read CSV file encoding."

    decoded_data = decoded_data.lstrip("\ufeff")

    sample = decoded_data[:4096]

    try:
        dialect = csv.Sniffer().sniff(
            sample,
            delimiters=",;\t"
        )

    except csv.Error:
        dialect = csv.excel

    try:
        reader = csv.DictReader(
            io.StringIO(decoded_data, newline=""),
            dialect=dialect,
            restkey="_extra",
            restval=None,
            strict=True
        )

        if not reader.fieldnames:
            return None, "CSV headers are missing."

        headers = [
            header.strip().lower()
            if header is not None else ""
            for header in reader.fieldnames
        ]

        required_headers = {
            "display_name",
            "entity_type",
            "description"
        }

        if "" in headers:
            return None, "CSV contains an empty column name."

        if len(headers) != len(set(headers)):
            return None, "Duplicate CSV column names found."

        if not required_headers.issubset(set(headers)):
            return None, (
                "CSV must contain display_name, entity_type "
                "and description columns."
            )

        reader.fieldnames = headers

        valid_rows = []
        invalid_count = 0
        duplicate_count = 0
        seen_records = set()

        maximum_rows = 5000

        for row_number, row in enumerate(reader, start=1):

            if row_number > maximum_rows:
                return None, (
                    "CSV exceeds the maximum limit of "
                    "5000 data rows."
                )

            if (
                "_extra" in row
                or any(value is None for value in row.values())
            ):
                invalid_count += 1
                continue

            display_name = (
                row.get("display_name") or ""
            ).strip()

            entity_type = (
                row.get("entity_type") or ""
            ).strip()

            description = (
                row.get("description") or ""
            ).strip()

            if (
                not display_name
                or entity_type not in (
                    "Individual",
                    "Organization"
                )
                or len(display_name) > 100
                or len(description) > 1000
            ):
                invalid_count += 1
                continue

            record_key = (
                display_name.casefold(),
                entity_type.casefold()
            )

            if record_key in seen_records:
                duplicate_count += 1
                continue

            seen_records.add(record_key)

            existing = connection.execute("""
                SELECT entity_id
                FROM entities
                WHERE LOWER(display_name) = LOWER(?)
                AND LOWER(entity_type) = LOWER(?)
            """, (
                display_name,
                entity_type
            )).fetchone()

            if existing:
                duplicate_count += 1
                continue

            valid_rows.append({
                "display_name": display_name,
                "entity_type": entity_type,
                "description": description
            })

        return {
            "valid_rows": valid_rows,
            "valid_count": len(valid_rows),
            "invalid_count": invalid_count,
            "duplicate_count": duplicate_count
        }, None

    except csv.Error:
        return None, "Invalid or malformed CSV file."


# ==========================================
# DATA IMPORT
# ==========================================

@app.route("/import", methods=["GET", "POST"])
def import_data():

    if request.method == "GET":
        return render_template("import.html")

    connection = get_connection()

    try:
        action = request.form.get("action", "validate")

        if action not in ("validate", "import"):
            flash("Invalid import action.", "error")
            return redirect(url_for("import_data"))

        uploaded_file = request.files.get("file")

        result, error = validate_csv_file(
            uploaded_file,
            connection
        )

        if error:
            flash(error, "error")
            return redirect(url_for("import_data"))

        # VALIDATE ONLY - NO DATABASE CHANGES

        if action == "validate":

            validation_summary = {
                "valid_count": result["valid_count"],
                "invalid_count": result["invalid_count"],
                "duplicate_count": result["duplicate_count"]
            }

            return render_template(
                "import.html",
                validation=validation_summary
            )

        # IMPORT VALID RECORDS

        inserted_count = 0

        for row in result["valid_rows"]:

            connection.execute("""
                INSERT INTO entities (
                    display_name,
                    entity_type,
                    description,
                    is_synthetic
                )
                VALUES (?, ?, ?, 1)
            """, (
                row["display_name"],
                row["entity_type"],
                row["description"]
            ))

            inserted_count += 1

        connection.commit()

        flash(
            f"Import completed. Added: {inserted_count}. "
            f"Invalid: {result['invalid_count']}. "
            f"Duplicates skipped: {result['duplicate_count']}.",
            "success"
        )

        return redirect(url_for("entities"))

    except Exception:

        connection.rollback()

        app.logger.exception("CSV import failed")

        flash(
            "Import failed. Please check your CSV file.",
            "error"
        )

        return redirect(url_for("import_data"))

    finally:
        connection.close()


# ==========================================
# FILE SIZE ERROR HANDLER
# ==========================================

@app.errorhandler(413)
def file_too_large(error):

    flash(
        "File is too large. Maximum allowed size is 5 MB.",
        "error"
    )

    return redirect(url_for("import_data"))


# ==========================================
# DELETE ENTITY
# ==========================================

@app.route(
    "/entities/delete/<int:entity_id>",
    methods=["POST"]
)
def delete_entity(entity_id):

    connection = get_connection()

    try:
        existing = connection.execute("""
            SELECT entity_id
            FROM entities
            WHERE entity_id = ?
        """, (entity_id,)).fetchone()

        if not existing:
            flash("Entity not found.", "error")
            return redirect(url_for("entities"))

        linked_relationship = connection.execute("""
            SELECT relationship_id
            FROM relationships
            WHERE source_entity_id = ?
            OR target_entity_id = ?
            LIMIT 1
        """, (
            entity_id,
            entity_id
        )).fetchone()

        if linked_relationship:
            flash(
                "Cannot delete this entity because it has linked relationships.",
                "error"
            )
            return redirect(url_for("entities"))

        connection.execute("""
            DELETE FROM entities
            WHERE entity_id = ?
        """, (entity_id,))

        connection.commit()

        flash("Entity deleted successfully.", "success")

    except Exception:

        connection.rollback()

        app.logger.exception("Entity deletion failed")

        flash("Unable to delete entity.", "error")

    finally:
        connection.close()

    return redirect(url_for("entities"))


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":
    app.run(debug=False)
