
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
from mysql.connector import Error

from backend.db_connection import get_db_connection
from backend.activity_log import log_activity

auth_bp = Blueprint("auth", __name__)


# ---------------- REGISTER ----------------

@auth_bp.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        role = request.form.get("role", "contributor")

        if not full_name or not email or not password:
            flash("Please fill in all required fields.")
            return redirect(url_for("auth.register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("auth.register"))

        if password != confirm_password:
            flash("Passwords do not match.")
            return redirect(url_for("auth.register"))

        if role not in ["contributor", "entrepreneur"]:
            flash("Invalid account role.")
            return redirect(url_for("auth.register"))

        password_hash = generate_password_hash(password)

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor()

            cursor.execute(
                """
                INSERT INTO users
                (full_name, email, password_hash, phone, role)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (full_name, email, password_hash, phone or None, role)
            )

            connection.commit()

            log_activity(
                "register",
                {"email": email, "role": role},
                user_id=cursor.lastrowid,
                role=role
            )

            flash("Registration successful! Please log in.")
            return redirect(url_for("auth.login"))

        except Error as error:
            if connection:
                connection.rollback()

            if getattr(error, "errno", None) == 1062:
                flash("This email is already registered.")
            else:
                print("Registration error:", error)
                flash("Registration failed. Please try again.")

        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    return render_template("register.html")


# ---------------- LOGIN ----------------

@auth_bp.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter your email and password.")
            return redirect(url_for("auth.login"))

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            cursor.execute(
                """
                SELECT user_id, full_name, email,
                       password_hash, role, account_status
                FROM users
                WHERE email = %s
                """,
                (email,)
            )

            user = cursor.fetchone()

            if user and check_password_hash(user["password_hash"], password):

                if user["account_status"] != "active":
                    log_activity(
                        "login_failed",
                        {"email": email, "reason": "account suspended"},
                        user_id=user["user_id"],
                        role=user["role"]
                    )
                    flash("Your account is suspended.")
                    return redirect(url_for("auth.login"))

                session.clear()
                session["user_id"] = user["user_id"]
                session["full_name"] = user["full_name"]
                session["role"] = user["role"]

                log_activity("login", {"email": email})

                flash("Login successful!")

                if user["role"] == "entrepreneur":
                    return redirect(url_for("entrepreneur_dashboard"))

                return redirect(url_for("dashboard"))

            # Never log the password, only the email that was tried
            log_activity("login_failed", {"email": email, "reason": "invalid credentials"})

            flash("Invalid email or password.")

        except Error as error:
            print("Login error:", error)
            flash("Unable to log in. Please try again.")

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()

    return render_template("login.html")



# ---------------- LOGOUT ----------------

@auth_bp.route("/logout")
def logout():

    # Log before clearing the session so we still know who logged out
    if "user_id" in session:
        log_activity("logout")

    session.clear()

    flash("You have been logged out.")
    return redirect(url_for("home"))
