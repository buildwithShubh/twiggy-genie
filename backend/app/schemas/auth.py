from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from backend.app.services import safety


class ProfileFields(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=1, max_length=120)
    address: str = Field(default="", max_length=500)
    city: str = Field(default="Bengaluru", min_length=1, max_length=60)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    diet: str = "nonveg"
    allergens: list[str] = Field(default_factory=list, max_length=20)
    default_budget: int | None = Field(default=None, gt=0, le=100_000)

    @field_validator("diet")
    @classmethod
    def _diet(cls, value: str) -> str:
        return safety.normalize_diet(value)

    @field_validator("allergens")
    @classmethod
    def _allergens(cls, value: list[str]) -> list[str]:
        return safety.normalize_allergens(value)


class RegisterIn(ProfileFields):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ProfileOut(ProfileFields):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str


class TokenOut(BaseModel):
    token: str
    user: ProfileOut


class EvalProfileIn(BaseModel):
    diet: str = "nonveg"
    jain: bool = False
    allergens: list[str] = Field(default_factory=list, max_length=20)
    city: str = Field(default="Bengaluru", min_length=1, max_length=60)
    budget: int | None = Field(default=None, gt=0, le=100_000)


class EvalTokenOut(BaseModel):
    token: str
