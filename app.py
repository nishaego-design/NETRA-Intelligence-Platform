from flask import (
    Flask,
    render_template,
    Response,
    request,
    redirect,
    url_for,
    flash
)
from database import get_connection, initialize_database
from modules.ai_analysis import analyze_data
import csv
import io
import os


app = Flask(__name__)

# Required for flash messages.
# This default is for local development only.
app.config["SECRET_KEY"] = os.environ.get(
    "NETRA_SECRET_KEY",
    "netra-local-demo-secret-change-before-deployment"
)

# Maximum uploaded file size: 5 MB.
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

initialize_database()


# DASHBOARD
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


# ADD ENTITY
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


# EDIT ENTITY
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
            return "Another entity with these details already exists.", 409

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


# ENTITY EXPLORER
@app.route("/entities")
def entities():
    connection = get_connection()

    try:
        records = connection.execute("""
            SELECT e.entity_id,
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


# RELATIONSHIP EXPLORER
@app.route("/relationships", methods=["GET", "POST"])
def relationships():
    connection = get_connection()

    try:
        if request.method == "POST":

            source_id = request.form.get(
                "source_entity_id", type=int
            )

            target_id = request.form.get(
                "target_entity_id", type=int
            )

            relationship_type = request.form.get(
                "relationship_type", ""
            ).strip()

            confidence_value = request.form.get(
                "confidence", ""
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
                return "Please select both entities.", 400

            if source_id == target_id:
                return "Select two different entities.", 400

            if relationship_type not in allowed_types:
                return "Invalid relationship type.", 400

            if len(evidence_note) > 1000:
                return "Evidence note is too long.", 400

            try:
                confidence = float(confidence_value)
            except (ValueError, TypeError):
                return "Enter a valid confidence score.", 400

            if not 0 <= confidence <= 1:
                return "Confidence must be between 0 and 1.", 400

            selected_entities = connection.execute("""
                SELECT entity_id
                FROM entities
                WHERE entity_id IN (?, ?)
            """, (source_id, target_id)).fetchall()

            if len(selected_entities) != 2:
                return "One or both entities do not exist.", 400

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
                confidence
            ))

            connection.commit()

            return redirect(url_for("relationships"))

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

        entity_records = connection.execute("""
            SELECT entity_id, display_name, entity_type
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
        app.logger.exception("Relationship operation failed")
        return "Unable to process relationship.", 500

    finally:
        connection.close()


# EDIT RELATIONSHIP
@app.route(
    "/relationships/edit/<int:relationship_id>",
    methods=["GET", "POST"]
)
def edit_relationship(relationship_id):
    connection = get_connection()

    try:
        relationship = connection.execute("""
            SELECT relationship_id,
                   source_entity_id,
                   target_entity_id,
                   relationship_type,
                   evidence_note,
                   confidence
            FROM relationships
            WHERE relationship_id = ?
        """, (relationship_id,)).fetchone()

        if relationship is None:
            return "Relationship not found.", 404

        entity_records = connection.execute("""
            SELECT entity_id, display_name, entity_type
            FROM entities
            ORDER BY display_name
        """).fetchall()

        if request.method == "GET":
            return render_template(
                "edit_relationship.html",
                relationship=relationship,
                entities=entity_records
            )

        source_id = request.form.get(
            "source_entity_id", type=int
        )

        target_id = request.form.get(
            "target_entity_id", type=int
        )

        relationship_type = request.form.get(
            "relationship_type", ""
        ).strip()

        confidence_value = request.form.get(
            "confidence", ""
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
            return "Please select both entities.", 400

        if source_id == target_id:
            return "Select two different entities.", 400

        if relationship_type not in allowed_types:
            return "Invalid relationship type.", 400

        if len(evidence_note) > 1000:
            return "Evidence note is too long.", 400

        try:
            confidence = float(confidence_value)
        except (ValueError, TypeError):
            return "Enter a valid confidence score.", 400

        if not 0 <= confidence <= 1:
            return "Confidence must be between 0 and 1.", 400

        selected_entities = connection.execute("""
            SELECT entity_id
            FROM entities
            WHERE entity_id IN (?, ?)
        """, (source_id, target_id)).fetchall()

        if len(selected_entities) != 2:
            return "One or both entities do not exist.", 400

        connection.execute("""
            UPDATE relationships
            SET source_entity_id = ?,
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
            confidence,
            relationship_id
        ))

        connection.commit()

        return redirect(url_for("relationships"))

    except Exception:
        connection.rollback()
        app.logger.exception("Unable to edit relationship")
        return "Unable to edit relationship.", 500

    finally:
        connection.close()


# DELETE RELATIONSHIP
@app.route(
    "/relationships/delete/<int:relationship_id>",
    methods=["POST"]
)
def delete_relationship(relationship_id):
    connection = get_connection()

    try:
        relationship = connection.execute("""
            SELECT relationship_id
            FROM relationships
            WHERE relationship_id = ?
        """, (relationship_id,)).fetchone()

        if relationship is None:
            return "Relationship not found.", 404

        connection.execute("""
            DELETE FROM relationships
            WHERE relationship_id = ?
        """, (relationship_id,))

        connection.commit()

        return redirect(url_for("relationships"))

    except Exception:
        connection.rollback()
        app.logger.exception("Unable to delete relationship")
        return "Unable to delete relationship.", 500

    finally:
        connection.close()
        # NETWORK VISUALIZATION
@app.route("/network")
def network():
    connection = get_connection()

    try:
        entity_records = connection.execute("""
            SELECT entity_id, display_name, entity_type
            FROM entities
        """).fetchall()

        relationship_records = connection.execute("""
            SELECT relationship_id,
                   source_entity_id,
                   target_entity_id,
                   relationship_type,
                   evidence_note,
                   confidence
            FROM relationships
        """).fetchall()

        nodes = []

        for entity in entity_records:
            nodes.append({
                "id": entity["entity_id"],
                "label": entity["display_name"],
                "group": entity["entity_type"],
                "title": "Type: " + str(entity["entity_type"])
            })

        edges = []

        for relationship in relationship_records:
            edges.append({
                "id": relationship["relationship_id"],
                "from": relationship["source_entity_id"],
                "to": relationship["target_entity_id"],
                "label": relationship["relationship_type"],
                "title": (
                    "Evidence: " + str(relationship["evidence_note"])
                    + " | Confidence: "
                    + str(relationship["confidence"])
                )
            })

        return render_template(
            "network.html",
            nodes=nodes,
            edges=edges
        )

    finally:
        connection.close()


# ANALYTICS DASHBOARD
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

        entity_distribution = connection.execute("""
            SELECT entity_type, COUNT(*)
            FROM entities
            GROUP BY entity_type
        """).fetchall()

        relationship_distribution = connection.execute("""
            SELECT relationship_type, COUNT(*)
            FROM relationships
            GROUP BY relationship_type
        """).fetchall()

        return render_template(
            "analytics.html",
            entity_count=entity_count,
            relationship_count=relationship_count,
            individual_count=individual_count,
            organization_count=organization_count,
            entity_labels=[
                row[0] for row in entity_distribution
            ],
            entity_values=[
                row[1] for row in entity_distribution
            ],
            relationship_labels=[
                row[0] for row in relationship_distribution
            ],
            relationship_values=[
                row[1] for row in relationship_distribution
            ]
        )

    finally:
        connection.close()


# REPORTS CENTER
@app.route("/reports")
def reports():
    return render_template("reports.html")


# EXPORT ENTITIES CSV
@app.route("/export/entities")
def export_entities():
    connection = get_connection()

    try:
        records = connection.execute("""
            SELECT entity_id, display_name, entity_type, description
            FROM entities
            ORDER BY entity_id
        """).fetchall()

        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "Entity ID",
            "Entity Name",
            "Entity Type",
            "Description"
        ])

        for record in records:
            writer.writerow(list(record))

        csv_content = output.getvalue()

    finally:
        connection.close()

    return Response(
        "\ufeff" + csv_content,
        mimetype="text/csv",
        headers={
            "Content-Disposition":
            "attachment; filename=NETRA_Entities.csv"
        }
    )


# EXPORT RELATIONSHIPS CSV
@app.route("/export/relationships")
def export_relationships():
    connection = get_connection()

    try:
        records = connection.execute("""
            SELECT
                r.relationship_id,
                source.display_name,
                r.relationship_type,
                target.display_name,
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
            writer.writerow(list(record))

        csv_content = output.getvalue()

    finally:
        connection.close()

    return Response(
        "\ufeff" + csv_content,
        mimetype="text/csv",
        headers={
            "Content-Disposition":
            "attachment; filename=NETRA_Relationships.csv"
        }
    )


# AI ANALYSIS
@app.route("/ai-analysis")
def ai_analysis():
    connection = get_connection()

    try:
        analysis = analyze_data(connection)

        return render_template(
            "ai_analysis.html",
            analysis=analysis
        )

    finally:
        connection.close()
        # DATA IMPORT
@app.route("/import", methods=["GET", "POST"])
def import_data():
    if request.method == "GET":
        return render_template("import.html")

    uploaded_file = request.files.get("file")

    if not uploaded_file or not uploaded_file.filename:
        flash("Please select a CSV file.", "error")
        return redirect(url_for("import_data"))

    if not uploaded_file.filename.lower().endswith(".csv"):
        flash("Only CSV files are accepted.", "error")
        return redirect(url_for("import_data"))

    try:
        raw_content = uploaded_file.stream.read()

        if not raw_content:
            flash("The uploaded CSV file is empty.", "error")
            return redirect(url_for("import_data"))

        # Support common CSV encodings.
        try:
            content = raw_content.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                content = raw_content.decode("utf-16")
            except UnicodeDecodeError:
                content = raw_content.decode("cp1252")

        # Remove BOM and ignore blank lines before the header.
        content = content.lstrip("\ufeff")
        lines = [
            line for line in content.splitlines()
            if line.strip()
        ]

        if not lines:
            flash("The uploaded CSV file is empty.", "error")
            return redirect(url_for("import_data"))

        # Detect comma, semicolon, or tab separators.
        sample = "\n".join(lines[:5])

        try:
            dialect = csv.Sniffer().sniff(
                sample,
                delimiters=",;\t"
            )
        except csv.Error:
            dialect = csv.excel
            dialect.delimiter = ","

        reader = csv.DictReader(
            io.StringIO("\n".join(lines)),
            dialect=dialect
        )

        if not reader.fieldnames:
            flash(
                "The CSV header row could not be detected. "
                "The first row must contain "
                "display_name, entity_type, description.",
                "error"
            )
            return redirect(url_for("import_data"))

        # Normalize column names.
        normalized_headers = [
            (header or "").replace("\ufeff", "").strip().lower()
            for header in reader.fieldnames
        ]

        if len(normalized_headers) != len(set(normalized_headers)):
            flash(
                "The CSV contains duplicate column names.",
                "error"
            )
            return redirect(url_for("import_data"))

        required_headers = {
            "display_name",
            "entity_type",
            "description"
        }

        if not required_headers.issubset(set(normalized_headers)):
            flash(
                "Invalid CSV columns. Required columns are: "
                "display_name, entity_type, description. "
                "Detected columns: " + ", ".join(normalized_headers),
                "error"
            )
            return redirect(url_for("import_data"))

        reader.fieldnames = normalized_headers

        valid_records = []
        seen_records = set()
        duplicate_count = 0

        for row_number, row in enumerate(reader, start=2):

            if None in row:
                flash(
                    f"CSV row {row_number} contains extra values. "
                    "Check the commas in that row.",
                    "error"
                )
                return redirect(url_for("import_data"))

            if not any(
                str(value or "").strip()
                for value in row.values()
            ):
                continue

            name = (
                row.get("display_name") or ""
            ).strip()

            entity_type = (
                row.get("entity_type") or ""
            ).strip()

            description = (
                row.get("description") or ""
            ).strip()

            if not name:
                flash(
                    f"Missing entity name in CSV row {row_number}.",
                    "error"
                )
                return redirect(url_for("import_data"))

            if entity_type not in [
                "Individual",
                "Organization"
            ]:
                flash(
                    f"Invalid entity type in CSV row {row_number}. "
                    "Use Individual or Organization.",
                    "error"
                )
                return redirect(url_for("import_data"))

            if len(name) > 100 or len(description) > 1000:
                flash(
                    f"Text exceeds the allowed length in CSV row {row_number}.",
                    "error"
                )
                return redirect(url_for("import_data"))

            record_key = (
                name.casefold(),
                entity_type.casefold()
            )

            if record_key in seen_records:
                duplicate_count += 1
                continue

            seen_records.add(record_key)

            valid_records.append((
                name,
                entity_type,
                description
            ))

        if not valid_records:
            flash(
                "No new valid records were found in the CSV file.",
                "warning"
            )
            return redirect(url_for("import_data"))

        connection = get_connection()

        try:
            imported_count = 0

            for record in valid_records:

                existing = connection.execute(
                    """
                    SELECT entity_id
                    FROM entities
                    WHERE lower(display_name) = lower(?)
                    AND lower(entity_type) = lower(?)
                    """,
                    (record[0], record[1])
                ).fetchone()

                if existing:
                    duplicate_count += 1
                    continue

                connection.execute(
                    """
                    INSERT INTO entities
                    (display_name, entity_type, description, is_synthetic)
                    VALUES (?, ?, ?, 1)
                    """,
                    record
                )

                imported_count += 1

            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

        flash(
            f"Import completed! {imported_count} records imported "
            f"and {duplicate_count} duplicate records skipped.",
            "success"
        )

        return redirect(url_for("import_data"))

    except (UnicodeDecodeError, csv.Error):
        flash(
            "Unable to read this CSV file. Please save it as a standard "
            "CSV UTF-8 (Comma delimited) file and try again.",
            "error"
        )
        return redirect(url_for("import_data"))

    except Exception:
        app.logger.exception("CSV import failed")

        flash(
            "An unexpected error occurred during import.",
            "error"
        )

        return redirect(url_for("import_data"))


# FILE SIZE ERROR
@app.errorhandler(413)
def file_too_large(error):
    flash(
        "The uploaded file is too large. Maximum allowed size is 5 MB.",
        "error"
    )

    return redirect(url_for("import_data"))


# DELETE ENTITY
@app.route("/entities/delete/<int:entity_id>", methods=["POST"])
def delete_entity(entity_id):
    connection = get_connection()

    try:
        entity = connection.execute("""
            SELECT entity_id
            FROM entities
            WHERE entity_id = ?
        """, (entity_id,)).fetchone()

        if entity is None:
            return "Entity not found.", 404

        relationship = connection.execute("""
            SELECT relationship_id
            FROM relationships
            WHERE source_entity_id = ?
            OR target_entity_id = ?
            LIMIT 1
        """, (entity_id, entity_id)).fetchone()

        if relationship:
            return (
                "This entity cannot be deleted because it is "
                "connected to an existing relationship. "
                "Remove or update the relationship first."
            ), 400

        connection.execute("""
            DELETE FROM entities
            WHERE entity_id = ?
        """, (entity_id,))

        connection.commit()

        return redirect(url_for("entities"))

    except Exception:
        connection.rollback()
        app.logger.exception("Unable to delete entity")
        return "Unable to delete entity.", 500

    finally:
        connection.close()


# APPLICATION START
if __name__ == "__main__":
    app.run(debug=True)