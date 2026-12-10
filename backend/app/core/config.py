from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Safe by default: local work sets APP_ENV=development. Anything else (a typo like "prod") refuses to start.
    app_env: Literal["development", "production"] = "production"
    site_url: str = "http://localhost:4321"
    database_url: str = "postgresql+psycopg://meatproxy:meatproxy@localhost:5432/meatproxy"
    session_secret: str = "dev-only-session-secret-change-me"  # noqa: S105 - rejected in production
    csrf_secret: str = "dev-only-csrf-secret-change-me"  # noqa: S105 - rejected in production
    session_days: int = 30  # renewed while in use
    session_max_days: int = 90  # absolute: a session (or a stolen cookie) ends this long after login, used or not
    # Bearer token for /api/v1/metrics. Empty: the endpoint is 404 in production and open in development.
    metrics_token: str = ""
    # Breached-password lookup (api.pwnedpasswords.com) at sign-up, reset and password change. Turn off for installs
    # without internet access; when on and unreachable, passwords are allowed (counted in /api/v1/metrics).
    pwned_check: bool = True
    # Connections per backend process, plus as many again in bursts. Postgres max_connections must cover
    # 2 x this x every backend process, plus about 10 for jobs and migrations (docs/README.md).
    db_pool_size: int = 5

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "MeatProxy <noreply@meatproxy.space>"
    smtp_starttls: bool = True

    # Registration, guestbook and link rules are runtime settings (admin page / catalog.DEFAULT_SETTINGS), not env vars.

    @property
    def is_prod(self) -> bool:
        # An https site is production even if APP_ENV says development.
        return self.app_env == "production" or self.secure_cookies

    @property
    def secure_cookies(self) -> bool:
        return self.site_url.startswith("https://")

    @model_validator(mode="after")
    def _fail_safe_in_production(self) -> "Settings":
        if self.is_prod:
            for name in ("session_secret", "csrf_secret"):
                value = getattr(self, name)
                # Few distinct characters ("aaaa…", "abab…") means it was typed, not generated.
                if value.startswith("dev-only") or len(value) < 32 or len(set(value)) < 8:
                    raise ValueError(
                        f"{name.upper()} must be set to a random value of 32+ chars in production"
                        " (for local work, set APP_ENV=development)"
                    )
            if not self.smtp_host:
                raise ValueError("SMTP_HOST must be set in production: without it nobody can verify or reset")
            if not self.secure_cookies:
                raise ValueError("SITE_URL must start with https:// in production (session cookies need Secure)")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
