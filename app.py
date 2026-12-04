
import os
from functools import wraps
from uuid import uuid4

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash
)

from database import init_db, get_db_connection
from werkzeug.security import generate_password_hash

app = Flask(__name__)

# Development secret key.
# Replace this with a secure environment variable before deployment.
app.config["SECRET_KEY"] = os.environ.get(
    "OPENCLINDU_SECRET_KEY",
    "development-only-change-this-key"
)

# Initialize database
init_db()


# ----------------------------------
# LOGIN PROTECTION
# ----------------------------------

def login_required(view):

    @wraps(view)
    def wrapped_view(*args, **kwargs):

        if "user_id" not in session:
            return redirect(url_for("login"))

        return view(*args, **kwargs)

    return wrapped_view


# ----------------------------------
# HOME PAGE
# ----------------------------------

@app.route("/")
def index():

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))


# ----------------------------------
# LOGIN PAGE
# ----------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        from werkzeug.security import check_password_hash

        connection = get_db_connection()

        user = connection.execute(
            "SELECT * FROM users WHERE username = ?",
            (username,)
        ).fetchone()

        connection.close()

        if user and check_password_hash(
            user["password_hash"], password
        ):

            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["full_name"] = user["full_name"]
            session["role"] = user["role"]

            return redirect(url_for("dashboard"))

        flash("Invalid username or password.", "error")

    return render_template("login.html")


# ----------------------------------
# DASHBOARD
# ----------------------------------

@app.route("/dashboard")
@login_required
def dashboard():

    connection = get_db_connection()

    patient_count = connection.execute(
        "SELECT COUNT(*) FROM patients"
    ).fetchone()[0]

    appointment_count = connection.execute(
        "SELECT COUNT(*) FROM appointments"
    ).fetchone()[0]

    consultation_count = connection.execute(
        "SELECT COUNT(*) FROM consultations"
    ).fetchone()[0]

    connection.close()

    return render_template(
        "dashboard.html",
        patient_count=patient_count,
        appointment_count=appointment_count,
        consultation_count=consultation_count
    )

# ----------------------------------
# PATIENT MANAGEMENT
# ----------------------------------

@app.route("/patients", methods=["GET", "POST"])
@login_required
def patients():

    connection = get_db_connection()
    search_results = None

    if request.method == "POST":

        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        date_of_birth = request.form.get("date_of_birth", "")
        gender = request.form.get("gender", "")
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()

        if not first_name or not last_name or not date_of_birth:
            flash("Please complete all required fields.", "error")

        elif gender not in ["Male", "Female", "Other"]:
            flash("Please select a valid gender.", "error")

        else:

            patient_number = "OPD-" + uuid4().hex[:10].upper()

            try:
                connection.execute(
                    """
                    INSERT INTO patients (
                        patient_number,
                        first_name,
                        last_name,
                        date_of_birth,
                        gender,
                        phone,
                        address
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        patient_number,
                        first_name,
                        last_name,
                        date_of_birth,
                        gender,
                        phone,
                        address
                    )
                )

                connection.commit()

                flash(
                    f"Patient registered successfully! Patient number: {patient_number}",
                    "success"
                )

            except Exception:
                connection.rollback()
                flash("Patient registration failed. Please try again.", "error")

    
        # SEARCH EXISTING PATIENTS
        search_term = request.args.get("search", "").strip()

        search_results = None

        if search_term:
            search_pattern = f"%{search_term}%"

            search_results = connection.execute(
                """
                SELECT * FROM patients
                WHERE patient_number LIKE ?
                OR first_name LIKE ?
                OR last_name LIKE ?
                OR phone LIKE ?
                ORDER BY id DESC
                """,
                (
                    search_pattern,
                    search_pattern,
                    search_pattern,
                    search_pattern
                )
            ).fetchall()

    patient_records = connection.execute(
        "SELECT * FROM patients ORDER BY id DESC"
    ).fetchall()

    connection.close()

    return render_template(
    "patients.html",
    patients=patient_records,
    search_results=search_results
)

# ----------------------------------
# INDIVIDUAL PATIENT PROFILE
# ----------------------------------

@app.route("/patients/<int:patient_id>")
@login_required
def patient_profile(patient_id):

    connection = get_db_connection()

    patient = connection.execute(
        "SELECT * FROM patients WHERE id = ?",
        (patient_id,)
    ).fetchone()

    connection.close()

    if patient is None:
        return "Patient not found", 404

    return render_template(
        "patient_profile.html",
        patient=patient
    )

# ----------------------------------
# APPOINTMENT MANAGEMENT
# ----------------------------------

@app.route("/appointments", methods=["GET", "POST"])
@login_required
def appointments():

    connection = get_db_connection()

    if request.method == "POST":

        patient_id = request.form.get("patient_id", "")
        appointment_date = request.form.get("appointment_date", "")
        appointment_time = request.form.get("appointment_time", "")
        department = request.form.get("department", "")

        valid_departments = [
            "General Medicine",
            "Cardiology",
            "Surgery",
            "Pediatrics",
            "Maternity",
            "Laboratory",
            "Radiology",
            "Pharmacy"
        ]

        patient = None

        if patient_id.isdigit():
            patient = connection.execute(
                "SELECT id FROM patients WHERE id = ?",
                (int(patient_id),)
            ).fetchone()

        if not patient:
            flash("Please select a valid registered patient.", "error")

        elif not appointment_date or not appointment_time:
            flash("Please provide the appointment date and time.", "error")

        elif department not in valid_departments:
            flash("Please select a valid department.", "error")

        else:
            connection.execute(
                """
                INSERT INTO appointments (
                    patient_id,
                    appointment_date,
                    appointment_time,
                    department,
                    status
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    int(patient_id),
                    appointment_date,
                    appointment_time,
                    department,
                    "Scheduled"
                )
            )

            connection.commit()

            flash("Appointment scheduled successfully!", "success")

    patients = connection.execute(
        "SELECT id, patient_number, first_name, last_name FROM patients ORDER BY first_name"
    ).fetchall()

    appointment_records = connection.execute(
        """
        SELECT
            appointments.*,
            patients.first_name,
            patients.last_name
        FROM appointments
        JOIN patients
            ON appointments.patient_id = patients.id
        ORDER BY appointments.appointment_date DESC,
                 appointments.appointment_time DESC
        """
    ).fetchall()

    connection.close()

    return render_template(
        "appointments.html",
        patients=patients,
        appointments=appointment_records
    )

