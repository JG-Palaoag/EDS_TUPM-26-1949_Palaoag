"""Flask entry point: routes, authentication and protected research views.
Data processing lives in the `analysis/` package (no statistics are computed here)."""
import logging
import threading
from urllib.parse import urlparse

from dotenv import load_dotenv

load_dotenv()

import pandas as pd  # noqa: E402
from flask import (Flask, abort, flash, redirect, render_template, request,  # noqa: E402
                   send_from_directory, url_for)
from flask_login import current_user, login_required, login_user, logout_user  # noqa: E402
from flask_wtf.csrf import CSRFError  # noqa: E402
from sqlalchemy.exc import IntegrityError  # noqa: E402

import config  # noqa: E402
from analysis import PipelineError, load_results, run_pipeline  # noqa: E402
from extensions import csrf, db, login_manager  # noqa: E402
from forms import LoginForm, RegistrationForm  # noqa: E402
from models import User  # noqa: E402

log = logging.getLogger("eds")
_pipeline_lock = threading.Lock()
OUTPUT_DIRS = {"static": config.OUT_STATIC, "animations": config.OUT_ANIM, "tables": config.OUT_TABLES}


def create_app(test_config=None):
    app = Flask(__name__, instance_path=str(config.INSTANCE_DIR))
    app.config.update(
        SECRET_KEY=config.get_secret_key(),
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{config.INSTANCE_DIR / 'app.db'}",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        WTF_CSRF_TIME_LIMIT=3600,
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "login"
    login_manager.login_message = "Please sign in to access the research dashboard."
    login_manager.login_message_category = "warning"

    with app.app_context():
        db.create_all()  # creates an EMPTY account database on first run

    @app.template_filter("num")
    def num(v, digits=2):
        return "—" if v is None else f"{v:,.{digits}f}"

    @app.context_processor
    def inject():
        return {"T": config.TOPIC, "VARS": {v["key"]: v for v in config.TOPIC["variables"]}}

    @app.after_request
    def no_store(resp):
        if request.endpoint and request.endpoint != "static":
            resp.headers["Cache-Control"] = "no-store"  # prevents back-button access after sign-out
        return resp

    def safe_next(target):
        if not target:
            return None
        p = urlparse(target)
        return target if not p.netloc and not p.scheme and target.startswith("/") else None

    # ------------------------------------------------------------------ public pages
    @app.route("/")
    def home():
        return render_template("home.html")

    @app.route("/about")
    def about():
        return render_template("about.html")

    # ------------------------------------------------------------------ authentication
    @app.route("/register", methods=["GET", "POST"])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        form = RegistrationForm()
        if form.validate_on_submit():
            user = User(email=form.email.data.strip().lower())
            user.set_password(form.password.data)
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("An account with this email already exists.", "danger")
                return render_template("register.html", form=form)
            flash("Account created successfully. You can now sign in.", "success")
            return redirect(url_for("login"))
        if request.method == "POST":
            flash("Registration failed. Please correct the highlighted fields.", "danger")
        return render_template("register.html", form=form)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))
        form = LoginForm()
        if form.validate_on_submit():
            user = User.query.filter_by(email=form.email.data.strip().lower()).first()
            if user and user.check_password(form.password.data):
                login_user(user)
                return redirect(safe_next(request.args.get("next")) or url_for("dashboard"))
            flash("Incorrect email or password.", "danger")
        elif request.method == "POST":
            flash("Please correct the highlighted fields.", "danger")
        return render_template("login.html", form=form)

    @app.route("/logout", methods=["POST"])  # POST + CSRF token: logout changes state
    @login_required
    def logout():
        logout_user()
        return redirect(url_for("signed_out"))

    @app.route("/signed-out")
    def signed_out():
        if current_user.is_authenticated:  # confirmation only after the session has ended
            return redirect(url_for("dashboard"))
        return render_template("signed_out.html")

    @login_manager.unauthorized_handler
    def unauthorized():
        flash(login_manager.login_message, "warning")
        return redirect(url_for("login", next=request.full_path.rstrip("?")))

    # ------------------------------------------------------------------ protected research views
    @app.route("/dashboard")
    @login_required
    def dashboard():
        return render_template("dashboard.html", R=load_results())

    @app.route("/dashboard/run", methods=["POST"])
    @login_required
    def run_analysis():
        if not _pipeline_lock.acquire(blocking=False):
            flash("An analysis is already running. Please wait.", "warning")
            return redirect(url_for("dashboard"))
        try:
            r = run_pipeline()
            flash(f"Analysis complete: {r['meta']['n_analyzed']:,} observations analysed in "
                  f"{r['meta']['runtime_seconds']} s.", "success")
        except PipelineError as exc:
            flash(f"Analysis could not run: {exc}", "danger")
        except Exception:  # unexpected: log details, show a readable message
            log.exception("Unexpected pipeline failure")
            flash("Unexpected error while processing the data. See the server log for details.", "danger")
        finally:
            _pipeline_lock.release()
        return redirect(url_for("dashboard"))

    @app.route("/data")
    @login_required
    def data_view():
        R, preview, err = load_results(), None, None
        if R:
            try:
                df = pd.read_csv(config.CLEANED_FILE, nrows=25)
                preview = df.to_html(classes="data-table", index=False, border=0)
            except (OSError, pd.errors.ParserError):
                err = "Cleaned data file is missing. Run the analysis again."
        return render_template("data.html", R=R, preview=preview, err=err)

    @app.route("/outputs/<kind>/<path:filename>")
    @login_required
    def outputs(kind, filename):
        folder = OUTPUT_DIRS.get(kind)
        if folder is None or filename.startswith("."):
            abort(404)
        return send_from_directory(folder, filename, as_attachment=request.args.get("download") == "1")

    @app.route("/outputs/cleaned_data.csv")
    @login_required
    def cleaned_csv():
        return send_from_directory(config.CLEANED_FILE.parent, config.CLEANED_FILE.name, as_attachment=True)

    # ------------------------------------------------------------------ error handling
    @app.errorhandler(CSRFError)
    def csrf_error(e):
        flash("Your session or form expired. Please try again.", "warning")
        return redirect(url_for("login"))

    @app.errorhandler(404)
    def not_found(e):
        return render_template("error.html", code=404, message="Page not found."), 404

    @app.errorhandler(500)
    def server_error(e):
        return render_template("error.html", code=500, message="Something went wrong on our side."), 500

    @app.cli.command("init-db")
    def init_db():
        """Create the (empty) account database."""
        db.create_all()
        print("Database initialised.")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=False)
