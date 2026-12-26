"""Create the first administrator from ADMIN_EMAIL / ADMIN_PASSWORD. No credential is ever in code or logs."""
import logging
import uuid

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import select

from backend.app.auth.security import hash_password
from backend.app.config import get_settings
from backend.app.database.session import session_scope
from backend.app.models import User

log = logging.getLogger("twiggy.bootstrap")
MIN_PASSWORD = 12


def ensure_admin() -> None:
    """Idempotent. Creates the admin only if that email is free: an existing customer is never promoted,
    and an existing admin's password is never overwritten by the environment."""
    settings = get_settings()
    email = settings.admin_email.strip().lower()
    if not email and not settings.admin_password:
        log.info("No ADMIN_EMAIL/ADMIN_PASSWORD set: no administrator was created.")
        return
    if not email or len(settings.admin_password) < MIN_PASSWORD:
        log.error("ADMIN_EMAIL is empty or ADMIN_PASSWORD is shorter than %d characters: administrator not created.",
                  MIN_PASSWORD)
        return
    try:
        email = validate_email(email, check_deliverability=False).normalized
    except EmailNotValidError as exc:
        log.error("ADMIN_EMAIL is not a valid email address (%s): administrator not created.", exc)
        return
    with session_scope() as db:
        existing = db.scalar(select(User).where(User.email == email))
        if existing:
            if existing.role != "admin":
                log.error("ADMIN_EMAIL belongs to a customer account; refusing to promote it. Use another email.")
            return
        db.add(User(id=str(uuid.uuid4()), email=email, password_hash=hash_password(settings.admin_password),
                    full_name="Administrator", role="admin", city="Bengaluru", address="", diet="nonveg",
                    allergens=[]))
        log.info("Administrator account created for %s.", email)