# ----------------------------------
# CONSULTATION MANAGEMENT
# ----------------------------------

@app.route("/consultations", methods=["GET", "POST"])
@login_required
def consultations():

    connection = get_db_connection()

    if request.method == "POST":

        patient_id = request.form.get("patient_id", "")
        chief_complaint = request.form.get(
            "chief_complaint", ""
        ).strip()

        clinical_notes = request.form.get(
            "clinical_notes", ""
        ).strip()

        patient = None

        if patient_id.isdigit():
            patient = connection.execute(
                "SELECT id FROM patients WHERE id = ?",
                (int(patient_id),)
            ).fetchone()

        if not patient:
            flash("Please select a valid patient.", "error")

        elif not chief_complaint or not clinical_notes:
            flash("Please complete all consultation fields.", "error")

        else:

            connection.execute(
                """
                INSERT INTO consultations (
                    patient_id,
                    doctor_id,
                    consultation_date,
                    chief_complaint,
                    clinical_notes
                )
                VALUES (?, ?, CURRENT_DATE, ?, ?)
                """,
                (
                    int(patient_id),
                    session["user_id"],
                    chief_complaint,
                    clinical_notes
                )
            )

            connection.commit()

            flash(
                "Consultation saved successfully!",
                "success"
            )

    consultation_records = connection.execute(
        """
        SELECT
            consultations.*,
            patients.first_name,
            patients.last_name
        FROM consultations
        JOIN patients
            ON consultations.patient_id = patients.id
        ORDER BY consultations.id DESC
        """
    ).fetchall()

    patients = connection.execute(
        """
        SELECT id, patient_number, first_name, last_name
        FROM patients
        ORDER BY first_name
        """
    ).fetchall()

    connection.close()

    return render_template(
        "consultations.html",
        patients=patients,
        consultations=consultation_records
    )

# ----------------------------------
# DIAGNOSIS MANAGEMENT
# ----------------------------------

