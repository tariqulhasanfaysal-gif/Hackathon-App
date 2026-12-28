import os
from flask import Flask

from controllers import register_controllers
from controllers.common import ROLES, get_csrf_token

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")


@app.context_processor
def inject_globals():
    return {
        "roles": ROLES,
        "csrf_token": get_csrf_token,
        "db_mode": "MySQL (hackathon_db)",
    }


register_controllers(app)


if __name__ == "__main__":
    app.run(debug=True, port=5001)
