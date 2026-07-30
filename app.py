"""
Outflow Decoder v2 – Flask application with enterprise diagnostics.
"""

from __future__ import annotations

import logging
import os
import sys
import uuid
from datetime import timedelta
from pathlib import Path

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

ENGINE_DIR = Path(__file__).resolve().parent / "engine"
sys.path.insert(0, str(ENGINE_DIR))

from engine import decode_outflow  # noqa: E402
from validator import ValidationError  # noqa: E402

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-me")
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=30)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024
app.config["UPLOAD_FOLDER"] = Path(__file__).resolve().parent / "uploads"
app.config["OUTPUT_FOLDER"] = Path(__file__).resolve().parent / "outputs"
app.config["UPLOAD_FOLDER"].mkdir(parents=True, exist_ok=True)
app.config["OUTPUT_FOLDER"].mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("outflow_decoder")

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to access the Outflow Decoder."
login_manager.login_message_category = "warning"


class User(UserMixin):
    def __init__(self, user_id: str):
        self.id = user_id


@login_manager.user_loader
def load_user(user_id: str):
    if user_id == os.environ.get("APP_USERNAME", ""):
        return User(user_id)
    return None


def _password_hash() -> str:
    if not hasattr(_password_hash, "_h"):
        _password_hash._h = generate_password_hash(os.environ.get("APP_PASSWORD", ""))
    return _password_hash._h


def safe_delete(path: Path) -> None:
    try:
        if path and path.exists() and path.is_file():
            path.unlink()
    except OSError as exc:
        logger.warning("Could not delete %s: %s", path, exc)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    error = None
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        if username == os.environ.get("APP_USERNAME", "") and check_password_hash(_password_hash(), password):
            login_user(User(username), remember=False)
            session.permanent = True
            logger.info("Login OK: %s", username)
            return redirect(url_for("dashboard"))
        error = "Invalid User ID or Password."
        logger.warning("Failed login: %s", username)
    return render_template("login.html", error=error)


@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", username=current_user.id)


@app.route("/decode", methods=["POST"])
@login_required
def decode():
    """
    Process workbook and return either:
      - Excel file (success)
      - JSON with precise error details (failure)
    """
    upload_path: Path | None = None
    output_path: Path | None = None

    try:
        if "workbook" not in request.files:
            return jsonify({
                "success": False,
                "title": "No File Uploaded",
                "message": "No file was received.\n\nPlease choose an Excel workbook and try again.",
                "stage": "Upload",
            }), 400

        file = request.files["workbook"]
        if not file or not file.filename:
            return jsonify({
                "success": False,
                "title": "No File Selected",
                "message": "Please select an Excel workbook (.xlsx or .xls) before clicking START DECODING.",
                "stage": "Upload",
            }), 400

        # Extension check
        from validator import validate_file_extension, validate_file_size
        try:
            validate_file_extension(file.filename)
        except ValidationError as ve:
            return jsonify({"success": False, **ve.to_dict()}), 400

        # Size (werkzeug also enforces MAX_CONTENT_LENGTH)
        file.seek(0, 2)
        size = file.tell()
        file.seek(0)
        try:
            validate_file_size(size)
        except ValidationError as ve:
            return jsonify({"success": False, **ve.to_dict()}), 400

        original = secure_filename(file.filename)
        uid = uuid.uuid4().hex[:12]
        upload_path = app.config["UPLOAD_FOLDER"] / f"{uid}_{original}"
        file.save(upload_path)
        logger.info("Uploaded: %s (%d bytes)", original, size)

        output_path = app.config["OUTPUT_FOLDER"] / f"{uid}_Decoded_Outflow_Report.xlsx"

        # Run full engine
        result = decode_outflow(str(upload_path), str(output_path))

        # Success → send file + attach summary in a custom header (base64 JSON)
        # Frontend will also show the summary from a parallel JSON endpoint pattern.
        # For simplicity we return the file; the UI shows optimistic progress
        # and a success panel.  Summary numbers are returned via a response header.
        import json, base64
        summary_b64 = base64.b64encode(
            json.dumps({
                "summary": result["summary"],
                "warnings": result["warnings"],
                "stages": result["stages"],
            }).encode()
        ).decode()

        def cleanup():
            safe_delete(output_path)

        response = send_file(
            result["report_path"],
            as_attachment=True,
            download_name="Decoded_Outflow_Report.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response.headers["X-Decode-Summary"] = summary_b64
        response.call_on_close(cleanup)

        safe_delete(upload_path)
        upload_path = None
        return response

    except ValidationError as ve:
        logger.warning("Validation failed [%s]: %s", ve.stage, ve.title)
        return jsonify({"success": False, **ve.to_dict()}), 400

    except Exception as exc:
        logger.exception("Unexpected error during decode")
        err_id = f"ERR-{uuid.uuid4().hex[:6].upper()}"
        return jsonify({
            "success": False,
            "title": "Unexpected Processing Error",
            "message": (
                f"An unexpected error occurred while processing the workbook.\n\n"
                f"Stage: Processing Engine\n"
                f"Error ID: {err_id}\n\n"
                "Your workbook has NOT been modified.\n"
                "Please try again. If the problem continues, contact your system administrator "
                f"and quote Error ID {err_id}."
            ),
            "stage": "Processing Engine",
            "error_id": err_id,
        }), 500

    finally:
        if upload_path is not None:
            safe_delete(upload_path)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out successfully.", "info")
    return redirect(url_for("login"))


@app.errorhandler(413)
def too_large(e):
    return jsonify({
        "success": False,
        "title": "File Too Large",
        "message": "The uploaded workbook exceeds the maximum allowed size of 50 MB.",
        "stage": "Upload",
    }), 413


@app.errorhandler(404)
def not_found(e):
    if request.path.startswith("/decode"):
        return jsonify({"success": False, "title": "Not Found", "message": "Endpoint not found.", "stage": "System"}), 404
    return redirect(url_for("login"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("FLASK_DEBUG") == "1")
