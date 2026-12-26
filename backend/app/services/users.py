import secrets
import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.auth.security import hash_password, verify_password
from backend.app.models import User
from backend.app.schemas.auth import EvalProfileIn, ProfileFields, RegisterIn
from backend.app.services import geo, safety
from backend.app.services.errors import DomainError

# Verified against when the email is unknown, so both failures take similar time.
_DUMMY_HASH = hash_password("not-a-real-password")


def register(db: Session, data: RegisterIn) -> User:
    email = data.email.lower()
    if db.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise DomainError("EMAIL_TAKEN", "An account with this email already exists.")
    fields = data.model_dump(exclude={"email", "password"})
    user = User(id=str(uuid.uuid4()), email=email, password_hash=hash_password(data.password), **fields)
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        raise DomainError("EMAIL_TAKEN", "An account with this email already exists.") from exc
    return user


def login(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if not verify_password(user.password_hash if user else _DUMMY_HASH, password) or not user:
        raise DomainError("UNAUTHENTICATED", "Wrong email or password.")
    if user.role != "customer":  # administrators sign in on their own page; same message so roles are not revealed
        raise DomainError("UNAUTHENTICATED", "Wrong email or password.")
    if not user.is_active:
        raise DomainError("UNAUTHENTICATED", "This account has been disabled. Contact support.")
    return user


def admin_login(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if not verify_password(user.password_hash if user else _DUMMY_HASH, password) or not user or user.role != "admin" or not user.is_active:
        raise DomainError("UNAUTHENTICATED", "Wrong email or password.")
    return user


def update_profile(db: Session, user: User, data: ProfileFields) -> User:
    values = data.model_dump()
    if geo.city_key(values["city"]) != geo.city_key(user.city) and (values["lat"], values["lng"]) == (user.lat, user.lng):
        values["lat"] = values["lng"] = None  # coordinates belonged to the old city; delivery estimates use the new city centre
    for key, value in values.items():
        setattr(user, key, value)
    db.flush()
    return user


def create_eval_user(db: Session, profile: EvalProfileIn) -> User:
    try:
        diet = safety.normalize_diet(profile.diet, profile.jain)
    except ValueError as exc:
        raise DomainError("INVALID_INPUT", str(exc)) from exc
    ident = str(uuid.uuid4())
    user = User(id=ident, email=f"eval-{ident}@eval.invalid", password_hash=hash_password(secrets.token_urlsafe(24)),
                full_name="Eval User", address=f"Evaluation address, {profile.city}", city=profile.city,
                diet=diet, allergens=safety.normalize_allergens(profile.allergens), default_budget=profile.budget)
    db.add(user)
    db.flush()
    return user
