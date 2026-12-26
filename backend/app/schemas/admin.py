import re

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from backend.app.services import safety

OPEN_HOURS = re.compile(r"^([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d$")


class AdminLoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class AdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    full_name: str


class AdminTokenOut(BaseModel):
    token: str
    admin: AdminOut


class PasswordChangeIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class OrderStatusIn(BaseModel):
    status: str


class ActiveIn(BaseModel):
    is_active: bool


class RestaurantIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=120)
    city: str = Field(min_length=1, max_length=60)
    cuisine: str = Field(min_length=1, max_length=60)
    description: str = Field(default="", max_length=2000)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    rating: float = Field(default=4.0, ge=0, le=5)
    open_hours: str = "10:00-23:00"
    is_open: bool = True
    price_band: int = Field(default=2, ge=1, le=4)

    @field_validator("open_hours")
    @classmethod
    def _hours(cls, v: str) -> str:
        if not OPEN_HOURS.match(v):
            raise ValueError("open_hours must look like 10:00-23:00")
        return v


class RestaurantPatch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    city: str | None = Field(default=None, min_length=1, max_length=60)
    cuisine: str | None = Field(default=None, min_length=1, max_length=60)
    description: str | None = Field(default=None, max_length=2000)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    rating: float | None = Field(default=None, ge=0, le=5)
    open_hours: str | None = None
    is_open: bool | None = None
    price_band: int | None = Field(default=None, ge=1, le=4)

    @field_validator("open_hours")
    @classmethod
    def _hours(cls, v: str | None) -> str | None:
        if v is not None and not OPEN_HOURS.match(v):
            raise ValueError("open_hours must look like 10:00-23:00")
        return v


def _image(v: str | None) -> str | None:
    v = (v or "").strip()
    if not v:
        return None
    if not (v.startswith("/dishes/") or re.match(r"^https?://[^\s]+$", v)) or len(v) > 300 or ".." in v:
        raise ValueError("image_url must be an http(s) URL or one of the bundled /dishes/ images")
    return v


class DishIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    restaurant_id: str = Field(min_length=1, max_length=10)
    name: str = Field(min_length=1, max_length=160)
    veg_type: str = "veg"
    jain_friendly: bool = False
    spice_level: int = Field(default=1, ge=0, le=5)
    allergens: list[str] | None = Field(default_factory=list, max_length=20)
    price: int = Field(gt=0, le=100_000)
    prep_minutes: int = Field(default=15, ge=1, le=240)
    rating: float = Field(default=4.0, ge=0, le=5)
    is_available: bool = True
    image_url: str | None = None

    @field_validator("veg_type")
    @classmethod
    def _veg(cls, v: str) -> str:
        v = v.lower().replace("-", "").replace("_", "")
        v = {"vegetarian": "veg", "nonvegetarian": "nonveg"}.get(v, v)
        if v not in ("veg", "egg", "nonveg"):
            raise ValueError("veg_type must be veg, egg or nonveg")
        return v

    @field_validator("allergens")
    @classmethod
    def _allergens(cls, v):
        return None if v is None else safety.normalize_allergens(v)

    @field_validator("image_url")
    @classmethod
    def _img(cls, v):
        return _image(v)


class DishPatch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str | None = Field(default=None, min_length=1, max_length=160)
    veg_type: str | None = None
    jain_friendly: bool | None = None
    spice_level: int | None = Field(default=None, ge=0, le=5)
    allergens: list[str] | None = Field(default=None, max_length=20)
    price: int | None = Field(default=None, gt=0, le=100_000)
    prep_minutes: int | None = Field(default=None, ge=1, le=240)
    rating: float | None = Field(default=None, ge=0, le=5)
    is_available: bool | None = None
    image_url: str | None = None

    @field_validator("veg_type")
    @classmethod
    def _veg(cls, v):
        return None if v is None else DishIn._veg(v)

    @field_validator("allergens")
    @classmethod
    def _allergens(cls, v):
        return None if v is None else safety.normalize_allergens(v)

    @field_validator("image_url")
    @classmethod
    def _img(cls, v):
        return _image(v)


class McpTokenIn(BaseModel):
    user_id: str = Field(min_length=1, max_length=36)
    label: str = Field(min_length=1, max_length=60)
    expires_in_days: int | None = Field(default=None, ge=1, le=3650)

    @field_validator("label")
    @classmethod
    def _label(cls, v: str) -> str:
        v = re.sub(r"\s+", " ", v).strip()
        if not v:
            raise ValueError("label required")
        return v


class McpTokenPatch(BaseModel):
    expires_in_days: int = Field(ge=1, le=3650)
