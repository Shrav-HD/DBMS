import os
from backend import create_app

app = create_app()

if __name__ == "__main__":
    # Debug mode comes from .env (FLASK_DEBUG=1 to turn it on). Default is off.
    debug_mode = os.getenv("FLASK_DEBUG", "0").lower() in ("1", "true", "yes")
    app.run(debug=debug_mode)
