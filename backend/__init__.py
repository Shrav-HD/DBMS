from backend.auth import auth_bp
from flask import Flask, render_template, redirect, url_for, session, flash, request
from backend.config import Config
from backend.db_connection import get_db_connection
from backend.mongo_connection import get_mongo_db
from backend.activity_log import log_activity
from datetime import datetime
from decimal import Decimal, InvalidOperation


def create_app():
    app = Flask(
        __name__,
        template_folder="../frontend/templates",
        static_folder="../frontend/static"
    )

    app.config.from_object(Config)

    app.register_blueprint(auth_bp)

    @app.route("/")
    def home():
        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            query = """
                SELECT
                    c.campaign_id,
                    c.title,
                    c.summary,
                    c.funding_goal,
                    c.end_date,
                    s.startup_name,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN t.transaction_status = 'success'
                                THEN con.amount
                                ELSE 0
                            END
                        ), 0
                    ) AS collected_amount

                FROM campaigns c

                JOIN startups s
                    ON c.startup_id = s.startup_id

                LEFT JOIN contributions con
                    ON c.campaign_id = con.campaign_id

                LEFT JOIN transactions t
                    ON con.contribution_id = t.contribution_id

                WHERE c.approval_status = 'approved'
                AND c.campaign_status = 'active'

                GROUP BY
                    c.campaign_id,
                    c.title,
                    c.summary,
                    c.funding_goal,
                    c.end_date,
                    s.startup_name
            """

            cursor.execute(query)
            campaigns = cursor.fetchall()

            for campaign in campaigns:
                goal = float(campaign["funding_goal"])
                collected = float(campaign["collected_amount"])

                campaign["funding_percentage"] = round(
                    (collected / goal) * 100, 2
                ) if goal > 0 else 0

                campaign["progress_width"] = min(
    campaign["funding_percentage"], 100
)

            return render_template(
                "index.html",
                campaigns=campaigns
            )

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()

        
    @app.route("/campaign/<int:campaign_id>")
    def campaign_details(campaign_id):

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            query = """
                SELECT
                    c.campaign_id,
                    c.title,
                    c.summary,
                    c.funding_goal,
                    c.start_date,
                    c.end_date,
                    c.approval_status,
                    c.campaign_status,
                    s.startup_name,
                    s.description AS startup_description,
                    s.website_url,
                    s.founded_year,
                    cat.category_name,

                    COALESCE(
                        SUM(
                            CASE
                                WHEN t.transaction_status = 'success'
                                THEN con.amount
                                ELSE 0
                            END
                        ), 0
                    ) AS collected_amount

                FROM campaigns c

                JOIN startups s
                    ON c.startup_id = s.startup_id

                JOIN categories cat
                    ON c.category_id = cat.category_id

                LEFT JOIN contributions con
                    ON c.campaign_id = con.campaign_id

                LEFT JOIN transactions t
                    ON con.contribution_id = t.contribution_id

                WHERE c.campaign_id = %s
                AND c.approval_status = 'approved'
                AND c.campaign_status = 'active'

                GROUP BY
                    c.campaign_id,
                    c.title,
                    c.summary,
                    c.funding_goal,
                    c.start_date,
                    c.end_date,
                    c.approval_status,
                    c.campaign_status,
                    s.startup_name,
                    s.description,
                    s.website_url,
                    s.founded_year,
                    cat.category_name
            """

            cursor.execute(query, (campaign_id,))
            campaign = cursor.fetchone()

            if campaign is None:
                flash("Campaign not found or is no longer available.")
                return redirect(url_for("home"))

            goal = float(campaign["funding_goal"])
            collected = float(campaign["collected_amount"])

            campaign["funding_percentage"] = round(
                (collected / goal) * 100, 2
            ) if goal > 0 else 0

            campaign["progress_width"] = min(
                campaign["funding_percentage"], 100
            )

            return render_template(
                "campaign_details.html",
                campaign=campaign
            )

        except Exception as e:
            print("Campaign details error:", e)
            flash("Unable to load campaign details right now.")
            return redirect(url_for("home"))

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()

    @app.route("/campaign/<int:campaign_id>/contribute", methods=["GET", "POST"])
    def contribute(campaign_id):
        print("CONTRIBUTE ROUTE REACHED:", campaign_id)

        if "user_id" not in session:
            flash("Please login to contribute.")
            return redirect(url_for("auth.login"))

        if session.get("role") != "contributor":
            flash("Only contributors can contribute to campaigns.")
            return redirect(url_for("home"))

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            cursor.execute("""
                SELECT campaign_id, title
                FROM campaigns
                WHERE campaign_id = %s
                  AND approval_status = 'approved'
                  AND campaign_status = 'active'
            """, (campaign_id,))

            campaign = cursor.fetchone()

            if not campaign:
                flash("Campaign is unavailable for contributions.")
                return redirect(url_for("home"))

            if request.method == "POST":

                amount_input = request.form.get("amount", "").strip()
                message = request.form.get("message", "").strip()
                demo_status = request.form.get("demo_status", "success")

                allowed_statuses = ["success", "pending", "failed"]

                try:
                    amount = float(amount_input)

                    if not amount_input or amount <= 0 or amount > 10000000:
                        raise ValueError

                except (ValueError, TypeError):
                    flash("Enter a valid contribution amount.")
                    return render_template(
                        "contribution_form.html",
                        campaign=campaign
                    )

                if demo_status not in allowed_statuses:
                    flash("Invalid transaction status selected.")
                    return render_template(
                        "contribution_form.html",
                        campaign=campaign
                    )

                try:
                    # No start_transaction() here

                    cursor.execute("""
                        INSERT INTO contributions
                        (campaign_id, contributor_user_id, amount, message)
                        VALUES (%s, %s, %s, %s)
                    """, (
                        campaign_id,
                        session["user_id"],
                        amount,
                        message or None
                    ))

                    contribution_id = cursor.lastrowid

                    import uuid

                    transaction_reference = (
                        "FB-DEMO-" + uuid.uuid4().hex[:12].upper()
                    )

                    cursor.execute("""
                        INSERT INTO transactions
                        (
                            contribution_id,
                            transaction_reference,
                            payment_method,
                            transaction_status,
                            processed_at
                        )
                        VALUES (
                            %s, %s, %s, %s,
                            CASE
                                WHEN %s IN ('success', 'failed')
                                THEN NOW()
                                ELSE NULL
                            END
                        )
                    """, (
                        contribution_id,
                        transaction_reference,
                        "DEMO",
                        demo_status,
                        demo_status
                    ))

                    connection.commit()

                    log_activity("contribute", {
                        "campaign_id": campaign_id,
                        "contribution_id": contribution_id,
                        "amount": amount,
                        "status": demo_status
                    })

                    if demo_status == "success":
                        flash("Contribution successful! Thank you for supporting this startup.")

                    elif demo_status == "pending":
                        flash("Your demo transaction is pending.")

                    else:
                        flash("Your demo transaction failed.")

                    return redirect(url_for("dashboard"))

                except Exception:
                    connection.rollback()
                    raise

            return render_template(
                "contribution_form.html",
                campaign=campaign
            )

        except Exception as e:
            print("CONTRIBUTION ROUTE ERROR:", repr(e))
            return f"Contribution route error: {e}", 500

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()

    
    @app.route("/entrepreneur/dashboard")
    def entrepreneur_dashboard():

        if "user_id" not in session:
            flash("Please login to continue.")
            return redirect(url_for("auth.login"))

        if session.get("role") != "entrepreneur":
            flash("You are not authorized to access this page.")
            return redirect(url_for("dashboard"))

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            # Fetch entrepreneur's startups
            cursor.execute(
                """
                SELECT
                    startup_id,
                    startup_name,
                    description,
                    founded_year
                FROM startups
                WHERE owner_user_id = %s
                """,
                (session["user_id"],)
            )

            startups = cursor.fetchall()

            # Fetch entrepreneur's campaigns
            cursor.execute(
                """
                SELECT
                    c.campaign_id,
                    c.title,
                    c.funding_goal,
                    c.campaign_status,
                    c.approval_status,
                    c.start_date,
                    c.end_date,
                    s.startup_name
                FROM campaigns c
                JOIN startups s ON c.startup_id = s.startup_id
                WHERE s.owner_user_id = %s
                ORDER BY c.campaign_id DESC
                """,
                (session["user_id"],)
            )

            campaigns = cursor.fetchall()

            return render_template(
                "entrepreneur_dashboard.html",
                startups=startups,
                campaigns=campaigns
            )

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()


    @app.route("/entrepreneur/startup/add", methods=["GET", "POST"])
    def add_startup():

        if "user_id" not in session:
            flash("Please login to continue.")
            return redirect(url_for("auth.login"))

        if session.get("role") != "entrepreneur":
            flash("You are not authorized to access this page.")
            return redirect(url_for("dashboard"))

        if request.method == "POST":

            startup_name = request.form.get("startup_name", "").strip()
            description = request.form.get("description", "").strip()
            website_url = request.form.get("website_url", "").strip()
            founded_year = request.form.get("founded_year", "").strip()

            if not startup_name or not description:
                flash("Startup name and description are required.")
                return redirect(url_for("add_startup"))

            founded_year = int(founded_year) if founded_year else None

            connection = None
            cursor = None

            try:
                connection = get_db_connection()
                cursor = connection.cursor()

                cursor.execute(
                    """
                    INSERT INTO startups
                    (owner_user_id, startup_name, description,
                     website_url, founded_year)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        session["user_id"],
                        startup_name,
                        description,
                        website_url or None,
                        founded_year
                    )
                )

                connection.commit()

                log_activity("add_startup", {
                    "startup_id": cursor.lastrowid,
                    "startup_name": startup_name
                })

                flash("Startup registered successfully!")
                return redirect(url_for("entrepreneur_dashboard"))

            finally:
                if cursor:
                    cursor.close()

                if connection and connection.is_connected():
                    connection.close()

        return render_template("add_startup.html")


    @app.route("/entrepreneur/campaign/add", methods=["GET", "POST"])
    def add_campaign():

        if "user_id" not in session:
            flash("Please login to continue.")
            return redirect(url_for("auth.login"))

        if session.get("role") != "entrepreneur":
            flash("You are not authorized to access this page.")
            return redirect(url_for("dashboard"))

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            # Get startups owned by the logged-in entrepreneur
            cursor.execute(
                """
                SELECT startup_id, startup_name
                FROM startups
                WHERE owner_user_id = %s
                """,
                (session["user_id"],)
            )

            startups = cursor.fetchall()

            # Get available campaign categories
            cursor.execute(
                """
                SELECT category_id, category_name
                FROM categories
                ORDER BY category_name
                """
            )

            categories = cursor.fetchall()

            if request.method == "POST":

                startup_id = request.form.get("startup_id")
                category_id = request.form.get("category_id")
                title = request.form.get("title", "").strip()
                summary = request.form.get("summary", "").strip()
                funding_goal = request.form.get("funding_goal")
                start_date = request.form.get("start_date")
                end_date = request.form.get("end_date")

                if not all([
                    startup_id, category_id, title, summary,
                    funding_goal, start_date, end_date
                ]):
                    flash("Please fill in all required fields.")
                else:
                    try:
                        funding_goal = float(funding_goal)

                        if funding_goal <= 0:
                            raise ValueError

                    except ValueError:
                        flash("Please enter a valid positive funding goal.")
                    else:
                        if end_date < start_date:
                            flash("Campaign deadline cannot be before its start date.")
                        else:
                            # Verify that the startup belongs to this entrepreneur
                            cursor.execute(
                                """
                                SELECT startup_id
                                FROM startups
                                WHERE startup_id = %s
                                AND owner_user_id = %s
                                """,
                                (startup_id, session["user_id"])
                            )

                            owned_startup = cursor.fetchone()

                            if not owned_startup:
                                flash("Invalid startup selected.")
                            else:
                                cursor.execute(
                                    """
                                    INSERT INTO campaigns
                                    (
                                        startup_id,
                                        category_id,
                                        title,
                                        summary,
                                        funding_goal,
                                        start_date,
                                        end_date
                                    )
                                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                                    """,
                                    (
                                        startup_id,
                                        category_id,
                                        title,
                                        summary,
                                        funding_goal,
                                        start_date,
                                        end_date
                                    )
                                )

                                connection.commit()

                                log_activity("add_campaign", {
                                    "campaign_id": cursor.lastrowid,
                                    "startup_id": int(startup_id),
                                    "title": title
                                })

                                flash("Campaign submitted successfully for admin approval!")
                                return redirect(
                                    url_for("entrepreneur_dashboard")
                                )

            return render_template(
                "add_campaign.html",
                startups=startups,
                categories=categories
            )

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()


    @app.route("/admin/dashboard")
    def admin_dashboard():

        # Check whether the user is logged in
        if "user_id" not in session:
            flash("Please login to continue.")
            return redirect(url_for("auth.login"))

        # Only admins can access this portal
        if session.get("role") != "admin":
            flash("You are not authorized to access the admin portal.")
            return redirect(url_for("dashboard"))

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            # Fetch platform statistics
            cursor.execute("""
                SELECT
                    (SELECT COUNT(*) FROM users) AS total_users,

                    (SELECT COUNT(*) FROM campaigns)
                    AS total_campaigns,

                    (SELECT COUNT(*)
                     FROM campaigns
                     WHERE approval_status = 'pending')
                    AS pending_campaigns,

                    (SELECT COALESCE(SUM(con.amount), 0)
                     FROM contributions con
                     JOIN transactions t
                     ON con.contribution_id = t.contribution_id
                     WHERE t.transaction_status = 'success')
                    AS total_funds
            """)

            stats = cursor.fetchone()

            # Fetch campaigns waiting for approval
            cursor.execute("""
                SELECT
                    c.campaign_id,
                    c.title,
                    c.summary,
                    c.funding_goal,
                    c.start_date,
                    c.end_date,
                    s.startup_name,
                    cat.category_name,
                    u.full_name AS entrepreneur_name

                FROM campaigns c

                JOIN startups s
                    ON c.startup_id = s.startup_id

                JOIN categories cat
                    ON c.category_id = cat.category_id

                JOIN users u
                    ON s.owner_user_id = u.user_id

                WHERE c.approval_status = 'pending'

                ORDER BY c.created_at DESC
            """)

            pending_campaigns = cursor.fetchall()

            return render_template(
                "admin_dashboard.html",
                stats=stats,
                pending_campaigns=pending_campaigns
            )

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()


    def notify_campaign_owner(cursor, campaign_id, notification_type, text):
        """Send a MongoDB notification to the owner of a campaign.
        The owner is looked up in MySQL. A failure here never stops the admin action."""
        try:
            cursor.execute("""
                SELECT s.owner_user_id, c.title
                FROM campaigns c
                JOIN startups s ON c.startup_id = s.startup_id
                WHERE c.campaign_id = %s
            """, (campaign_id,))
            row = cursor.fetchone()

            if row:
                owner_user_id, title = row[0], row[1]

                get_mongo_db().notifications.insert_one({
                    "user_id": owner_user_id,
                    "notification_text": f"{text}: {title}",
                    "type": notification_type,
                    "campaign_id": campaign_id,
                    "is_read": False,
                    "created_at": datetime.now()
                })

        except Exception as e:
            print("Owner notification failed:", e)


    @app.route("/admin/campaign/<int:campaign_id>/approve", methods=["POST"])
    def approve_campaign(campaign_id):

        if "user_id" not in session:
            flash("Please login to continue.")
            return redirect(url_for("auth.login"))

        if session.get("role") != "admin":
            flash("You are not authorized to perform this action.")
            return redirect(url_for("dashboard"))

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor()

            cursor.execute("""
                UPDATE campaigns
                SET approval_status = 'approved',
                    campaign_status = 'active'
                WHERE campaign_id = %s
                AND approval_status = 'pending'
            """, (campaign_id,))

            connection.commit()

            if cursor.rowcount > 0:
                notify_campaign_owner(
                    cursor, campaign_id, "campaign_approved",
                    "Your campaign has been approved and is now live"
                )
                log_activity("approve_campaign", {"campaign_id": campaign_id})
                flash("Campaign approved successfully!")
            else:
                flash("Campaign not found or already processed.")

            return redirect(url_for("admin_dashboard"))

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()


    @app.route("/admin/campaign/<int:campaign_id>/reject", methods=["POST"])
    def reject_campaign(campaign_id):

        if "user_id" not in session:
            flash("Please login to continue.")
            return redirect(url_for("auth.login"))

        if session.get("role") != "admin":
            flash("You are not authorized to perform this action.")
            return redirect(url_for("dashboard"))

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor()

            cursor.execute("""
                UPDATE campaigns
                SET approval_status = 'rejected'
                WHERE campaign_id = %s
                AND approval_status = 'pending'
            """, (campaign_id,))

            connection.commit()

            if cursor.rowcount > 0:
                notify_campaign_owner(
                    cursor, campaign_id, "campaign_rejected",
                    "Your campaign was rejected by the administrator"
                )
                log_activity("reject_campaign", {"campaign_id": campaign_id})
                flash("Campaign rejected.")
            else:
                flash("Campaign not found or already processed.")

            return redirect(url_for("admin_dashboard"))

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()


    @app.route("/admin/users")
    def admin_users():

        if "user_id" not in session:
            flash("Please login to continue.")
            return redirect(url_for("auth.login"))

        if session.get("role") != "admin":
            flash("You are not authorized to access this page.")
            return redirect(url_for("dashboard"))

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            cursor.execute("""
                SELECT
                    user_id,
                    full_name,
                    email,
                    role,
                    account_status,
                    created_at
                FROM users
                ORDER BY created_at DESC
            """)

            users = cursor.fetchall()

            return render_template(
                "admin_users.html",
                users=users
            )

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()


    @app.route("/admin/users/<int:user_id>/suspend", methods=["POST"])
    def suspend_user(user_id):

        if "user_id" not in session:
            flash("Please login to continue.")
            return redirect(url_for("auth.login"))

        if session.get("role") != "admin":
            flash("You are not authorized to perform this action.")
            return redirect(url_for("dashboard"))

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor()

            cursor.execute("""
                UPDATE users
                SET account_status = 'suspended'
                WHERE user_id = %s
                AND role != 'admin'
                AND account_status = 'active'
            """, (user_id,))

            connection.commit()

            if cursor.rowcount > 0:
                log_activity("suspend_user", {"target_user_id": user_id})
                flash("User suspended successfully!")
            else:
                flash("User not found or cannot be suspended.")

            return redirect(url_for("admin_users"))

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()


    @app.route("/admin/users/<int:user_id>/reactivate", methods=["POST"])
    def reactivate_user(user_id):

        if "user_id" not in session:
            flash("Please login to continue.")
            return redirect(url_for("auth.login"))

        if session.get("role") != "admin":
            flash("You are not authorized to perform this action.")
            return redirect(url_for("dashboard"))

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor()

            cursor.execute("""
                UPDATE users
                SET account_status = 'active'
                WHERE user_id = %s
                AND role != 'admin'
                AND account_status = 'suspended'
            """, (user_id,))

            connection.commit()

            if cursor.rowcount > 0:
                log_activity("reactivate_user", {"target_user_id": user_id})
                flash("User reactivated successfully!")
            else:
                flash("User not found or is already active.")

            return redirect(url_for("admin_users"))

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()


    
    @app.route("/dashboard")
    def dashboard():

        if "user_id" not in session:
            flash("Please login to continue.")
            return redirect(url_for("auth.login"))

        role = session.get("role")

        if role not in ["contributor", "entrepreneur", "admin"]:
            session.clear()
            return redirect(url_for("auth.login"))

        if role != "contributor":
            return render_template(
                "dashboard.html",
                user_name=session.get("full_name"),
                role=role
            )

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            cursor.execute("""
                SELECT
                    COUNT(*) AS total_contributions,

                    COALESCE(SUM(
                        CASE
                            WHEN t.transaction_status = 'success'
                            THEN con.amount
                            ELSE 0
                        END
                    ), 0) AS total_successful_amount,

                    COALESCE(SUM(
                        CASE
                            WHEN t.transaction_status = 'pending'
                            THEN 1
                            ELSE 0
                        END
                    ), 0) AS pending_contributions

            FROM contributions con

            LEFT JOIN transactions t
                ON con.contribution_id = t.contribution_id

            WHERE con.contributor_user_id = %s
            """, (session["user_id"],))

            contribution_stats = cursor.fetchone()

            cursor.execute("""
                SELECT
                    con.contribution_id,
                    con.amount,
                    con.message,
                    con.created_at,
                    c.title AS campaign_title,
                    s.startup_name,
                    t.transaction_reference,
                    t.payment_method,
                    t.transaction_status,
                    t.processed_at

                FROM contributions con

                JOIN campaigns c
                    ON con.campaign_id = c.campaign_id

                JOIN startups s
                    ON c.startup_id = s.startup_id

                LEFT JOIN transactions t
                    ON con.contribution_id = t.contribution_id

                WHERE con.contributor_user_id = %s

                ORDER BY con.created_at DESC
            """, (session["user_id"],))

            contribution_history = cursor.fetchall()

            return render_template(
                "dashboard.html",
                user_name=session.get("full_name"),
                role=role,
                contribution_stats=contribution_stats,
                contribution_history=contribution_history
            )

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()


    # ============================
    # MILESTONE MANAGEMENT
    # ============================

    @app.route("/entrepreneur/campaign/<int:campaign_id>/milestones", methods=["GET", "POST"])
    def manage_milestones(campaign_id):
        if "user_id" not in session or session.get("role") != "entrepreneur":
            flash("Please log in as an entrepreneur.", "error")
            return redirect(url_for("login"))

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        try:
            # Verify that this campaign belongs to the logged-in entrepreneur
            cursor.execute("""
                SELECT c.campaign_id, c.title, c.funding_goal,
                       s.startup_name
                FROM campaigns c
                JOIN startups s ON c.startup_id = s.startup_id
                WHERE c.campaign_id = %s
                  AND s.owner_user_id = %s
            """, (campaign_id, session["user_id"]))

            campaign = cursor.fetchone()

            if not campaign:
                flash("Campaign not found or access denied.", "error")
                return redirect(url_for("entrepreneur_dashboard"))

            if request.method == "POST":
                title = request.form.get("milestone_title", "").strip()
                description = request.form.get("description", "").strip()
                allocated_amount = request.form.get("allocated_amount", "").strip()
                target_date = request.form.get("target_date") or None

                if not title or not allocated_amount:
                    flash("Milestone title and allocated amount are required.", "error")
                else:
                    try:
                        allocated_amount = float(allocated_amount)

                        if allocated_amount <= 0:
                            flash("Allocated amount must be greater than zero.", "error")
                        else:
                            # Check total milestone budget allocation
                            cursor.execute("""
                                SELECT COALESCE(SUM(allocated_amount), 0) AS total_allocated
                                FROM milestones
                                WHERE campaign_id = %s
                            """, (campaign_id,))

                            current_total = float(
                                cursor.fetchone()["total_allocated"]
                            )

                            if current_total + allocated_amount > float(campaign["funding_goal"]):
                                flash(
                                    "Total milestone allocation cannot exceed the campaign funding goal.",
                                    "error"
                                )
                            else:
                                cursor.execute("""
                                    INSERT INTO milestones
                                    (campaign_id, milestone_title, description,
                                     allocated_amount, target_date)
                                    VALUES (%s, %s, %s, %s, %s)
                                """, (
                                    campaign_id,
                                    title,
                                    description or None,
                                    allocated_amount,
                                    target_date
                                ))

                                connection.commit()

                                log_activity("add_milestone", {
                                    "campaign_id": campaign_id,
                                    "milestone_id": cursor.lastrowid,
                                    "milestone_title": title,
                                    "allocated_amount": allocated_amount
                                })

                                flash("Milestone added successfully!", "success")

                    except ValueError:
                        flash("Please enter a valid allocated amount.", "error")

            # Retrieve campaign milestones
            cursor.execute("""
                SELECT *
                FROM milestones
                WHERE campaign_id = %s
                ORDER BY target_date ASC, milestone_id ASC
            """, (campaign_id,))

            milestones = cursor.fetchall()

            # Calculate allocation total
            total_allocated = sum(
                float(m["allocated_amount"]) for m in milestones
            )

            return render_template(
                "milestones.html",
                campaign=campaign,
                milestones=milestones,
                total_allocated=total_allocated
            )

        except Exception as e:
           if connection:
            connection.rollback()

           print("MILESTONE ERROR:", repr(e))
           return f"Milestone Error: {e}", 500

        finally:
            cursor.close()
            connection.close()


    # ============================
    # UPDATE MILESTONE STATUS
    # ============================

    @app.route("/entrepreneur/milestone/<int:milestone_id>/status", methods=["POST"])
    def update_milestone_status(milestone_id):
        if "user_id" not in session or session.get("role") != "entrepreneur":
            flash("Please log in as an entrepreneur.", "error")
            return redirect(url_for("login"))

        new_status = request.form.get("milestone_status")

        allowed_statuses = [
            "planned",
            "in_progress",
            "completed",
            "delayed"
        ]

        if new_status not in allowed_statuses:
            flash("Invalid milestone status.", "error")
            return redirect(url_for("entrepreneur_dashboard"))

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute("""
                SELECT m.milestone_id, m.campaign_id
                FROM milestones m
                JOIN campaigns c ON m.campaign_id = c.campaign_id
                JOIN startups s ON c.startup_id = s.startup_id
                WHERE m.milestone_id = %s
                  AND s.owner_user_id = %s
            """, (milestone_id, session["user_id"]))

            milestone = cursor.fetchone()

            if not milestone:
                flash("Milestone not found or access denied.", "error")
                return redirect(url_for("entrepreneur_dashboard"))

            cursor.execute("""
                UPDATE milestones
                SET milestone_status = %s
                WHERE milestone_id = %s
            """, (new_status, milestone_id))

            connection.commit()

            flash("Milestone status updated successfully!", "success")

            return redirect(url_for(
                "manage_milestones",
                campaign_id=milestone["campaign_id"]
            ))

        except Exception as e:
            connection.rollback()
            print("MILESTONE STATUS ERROR:", repr(e))
            flash("Unable to update milestone status.", "error")
            return redirect(url_for("entrepreneur_dashboard"))

        finally:
            cursor.close()
            connection.close()


    # ==========================================
    # FUND UTILIZATION AND EXPENSE TRACKING
    # ==========================================

    @app.route("/entrepreneur/campaign/<int:campaign_id>/expenses", methods=["GET", "POST"])
    def manage_fund_utilization(campaign_id):

        if "user_id" not in session or session.get("role") != "entrepreneur":
            flash("Please log in as an entrepreneur.", "error")
            return redirect(url_for("auth.login"))

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            # Verify campaign ownership
            cursor.execute("""
                SELECT
                    c.campaign_id,
                    c.title,
                    c.funding_goal,
                    s.startup_name
                FROM campaigns c
                JOIN startups s ON c.startup_id = s.startup_id
                WHERE c.campaign_id = %s
                  AND s.owner_user_id = %s
            """, (campaign_id, session["user_id"]))

            campaign = cursor.fetchone()

            if not campaign:
                flash("Campaign not found or access denied.", "error")
                return redirect(url_for("entrepreneur_dashboard"))

            if request.method == "POST":

                milestone_id = request.form.get("milestone_id")
                amount_input = request.form.get("amount", "").strip()
                expense_description = request.form.get("expense_description", "").strip()
                expense_date = request.form.get("expense_date")
                receipt_reference = request.form.get("receipt_reference", "").strip()

                if not milestone_id or not amount_input or not expense_description or not expense_date:
                    flash("Please complete all required expense fields.", "error")

                else:
                    

                    try:
                        expense_amount = Decimal(amount_input)

                        if not expense_amount.is_finite() or expense_amount <= 0:
                            flash("Expense amount must be greater than zero.", "error")

                        else:
                            # Verify milestone belongs to this campaign
                            cursor.execute("""
                                SELECT milestone_id, milestone_title, allocated_amount
                                FROM milestones
                                WHERE milestone_id = %s
                                  AND campaign_id = %s
                            """, (milestone_id, campaign_id))

                            milestone = cursor.fetchone()

                            if not milestone:
                                flash("Invalid milestone selected.", "error")

                            else:
                                # Calculate already recorded expenses
                                cursor.execute("""
                                    SELECT COALESCE(SUM(amount), 0) AS total_spent
                                    FROM fund_utilization
                                    WHERE milestone_id = %s
                                """, (milestone_id,))

                                total_spent = Decimal(str(
                                    cursor.fetchone()["total_spent"]
                                ))

                                allocated_amount = Decimal(str(
                                    milestone["allocated_amount"]
                                ))

                                if total_spent + expense_amount > allocated_amount:
                                    remaining = allocated_amount - total_spent

                                    flash(
                                        f"Expense exceeds milestone budget. "
                                        f"Remaining budget: ₹{remaining:.2f}",
                                        "error"
                                    )

                                else:
                                    cursor.execute("""
                                        INSERT INTO fund_utilization
                                        (
                                            campaign_id,
                                            milestone_id,
                                            recorded_by,
                                            amount,
                                            expense_description,
                                            expense_date,
                                            receipt_reference
                                        )
                                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                                    """, (
                                        campaign_id,
                                        milestone_id,
                                        session["user_id"],
                                        expense_amount,
                                        expense_description,
                                        expense_date,
                                        receipt_reference or None
                                    ))

                                    connection.commit()

                                    log_activity("add_expense", {
                                        "campaign_id": campaign_id,
                                        "milestone_id": int(milestone_id),
                                        "utilization_id": cursor.lastrowid,
                                        "amount": float(expense_amount)
                                    })

                                    flash("Expense recorded successfully!", "success")

                    except (InvalidOperation, ValueError):
                        flash("Please enter a valid expense amount.", "error")

            # Fetch milestone list with allocated and spent budgets
            cursor.execute("""
                SELECT
                    m.milestone_id,
                    m.milestone_title,
                    m.allocated_amount,
                    m.milestone_status,
                    COALESCE(SUM(f.amount), 0) AS total_spent
                FROM milestones m
                LEFT JOIN fund_utilization f
                    ON m.milestone_id = f.milestone_id
                WHERE m.campaign_id = %s
                GROUP BY
                    m.milestone_id,
                    m.milestone_title,
                    m.allocated_amount,
                    m.milestone_status
                ORDER BY m.target_date, m.milestone_id
            """, (campaign_id,))

            milestones = cursor.fetchall()

            # Fetch all expense records
            cursor.execute("""
                SELECT
                    f.utilization_id,
                    f.amount,
                    f.expense_description,
                    f.expense_date,
                    f.receipt_reference,
                    m.milestone_title
                FROM fund_utilization f
                JOIN milestones m ON f.milestone_id = m.milestone_id
                WHERE f.campaign_id = %s
                ORDER BY f.expense_date DESC, f.utilization_id DESC
            """, (campaign_id,))

            expenses = cursor.fetchall()

            total_spent = sum(
                (Decimal(str(e["amount"])) for e in expenses),
                Decimal("0.00")
            )

            return render_template(
                "fund_utilization.html",
                campaign=campaign,
                milestones=milestones,
                expenses=expenses,
                total_spent=total_spent
            )

        except Exception as e:
            if connection:
                connection.rollback()

            print("FUND UTILIZATION ERROR:", repr(e))
            return f"Fund Utilization Error: {e}", 500

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()


    # ==========================================
    # CAMPAIGN TRANSPARENCY
    # ==========================================

    @app.route("/campaign/<int:campaign_id>/transparency")
    def campaign_transparency(campaign_id):

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            # Campaign information and successful funds collected
            cursor.execute("""
                SELECT
                    c.campaign_id,
                    c.title,
                    c.summary,
                    c.funding_goal,
                    c.campaign_status,
                    s.startup_name,
                    COALESCE(
                        (
                            SELECT SUM(co.amount)
                            FROM contributions co
                            JOIN transactions t
                                ON t.contribution_id = co.contribution_id
                            WHERE co.campaign_id = c.campaign_id
                              AND t.transaction_status = 'success'
                        ), 0
                    ) AS total_collected
                FROM campaigns c
                JOIN startups s
                    ON c.startup_id = s.startup_id
                WHERE c.campaign_id = %s
                  AND c.approval_status = 'approved'
            """, (campaign_id,))

            campaign = cursor.fetchone()

            if not campaign:
                flash("Campaign not found.", "error")
                return redirect(url_for("home"))

            # Fetch milestone budget and expense information
            cursor.execute("""
                SELECT
                    m.milestone_id,
                    m.milestone_title,
                    m.description,
                    m.allocated_amount,
                    m.target_date,
                    m.milestone_status,
                    COALESCE(SUM(f.amount), 0) AS total_spent
                FROM milestones m
                LEFT JOIN fund_utilization f
                    ON m.milestone_id = f.milestone_id
                WHERE m.campaign_id = %s
                GROUP BY
                    m.milestone_id,
                    m.milestone_title,
                    m.description,
                    m.allocated_amount,
                    m.target_date,
                    m.milestone_status
                ORDER BY m.target_date, m.milestone_id
            """, (campaign_id,))

            milestones = cursor.fetchall()

            # Fetch expense history for public transparency
            cursor.execute("""
                SELECT
                    f.amount,
                    f.expense_description,
                    f.expense_date,
                    f.receipt_reference,
                    m.milestone_title
                FROM fund_utilization f
                JOIN milestones m
                    ON f.milestone_id = m.milestone_id
                WHERE f.campaign_id = %s
                ORDER BY f.expense_date DESC, f.utilization_id DESC
            """, (campaign_id,))

            expenses = cursor.fetchall()

            # Calculate campaign totals
            total_allocated = sum(
                float(m["allocated_amount"]) for m in milestones
            )

            total_spent = sum(
                float(m["total_spent"]) for m in milestones
            )

            total_collected = float(campaign["total_collected"] or 0)

            remaining_allocated = max(
                total_allocated - total_spent, 0
            )

            utilization_percentage = (
                (total_spent / total_allocated) * 100
                if total_allocated > 0 else 0
            )

            return render_template(
                "campaign_transparency.html",
                campaign=campaign,
                milestones=milestones,
                expenses=expenses,
                total_allocated=total_allocated,
                total_spent=total_spent,
                total_collected=total_collected,
                remaining_allocated=remaining_allocated,
                utilization_percentage=utilization_percentage
            )

        except Exception as e:
            print("TRANSPARENCY ERROR:", repr(e))
            return f"Transparency Error: {e}", 500

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()


    # ==========================================
    # ADMIN REPORTS AND ANALYTICS
    # ==========================================

    @app.route("/admin/reports")
    def admin_reports():

        if "user_id" not in session:
            flash("Please log in to continue.", "error")
            return redirect(url_for("auth.login"))

        if session.get("role") != "admin":
            flash("Access denied. Admin only.", "error")
            return redirect(url_for("dashboard"))

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            # 1. User statistics by role
            cursor.execute("""
                SELECT
                    role,
                    COUNT(*) AS total_users
                FROM users
                GROUP BY role
                ORDER BY role
            """)
            user_report = cursor.fetchall()

            # 2. Campaign funding performance
            cursor.execute("""
                SELECT
                    c.campaign_id,
                    c.title,
                    s.startup_name,
                    c.funding_goal,
                    c.campaign_status,
                    c.approval_status,
                    COALESCE(SUM(
                        CASE
                            WHEN t.transaction_status = 'success'
                            THEN co.amount
                            ELSE 0
                        END
                    ), 0) AS total_collected,
                    COUNT(DISTINCT co.contribution_id) AS total_contributions
                FROM campaigns c
                JOIN startups s
                    ON c.startup_id = s.startup_id
                LEFT JOIN contributions co
                    ON c.campaign_id = co.campaign_id
                LEFT JOIN transactions t
                    ON co.contribution_id = t.contribution_id
                GROUP BY
                    c.campaign_id,
                    c.title,
                    s.startup_name,
                    c.funding_goal,
                    c.campaign_status,
                    c.approval_status
                ORDER BY total_collected DESC
            """)
            campaign_report = cursor.fetchall()

            # 3. Transaction statistics
            cursor.execute("""
                SELECT
                    transaction_status,
                    COUNT(*) AS total_transactions,
                    COALESCE(SUM(co.amount), 0) AS total_amount
                FROM transactions t
                JOIN contributions co
                    ON t.contribution_id = co.contribution_id
                GROUP BY transaction_status
                ORDER BY transaction_status
            """)
            transaction_report = cursor.fetchall()

            
            # 4. Campaign-wise fund utilization
            cursor.execute("""
                SELECT
                    c.campaign_id,
                    c.title,
                    COALESCE(
                        (
                            SELECT SUM(m.allocated_amount)
                            FROM milestones m
                            WHERE m.campaign_id = c.campaign_id
                        ), 0
                    ) AS total_allocated,
                    COALESCE(
                        (
                            SELECT SUM(f.amount)
                            FROM fund_utilization f
                            WHERE f.campaign_id = c.campaign_id
                        ), 0
                    ) AS total_expenses
                FROM campaigns c
                ORDER BY total_expenses DESC
            """)
            utilization_report = cursor.fetchall()

            # 5. Milestone status report
            cursor.execute("""
                SELECT
                    milestone_status,
                    COUNT(*) AS total_milestones
                FROM milestones
                GROUP BY milestone_status
                ORDER BY milestone_status
            """)
            milestone_report = cursor.fetchall()

            # 6. Summary metrics
            cursor.execute("""
                SELECT
                    (SELECT COUNT(*) FROM users) AS total_users,
                    (SELECT COUNT(*) FROM campaigns) AS total_campaigns,
                    (SELECT COUNT(*) FROM contributions) AS total_contributions,
                    (
                        SELECT COALESCE(SUM(co.amount), 0)
                        FROM contributions co
                        JOIN transactions t
                            ON co.contribution_id = t.contribution_id
                        WHERE t.transaction_status = 'success'
                    ) AS total_successful_funding,
                    (
                        SELECT COALESCE(SUM(amount), 0)
                        FROM fund_utilization
                    ) AS total_expenses
            """)
            summary = cursor.fetchone()

            return render_template(
                "admin_reports.html",
                user_report=user_report,
                campaign_report=campaign_report,
                transaction_report=transaction_report,
                utilization_report=utilization_report,
                milestone_report=milestone_report,
                summary=summary
            )

        except Exception as e:
            if connection:
                connection.rollback()

            print("ADMIN REPORT ERROR:", repr(e))
            return f"Admin Report Error: {e}", 500

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()



    # ==========================================
    # CAMPAIGN UPDATES AND CONTRIBUTOR NOTIFICATIONS (MongoDB)
    # ==========================================

    @app.route("/entrepreneur/campaign/<int:campaign_id>/updates", methods=["GET", "POST"])
    def manage_campaign_updates(campaign_id):

        if "user_id" not in session or session.get("role") != "entrepreneur":
            flash("Please log in as an entrepreneur.", "error")
            return redirect(url_for("auth.login"))

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            # Verify that the campaign belongs to this entrepreneur (MySQL).
            cursor.execute("""
                SELECT c.campaign_id, c.title, s.owner_user_id
                FROM campaigns c
                JOIN startups s ON c.startup_id = s.startup_id
                WHERE c.campaign_id = %s
            """, (campaign_id,))
            campaign = cursor.fetchone()

            if not campaign:
                flash("Campaign not found.", "error")
                return redirect(url_for("entrepreneur_dashboard"))

            if campaign["owner_user_id"] != session["user_id"]:
                flash("You are not authorized to manage this campaign.", "error")
                return redirect(url_for("entrepreneur_dashboard"))

            mongo_db = get_mongo_db()

            if request.method == "POST":
                update_title = request.form.get("update_title", "").strip()
                update_content = request.form.get("update_content", "").strip()

                if not update_title or not update_content:
                    flash("Both update title and content are required.", "error")
                    return redirect(url_for(
                        "manage_campaign_updates", campaign_id=campaign_id
                    ))

                if len(update_title) > 150:
                    flash("Update title must be 150 characters or fewer.", "error")
                    return redirect(url_for(
                        "manage_campaign_updates", campaign_id=campaign_id
                    ))

                now = datetime.now()

                # 1. Save the update in MongoDB
                result = mongo_db.campaign_updates.insert_one({
                    "campaign_id": campaign_id,
                    "posted_by": session["user_id"],
                    "update_title": update_title,
                    "update_content": update_content,
                    "posted_at": now
                })

                # 2. Find users with a successful contribution to this campaign (MySQL)
                cursor.execute("""
                    SELECT DISTINCT con.contributor_user_id
                    FROM contributions con
                    JOIN transactions t
                        ON t.contribution_id = con.contribution_id
                    WHERE con.campaign_id = %s
                      AND t.transaction_status = 'success'
                """, (campaign_id,))
                contributors = cursor.fetchall()

                # 3. One notification document per contributor (MongoDB)
                notification_text = (
                    f"New update posted for campaign: {campaign['title']}"
                )

                notifications = [
                    {
                        "user_id": contributor["contributor_user_id"],
                        "notification_text": notification_text,
                        "type": "campaign_update",
                        "campaign_id": campaign_id,
                        "is_read": False,
                        "created_at": now
                    }
                    for contributor in contributors
                ]

                if notifications:
                    mongo_db.notifications.insert_many(notifications)

                log_activity("post_update", {
                    "campaign_id": campaign_id,
                    "update_id": str(result.inserted_id),
                    "notified_users": len(notifications)
                })

                flash("Campaign update posted successfully!", "success")
                return redirect(url_for(
                    "manage_campaign_updates", campaign_id=campaign_id
                ))

            updates = get_campaign_updates(mongo_db, campaign_id)

            return render_template(
                "campaign_updates.html",
                campaign=campaign,
                updates=updates,
                entrepreneur_mode=True
            )

        except Exception as e:
            print("CAMPAIGN UPDATES ERROR:", repr(e))
            flash("Unable to manage campaign updates right now.", "error")
            return redirect(url_for("entrepreneur_dashboard"))

        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()


    def get_campaign_updates(mongo_db, campaign_id):
        """Read the updates of one campaign from MongoDB, newest first.
        The Mongo _id is passed to the templates as a string update_id."""
        updates = list(
            mongo_db.campaign_updates
            .find({"campaign_id": campaign_id})
            .sort("posted_at", -1)
        )

        for update in updates:
            update["update_id"] = str(update.pop("_id"))

        return updates


    @app.route("/campaign/<int:campaign_id>/updates")
    def view_campaign_updates(campaign_id):

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            # Only approved campaigns have publicly viewable updates (MySQL).
            cursor.execute("""
                SELECT campaign_id, title
                FROM campaigns
                WHERE campaign_id = %s
                  AND approval_status = 'approved'
            """, (campaign_id,))
            campaign = cursor.fetchone()

            if not campaign:
                return "Campaign not found.", 404

            updates = get_campaign_updates(get_mongo_db(), campaign_id)

            return render_template(
                "campaign_updates_public.html",
                campaign=campaign,
                updates=updates,
                entrepreneur_mode=False
            )

        except Exception as e:
            print("PUBLIC CAMPAIGN UPDATES ERROR:", repr(e))
            return "Unable to load campaign updates right now.", 500

        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()


    # =====================================================
    # NOTIFICATIONS (MongoDB)
    # =====================================================

    @app.route("/notifications")
    def notifications_page():

        if "user_id" not in session:
            return redirect(url_for("auth.login"))

        try:
            notifications = list(
                get_mongo_db().notifications
                .find({"user_id": session["user_id"]})
                .sort("created_at", -1)
            )

            for notification in notifications:
                notification["notification_id"] = str(notification.pop("_id"))

            return render_template(
                "notifications.html",
                notifications=notifications
            )

        except Exception as e:
            print("NOTIFICATIONS ERROR:", e)
            return "Unable to load notifications. Please try again.", 500


    # =====================================================
    # ADMIN ACTIVITY LOG (MongoDB)
    # =====================================================

    @app.route("/admin/activity")
    def admin_activity():

        if "user_id" not in session:
            flash("Please login to continue.")
            return redirect(url_for("auth.login"))

        if session.get("role") != "admin":
            flash("You are not authorized to access this page.")
            return redirect(url_for("dashboard"))

        try:
            mongo_db = get_mongo_db()

            # Latest 100 activity logs
            logs = list(
                mongo_db.activity_logs
                .find()
                .sort("created_at", -1)
                .limit(100)
            )

            # Count by action, using an aggregation pipeline
            action_counts = list(mongo_db.activity_logs.aggregate([
                {"$group": {"_id": "$action", "total": {"$sum": 1}}},
                {"$sort": {"total": -1}}
            ]))

            return render_template(
                "admin_activity.html",
                logs=logs,
                action_counts=action_counts
            )

        except Exception as e:
            print("ADMIN ACTIVITY ERROR:", e)
            flash("Unable to load the activity log right now.")
            return redirect(url_for("admin_dashboard"))


    # ================= ADMIN TRANSACTIONS =================

    @app.route("/admin/transactions")
    def admin_transactions():

        if "user_id" not in session:
            return redirect(url_for("auth.login"))

        if session.get("role") != "admin":
            return "Access denied. Admins only.", 403

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            cursor.execute("""
                SELECT
                    t.contribution_id,
                    t.payment_method,
                    t.transaction_status,
                    c.campaign_id,
                    c.title AS campaign_title,
                    co.amount,
                    co.contributor_user_id,
                    u.full_name AS contributor_name,
                    u.email AS contributor_email
                FROM transactions t
                JOIN contributions co
                    ON t.contribution_id = co.contribution_id
                JOIN campaigns c
                    ON co.campaign_id = c.campaign_id
                JOIN users u
                    ON co.contributor_user_id = u.user_id
                ORDER BY t.contribution_id DESC
            """)

            transactions = cursor.fetchall()

            return render_template(
                "admin_transactions.html",
                transactions=transactions
            )

        except Exception as e:
            print("ADMIN TRANSACTIONS ERROR:", e)
            return "Unable to load transactions.", 500

        finally:
            if cursor:
                cursor.close()

            if connection:
                connection.close()


    return app
