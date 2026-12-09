"""Authentication endpoints — bootstrap, invite-only registration, login, me."""

import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import get_current_user, get_db
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import AsyncSession
from app.models.client import Client
from app.models.invite_token import InviteToken
from app.models.user import User
from app.repositories.client import ClientRepository
from app.repositories.invite_token import InviteTokenRepository
from app.repositories.user import UserRepository
from app.schemas.auth import (
    BootstrapCreate,
    InviteCreate,
    InviteTokenOut,
    Token,
    UserLogin,
    UserOut,
    UserRegister,
)

router = APIRouter()


# --- Bootstrap: create the first client and its first admin (no auth) ---


@router.post(
    "/bootstrap", response_model=UserOut, status_code=status.HTTP_201_CREATED
)
async def bootstrap(bootstrap_in: BootstrapCreate, db: AsyncSession = Depends(get_db)):
    """Create the first client and its first admin.

    Only works when no clients exist yet — guards against bootstrapping twice.
    """
    from sqlalchemy import select as _select

    result = await db.execute(_select(Client).limit(1))
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bootstrap already performed — a client already exists",
        )

    client = Client(name=bootstrap_in.client_name, slug=bootstrap_in.client_slug)
    db.add(client)
    await db.flush()

    user = User(
        id=uuid.uuid4(),
        client_id=client.id,
        email=bootstrap_in.admin_email.lower(),
        password_hash=hash_password(bootstrap_in.admin_password),
        role="admin",
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return UserOut.model_validate(user)


# --- Invite creation (admin only, scoped to caller's client) ---


@router.post(
    "/invites", response_model=InviteTokenOut, status_code=status.HTTP_201_CREATED
)
async def create_invite(
    invite_in: InviteCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a single-use invite token for a user in the caller's client.

    Only users with the "admin" role may create invites. The raw token is
    returned once; store it securely. It can only be used by the invited email
    and expires after `expires_in_hours`.
    """
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can create invite tokens",
        )
    repo = InviteTokenRepository(db, client_id=current_user.client_id)
    invite = await repo.create_invite(
        email=invite_in.email,
        created_by_user_id=current_user.id,
        expires_in_hours=invite_in.expires_in_hours,
    )
    data = InviteTokenOut.model_validate(invite).model_dump()
    data["raw_token"] = getattr(invite, "raw_token", None)
    return InviteTokenOut(**data)


# --- Invite-only registration ---


@router.post(
    "/register", response_model=UserOut, status_code=status.HTTP_201_CREATED
)
async def register(user_in: UserRegister, db: AsyncSession = Depends(get_db)):
    """Register using a single-use invite token.

    The invite must be unused, unexpired, bound to this email, and bound to a
    client. The user is created in the invite's client only.
    """
    from sqlalchemy import select as _select

    # Find an invite matching this email (across all clients — token is unguessable).
    result = await db.execute(_select(InviteToken).where(InviteToken.email == user_in.email.lower()))
    invites = result.scalars().all()

    matched_invite: InviteToken | None = None
    for invite in invites:
        if invite.is_valid() and InviteToken.verify_token(user_in.token, invite.token_hash):
            matched_invite = invite
            break

    if matched_invite is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invite token is missing, expired, already used, or bound to another email",
        )

    # Double-check the invite's client exists and is active.
    client_result = await db.execute(_select(Client).where(Client.id == matched_invite.client_id))
    client = client_result.scalar_one_or_none()
    if not client or not client.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invite is bound to an inactive or missing client",
        )

    # Ensure the email is not already registered in this client.
    user_repo = UserRepository(db, client_id=matched_invite.client_id)
    existing = await user_repo.get_by_email(user_in.email)
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    # Mark the invite used (single-use).
    invite_repo = InviteTokenRepository(db, client_id=matched_invite.client_id)
    await invite_repo.mark_used(matched_invite)

    user = User(
        id=uuid.uuid4(),
        client_id=matched_invite.client_id,
        email=user_in.email.lower(),
        password_hash=hash_password(user_in.password),
        role="auditor",
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return UserOut.model_validate(user)


@router.post("/token", response_model=Token)
async def login(form_data: UserLogin, db: AsyncSession = Depends(get_db)):
    repo = UserRepository(db)
    user = await repo.get_by_email(form_data.email)
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    access_token = create_access_token(data={"sub": str(user.id)})
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me", response_model=UserOut)
async def read_me(current_user=Depends(get_current_user)):
    return UserOut.model_validate(current_user)