@app.route("/diagnoses", methods=["GET", "POST"])
@login_required
def diagnoses():

    connection = get_db_connection()

    if request.method == "POST":

        consultation_id = request.form.get("consultation_id", "")
        diagnosis = request.form.get("diagnosis", "").strip()
        diagnosis_code = request.form.get("diagnosis_code", "").strip()

        consultation = None

        if consultation_id.isdigit():
            consultation = connection.execute(
                "SELECT id FROM consultations WHERE id = ?",
                (int(consultation_id),)
            ).fetchone()

        if not consultation:
            flash("Please select a valid consultation.", "error")

        elif not diagnosis:
            flash("Please enter a diagnosis description.", "error")

        else:
            connection.execute(
                """
                INSERT INTO diagnoses (
                    consultation_id,
                    diagnosis,
                    diagnosis_code
                )
                VALUES (?, ?, ?)
                """,
                (
                    int(consultation_id),
                    diagnosis,
                    diagnosis_code
                )
            )

            connection.commit()

            flash("Diagnosis recorded successfully!", "success")

    consultation_records = connection.execute(
        """
        SELECT
            consultations.id,
            consultations.consultation_date,
            consultations.chief_complaint,
            patients.first_name || ' ' || patients.last_name AS patient_name
        FROM consultations
        JOIN patients
            ON consultations.patient_id = patients.id
        ORDER BY consultations.id DESC
        """
    ).fetchall()

    diagnosis_records = connection.execute(
        """
        SELECT
            diagnoses.*,
            consultations.consultation_date,
            patients.first_name || ' ' || patients.last_name AS patient_name
        FROM diagnoses
        JOIN consultations
            ON diagnoses.consultation_id = consultations.id
        JOIN patients
            ON consultations.patient_id = patients.id
        ORDER BY diagnoses.id DESC
        """
    ).fetchall()

    connection.close()

    return render_template(
        "diagnoses.html",
        consultations=consultation_records,
        diagnoses=diagnosis_records
    )

# ----------------------------------
# PRESCRIPTION MANAGEMENT
# ----------------------------------

