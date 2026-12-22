from typing import Literal
from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.constants import SUPPORTED_DIETS, normalize_allergens

DietType = Literal["veg", "nonveg", "jain", "eggetarian"]


class UserRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(default="", max_length=150)
    diet: DietType = "veg"
    allergens: list[str] = Field(default_factory=list)
    default_budget: float = Field(default=500.0, gt=0, le=50000)
    preferred_city: str = Field(default="Bengaluru", min_length=1, max_length=100)

    @field_validator("allergens", mode="before")
    @classmethod
    def _norm_allergens(cls, v: list[str] | None) -> list[str]:
        return normalize_allergens(v)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, max_length=150)
    diet: DietType | None = None
    allergens: list[str] | None = None
    default_budget: float | None = Field(default=None, gt=0, le=50000)
    preferred_city: str | None = Field(default=None, min_length=1, max_length=100)

    @field_validator("allergens", mode="before")
    @classmethod
    def _norm_allergens(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        return normalize_allergens(v)


class AddressCreateRequest(BaseModel):
    label: str = Field(default="Home", max_length=50)
    line1: str = Field(min_length=2, max_length=255)
    city: str = Field(min_length=2, max_length=100)
    pincode: str = Field(default="560001", max_length=20)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    is_default: bool = True


class AddressResponse(BaseModel):
    id: str
    label: str
    line1: str
    city: str
    pincode: str
    latitude: float
    longitude: float
    is_default: bool

    model_config = {"from_attributes": True}


class ProfileResponse(BaseModel):
    user_id: str
    email: str
    full_name: str
    diet: str
    allergens: list[str]
    default_budget: float
    preferred_city: str
    addresses: list[AddressResponse] = Field(default_factory=list)


class EvalTokenRequest(BaseModel):
    diet: str = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(default="Bengaluru", min_length=1, max_length=100)
    budget: float = Field(default=500.0, gt=0, le=50000)

    @field_validator("diet")
    @classmethod
    def _check_diet(cls, v: str) -> str:
        val = v.strip().lower()
        if val not in SUPPORTED_DIETS:
            raise ValueError(f"Unsupported diet '{v}'. Must be one of: {sorted(SUPPORTED_DIETS)}")
        return val

    @field_validator("allergens", mode="before")
    @classmethod
    def _norm_allergens(cls, v: list[str] | None) -> list[str]:
        return normalize_allergens(v)


class EvalTokenResponse(BaseModel):
    token: str
