import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.constants import CITY_COORDINATES
from app.core.security import create_access_token, hash_password, verify_password
from app.database.base import get_db
from app.models.user import Address, User, UserProfile
from app.schemas.auth import (
    AddressCreateRequest,
    AddressResponse,
    EvalTokenRequest,
    EvalTokenResponse,
    ProfileResponse,
    ProfileUpdateRequest,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
)

router = APIRouter(prefix="/api", tags=["auth"])


def _build_profile_response(db: Session, user: User) -> ProfileResponse:
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    addresses = db.scalars(select(Address).where(Address.user_id == user.id)).all()
    return ProfileResponse(
        user_id=user.id,
        email=user.email,
        full_name=profile.full_name if profile else "",
        diet=profile.diet if profile else "veg",
        allergens=profile.allergens if profile else [],
        default_budget=float(profile.default_budget) if profile else 500.0,
        preferred_city=profile.preferred_city if profile else "Bengaluru",
        addresses=[AddressResponse.model_validate(a) for a in addresses],
    )


@router.post("/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(req: UserRegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    existing = db.scalar(select(User).where(User.email == req.email.lower()))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")

    user = User(
        email=req.email.lower(),
        password_hash=hash_password(req.password),
        is_eval_user=False,
    )
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        full_name=req.full_name,
        diet=req.diet,
        allergens=req.allergens,
        default_budget=req.default_budget,
        preferred_city=req.preferred_city,
    )
    db.add(profile)

    lat, lng = CITY_COORDINATES.get(req.preferred_city, CITY_COORDINATES["Bengaluru"])
    db.add(
        Address(
            user_id=user.id,
            label="Home",
            line1=f"{req.preferred_city} Central",
            city=req.preferred_city,
            pincode="560001",
            latitude=lat,
            longitude=lng,
            is_default=True,
        )
    )
    db.commit()

    token = create_access_token(subject=user.id, extra_claims={"email": user.email})
    return TokenResponse(access_token=token)


@router.post("/auth/login", response_model=TokenResponse)
def login(req: UserLoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == req.email.lower()))
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    token = create_access_token(subject=user.id, extra_claims={"email": user.email})
    return TokenResponse(access_token=token)


@router.get("/profile", response_model=ProfileResponse)
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    return _build_profile_response(db, current_user)


@router.put("/profile", response_model=ProfileResponse)
def update_profile(
    req: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == current_user.id))
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)

    if req.full_name is not None:
        profile.full_name = req.full_name
    if req.diet is not None:
        profile.diet = req.diet
    if req.allergens is not None:
        profile.allergens = req.allergens
    if req.default_budget is not None:
        profile.default_budget = req.default_budget
    if req.preferred_city is not None:
        profile.preferred_city = req.preferred_city

    db.commit()
    return _build_profile_response(db, current_user)


@router.post("/profile/addresses", response_model=AddressResponse, status_code=status.HTTP_201_CREATED)
def add_address(
    req: AddressCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AddressResponse:
    if req.is_default:
        existing_addrs = db.scalars(select(Address).where(Address.user_id == current_user.id)).all()
        for a in existing_addrs:
            a.is_default = False

    default_lat, default_lng = CITY_COORDINATES.get(req.city, CITY_COORDINATES["Bengaluru"])
    addr = Address(
        user_id=current_user.id,
        label=req.label,
        line1=req.line1,
        city=req.city,
        pincode=req.pincode,
        latitude=req.latitude if req.latitude is not None else default_lat,
        longitude=req.longitude if req.longitude is not None else default_lng,
        is_default=req.is_default,
    )
    db.add(addr)
    db.commit()
    db.refresh(addr)
    return AddressResponse.model_validate(addr)


@router.post("/eval/token", response_model=EvalTokenResponse, status_code=status.HTTP_201_CREATED)
def create_eval_token(req: EvalTokenRequest, db: Session = Depends(get_db)) -> EvalTokenResponse:
    eval_uid = str(uuid.uuid4())
    email = f"eval-{eval_uid[:12]}@eval.twiggy.local"
    user = User(
        id=eval_uid,
        email=email,
        password_hash=hash_password(secrets.token_urlsafe(24)),
        is_eval_user=True,
    )
    db.add(user)
    db.flush()

    db.add(
        UserProfile(
            user_id=user.id,
            full_name="Eval User",
            diet=req.diet,
            allergens=req.allergens,
            default_budget=req.budget,
            preferred_city=req.city,
        )
    )

    lat, lng = CITY_COORDINATES.get(req.city, CITY_COORDINATES["Bengaluru"])
    db.add(
        Address(
            user_id=user.id,
            label="Eval Address",
            line1=f"{req.city} Eval Hub",
            city=req.city,
            pincode="560001",
            latitude=lat,
            longitude=lng,
            is_default=True,
        )
    )
    db.commit()

    token = create_access_token(
        subject=user.id,
        extra_claims={"email": user.email, "is_eval": True},
    )
    return EvalTokenResponse(token=token)