@app.route("/prescriptions", methods=["GET", "POST"])
@login_required
def prescriptions():

    connection = get_db_connection()

    if request.method == "POST":

        patient_id = request.form.get("patient_id", "")
        consultation_id = request.form.get("consultation_id", "")
        medication = request.form.get("medication", "").strip()
        dosage = request.form.get("dosage", "").strip()
        instructions = request.form.get("instructions", "").strip()

        patient = None

        if patient_id.isdigit():
            patient = connection.execute(
                "SELECT id FROM patients WHERE id = ?",
                (int(patient_id),)
            ).fetchone()

        consultation = None

        if consultation_id:
            if consultation_id.isdigit():
                consultation = connection.execute(
                    """
                    SELECT id FROM consultations
                    WHERE id = ? AND patient_id = ?
                    """,
                    (int(consultation_id), int(patient_id))
                ).fetchone()

        if not patient:
            flash("Please select a valid patient.", "error")

        elif consultation_id and not consultation:
            flash("The selected consultation does not belong to this patient.", "error")

        elif not medication or not dosage:
            flash("Medication and dosage are required.", "error")

        else:
            connection.execute(
                """
                INSERT INTO prescriptions (
                    patient_id,
                    consultation_id,
                    medication,
                    dosage,
                    instructions
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    int(patient_id),
                    int(consultation_id) if consultation_id else None,
                    medication,
                    dosage,
                    instructions
                )
            )

            connection.commit()

            flash("Prescription saved successfully!", "success")

    patient_records = connection.execute(
        """
        SELECT id, patient_number, first_name, last_name
        FROM patients
        ORDER BY first_name
        """
    ).fetchall()

    consultation_records = connection.execute(
        """
        SELECT
            consultations.id,
            consultations.consultation_date,
            patients.first_name || ' ' || patients.last_name AS patient_name
        FROM consultations
        JOIN patients
            ON consultations.patient_id = patients.id
        ORDER BY consultations.id DESC
        """
    ).fetchall()

    prescription_records = connection.execute(
        """
        SELECT
            prescriptions.*,
            patients.first_name || ' ' || patients.last_name AS patient_name
        FROM prescriptions
        JOIN patients
            ON prescriptions.patient_id = patients.id
        ORDER BY prescriptions.id DESC
        """
    ).fetchall()

    connection.close()

    return render_template(
        "prescriptions.html",
        patients=patient_records,
        consultations=consultation_records,
        prescriptions=prescription_records
    )

# ----------------------------------
# LABORATORY MANAGEMENT
# ----------------------------------

@app.route("/laboratory", methods=["GET", "POST"])
@login_required
def laboratory():

    connection = get_db_connection()

    if request.method == "POST":

        patient_id = request.form.get("patient_id", "")
        test_name = request.form.get("test_name", "").strip()

        patient = None

        if patient_id.isdigit():
            patient = connection.execute(
                "SELECT id FROM patients WHERE id = ?",
                (int(patient_id),)
            ).fetchone()

        if not patient:
            flash("Please select a valid registered patient.", "error")

        elif not test_name:
            flash("Please enter a laboratory test name.", "error")

        else:
            connection.execute(
                """
                INSERT INTO laboratory_orders (
                    patient_id,
                    test_name,
                    status,
                    order_date
                )
                VALUES (?, ?, ?, CURRENT_DATE)
                """,
                (
                    int(patient_id),
                    test_name,
                    "Pending"
                )
            )

            connection.commit()

            flash("Laboratory test ordered successfully!", "success")

    patient_records = connection.execute(
        """
        SELECT id, patient_number, first_name, last_name
        FROM patients
        ORDER BY first_name
        """
    ).fetchall()

    laboratory_records = connection.execute(
        """
        SELECT
            laboratory_orders.*,
            patients.first_name || ' ' || patients.last_name AS patient_name
        FROM laboratory_orders
        JOIN patients
            ON laboratory_orders.patient_id = patients.id
        ORDER BY laboratory_orders.id DESC
        """
    ).fetchall()

    connection.close()

    return render_template(
        "laboratory.html",
        patients=patient_records,
        laboratory_orders=laboratory_records
    )

# ----------------------------------
# UPDATE LABORATORY RESULTS
# ----------------------------------

@app.route("/laboratory/update/<int:order_id>", methods=["POST"])
@login_required
def update_laboratory(order_id):

    connection = get_db_connection()

    status = request.form.get("status", "")
    result = request.form.get("result", "").strip()

    valid_statuses = [
        "Pending",
        "In Progress",
        "Completed",
        "Cancelled"
    ]

    order = connection.execute(
        "SELECT id FROM laboratory_orders WHERE id = ?",
        (order_id,)
    ).fetchone()

    if not order:
        flash("Laboratory order not found.", "error")

    elif status not in valid_statuses:
        flash("Invalid laboratory status.", "error")

    elif status == "Completed" and not result:
        flash("Enter the verified result before completing the test.", "error")

    else:
        connection.execute(
            """
            UPDATE laboratory_orders
            SET status = ?, result = ?
            WHERE id = ?
            """,
            (status, result, order_id)
        )

        connection.commit()

        flash("Laboratory order updated successfully!", "success")

    connection.close()

    return redirect(url_for("laboratory"))


# ----------------------------------
# RADIOLOGY MANAGEMENT
# ----------------------------------

@app.route("/radiology", methods=["GET", "POST"])
@login_required
def radiology():

    connection = get_db_connection()

    if request.method == "POST":

        patient_id = request.form.get("patient_id", "")
        examination = request.form.get("examination", "")

        valid_examinations = [
            "X-Ray",
            "CT Scan",
            "MRI",
            "Ultrasound",
            "Mammography",
            "Echocardiography",
            "Other"
        ]

        patient = None

        if patient_id.isdigit():
            patient = connection.execute(
                "SELECT id FROM patients WHERE id = ?",
                (int(patient_id),)
            ).fetchone()

        if not patient:
            flash("Please select a valid registered patient.", "error")

        elif examination not in valid_examinations:
            flash("Please select a valid examination.", "error")

        else:
            connection.execute(
                """
                INSERT INTO radiology_orders (
                    patient_id,
                    examination,
                    status,
                    order_date
                )
                VALUES (?, ?, ?, CURRENT_DATE)
                """,
                (
                    int(patient_id),
                    examination,
                    "Pending"
                )
            )

            connection.commit()

            flash("Radiology examination requested successfully!", "success")

    patient_records = connection.execute(
        """
        SELECT id, patient_number, first_name, last_name
        FROM patients
        ORDER BY first_name
        """
    ).fetchall()

    radiology_records = connection.execute(
        """
        SELECT
            radiology_orders.*,
            patients.first_name || ' ' || patients.last_name AS patient_name
        FROM radiology_orders
        JOIN patients
            ON radiology_orders.patient_id = patients.id
        ORDER BY radiology_orders.id DESC
        """
    ).fetchall()

    connection.close()

    return render_template(
        "radiology.html",
        patients=patient_records,
        radiology_orders=radiology_records
    )

# ----------------------------------
# UPDATE RADIOLOGY REPORTS
# ----------------------------------

@app.route("/radiology/update/<int:order_id>", methods=["POST"])
@login_required
def update_radiology(order_id):

    connection = get_db_connection()

    status = request.form.get("status", "")
    report = request.form.get("report", "").strip()

    valid_statuses = [
        "Pending",
        "In Progress",
        "Completed",
        "Cancelled"
    ]

    order = connection.execute(
        "SELECT id FROM radiology_orders WHERE id = ?",
        (order_id,)
    ).fetchone()

    if not order:
        flash("Radiology examination not found.", "error")

    elif status not in valid_statuses:
        flash("Invalid radiology status.", "error")

    elif status == "Completed" and not report:
        flash("Enter the verified radiology report before completing the examination.", "error")

    else:
        connection.execute(
            """
            UPDATE radiology_orders
            SET status = ?, report = ?
            WHERE id = ?
            """,
            (status, report, order_id)
        )

        connection.commit()

        flash("Radiology report updated successfully!", "success")

    connection.close()

    return redirect(url_for("radiology"))

# ----------------------------------
# BILLING MANAGEMENT
# ----------------------------------

@app.route("/billing", methods=["GET", "POST"])
@login_required
def billing():

    import math

    connection = get_db_connection()

    if request.method == "POST":

        patient_id = request.form.get("patient_id", "")
        total_amount = request.form.get("total_amount", "")
        payment_status = request.form.get("payment_status", "")

        valid_statuses = [
            "Unpaid",
            "Paid",
            "Partially Paid"
        ]

        patient = None

        if patient_id.isdigit():
            patient = connection.execute(
                "SELECT id FROM patients WHERE id = ?",
                (int(patient_id),)
            ).fetchone()

        try:
            amount = float(total_amount)
        except (ValueError, TypeError):
            amount = 0

        if not patient:
            flash("Please select a valid registered patient.", "error")

        elif not math.isfinite(amount) or amount <= 0:
            flash("Please enter a valid invoice amount greater than zero.", "error")

        elif payment_status not in valid_statuses:
            flash("Please select a valid payment status.", "error")

        else:
            connection.execute(
                """
                INSERT INTO invoices (
                    patient_id,
                    total_amount,
                    payment_status
                )
                VALUES (?, ?, ?)
                """,
                (
                    int(patient_id),
                    amount,
                    payment_status
                )
            )

            connection.commit()

            flash("Invoice created successfully!", "success")

    patient_records = connection.execute(
        """
        SELECT id, patient_number, first_name, last_name
        FROM patients
        ORDER BY first_name
        """
    ).fetchall()

    invoice_records = connection.execute(
        """
        SELECT
            invoices.*,
            patients.first_name || ' ' || patients.last_name AS patient_name
        FROM invoices
        JOIN patients
            ON invoices.patient_id = patients.id
        ORDER BY invoices.id DESC
        """
    ).fetchall()

    connection.close()

    return render_template(
        "billing.html",
        patients=patient_records,
        invoices=invoice_records
    )

# ----------------------------------
# USER MANAGEMENT
# ----------------------------------

@app.route("/users", methods=["GET", "POST"])
@login_required
def users():

    # Only administrators can manage users
    if session.get("role") != "Administrator":
        flash("Only administrators can manage user accounts.", "error")
        return redirect(url_for("dashboard"))

    connection = get_db_connection()

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "")

        valid_roles = [
            "Administrator",
            "Doctor",
            "Nurse",
            "Receptionist",
            "Laboratory Staff",
            "Radiology Staff",
            "Pharmacist",
            "Accountant"
        ]

        if not full_name or not username:
            flash("Please enter the full name and username.", "error")

        elif len(password) < 12:
            flash("Password must contain at least 12 characters.", "error")

        elif role not in valid_roles:
            flash("Please select a valid staff role.", "error")

        else:
            existing_user = connection.execute(
                "SELECT id FROM users WHERE username = ?",
                (username,)
            ).fetchone()

            if existing_user:
                flash("That username is already in use.", "error")

            else:
                password_hash = generate_password_hash(
                    password,
                    method="pbkdf2:sha256"
                )

                connection.execute(
                    """
                    INSERT INTO users
                    (full_name, username, password_hash, role)
                    VALUES (?, ?, ?, ?)
                    """,
                    (full_name, username, password_hash, role)
                )

                connection.commit()
                flash("Staff account created successfully!", "success")

    user_records = connection.execute(
        """
        SELECT id, full_name, username, role, created_at
        FROM users
        ORDER BY id DESC
        """
    ).fetchall()

    connection.close()

    return render_template("users.html", users=user_records)


# ----------------------------------
# LOGOUT
# ----------------------------------

@app.route("/logout")
@login_required
def logout():

    session.clear()

    flash("You have successfully logged out.", "success")

    return redirect(url_for("login"))


# ----------------------------------
# RUN APPLICATION
# ----------------------------------

if __name__ == "__main__":

    app.run(debug=True)
