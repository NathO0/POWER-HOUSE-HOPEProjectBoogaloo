import os
from datetime import timedelta

from flask import Flask, jsonify, render_template, request


def create_app():
    app = Flask(__name__)

    # Needed to sign the session cookie. Only the web app needs it, so it is
    # checked here and not in config.py (scripts that just use the database
    # don't have to set it).
    from app.config import SECRET_KEY
    if not SECRET_KEY:
        raise RuntimeError(
            "SECRET_KEY is missing. Add it to your .env file. Make one with: "
            'python -c "import secrets; print(secrets.token_hex(32))"'
        )
    app.config.update(
        SECRET_KEY=SECRET_KEY,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("APP_BASE_URL", "").startswith("https://"),
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    )

    from app.routes.main import main_bp
    app.register_blueprint(main_bp)

    from app.routes.auth import auth_bp
    app.register_blueprint(auth_bp)

    from app.routes.password_reset import reset_bp
    app.register_blueprint(reset_bp)

    from app.routes.users import users_bp
    app.register_blueprint(users_bp)

    from app.routes.rights import rights_bp
    app.register_blueprint(rights_bp)

    from app.routes.modules import modules_bp
    app.register_blueprint(modules_bp)

    from app.routes.customers import customers_bp
    app.register_blueprint(customers_bp)

    from app.routes.products import products_bp
    app.register_blueprint(products_bp)

    from app.routes.prices import prices_bp
    app.register_blueprint(prices_bp)

    from app.routes.hr import hr_bp
    app.register_blueprint(hr_bp)

    from app.routes.sales import sales_bp
    app.register_blueprint(sales_bp)

    from app.routes.reports import reports_bp
    app.register_blueprint(reports_bp)

    from app.routes.auditlog import audit_bp
    app.register_blueprint(audit_bp)

    # Developer commands, such as `flask --app app rights` (see app/cli.py)
    from app.cli import register as register_commands
    register_commands(app)

    # One database connection per request, closed when the request ends (see app/db.py)
    from app.db import close_request_connection
    app.teardown_appcontext(close_request_connection)

    # The menu and the tiles ask this where each module's page is
    from app.navigation import module_url
    app.jinja_env.globals["module_url"] = module_url

    @app.errorhandler(403)
    def forbidden(error):
        # Pages get a friendly screen. API calls get JSON, like every other API answer.
        if request.path.startswith("/api/"):
            return jsonify(ok=False, error="You do not have access to this."), 403
        return render_template("403.html"), 403

    return app
