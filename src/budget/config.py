import os


def get_postgres_uri() -> str:
    host = os.environ.get("DB_HOST", "localhost")
    port = os.environ.get("DB_PORT", "5432")
    user = os.environ.get("DB_USER", "budget")
    password = os.environ.get("DB_PASSWORD", "budget")
    name = os.environ.get("DB_NAME", "budget")
    return f"postgresql://{user}:{password}@{host}:{port}/{name}"


def get_redis_url() -> str:
    return os.environ.get("REDIS_URL", "redis://localhost:6379/0")


def get_jwt_secret() -> str:
    return os.environ.get("JWT_SECRET", "change-me-in-production")


def get_jwt_algorithm() -> str:
    return os.environ.get("JWT_ALGORITHM", "HS256")


def get_jwt_expiry_minutes() -> int:
    return int(os.environ.get("JWT_EXPIRY_MINUTES", "60"))


def get_smtp_host() -> str:
    return os.environ.get("SMTP_HOST", "localhost")


def get_smtp_port() -> int:
    return int(os.environ.get("SMTP_PORT", "1025"))


def get_smtp_from() -> str:
    return os.environ.get("SMTP_FROM", "noreply@budgettracker.local")
