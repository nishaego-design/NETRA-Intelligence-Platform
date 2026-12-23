
import os
import secrets


class Config:

    # Flask secret key
    SECRET_KEY = os.environ.get("NETRA_SECRET_KEY")

    # Local development fallback
    if not SECRET_KEY:
        if os.environ.get("NETRA_ENV") == "production":
            raise RuntimeError(
                "NETRA_SECRET_KEY must be set in production."
            )

        SECRET_KEY = secrets.token_hex(32)

    # Maximum upload size: 5 MB
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024

    # Session cookie security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # HTTPS cookie protection in production
    SESSION_COOKIE_SECURE = (
        os.environ.get("NETRA_ENV") == "production"
    )
