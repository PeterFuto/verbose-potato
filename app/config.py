import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL: str = os.environ["DATABASE_URL"]
NEWSAPI_KEY: str = os.environ["NEWSAPI_KEY"]
SENDGRID_API_KEY: str = os.environ["SENDGRID_API_KEY"]
EMAIL_FROM: str = os.environ["EMAIL_FROM"]
SECRET_KEY: str = os.environ["SECRET_KEY"]
ADMIN_EMAIL: str = os.environ["ADMIN_EMAIL"]
POLL_INTERVAL_SECONDS: int = int(os.getenv("POLL_INTERVAL_SECONDS", "300"))
