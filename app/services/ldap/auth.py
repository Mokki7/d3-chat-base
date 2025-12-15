import anyio
from sqlalchemy import select
from app.models.user import User
from .client import search_user, bind_check
from .mappers import entry_to_dict
from .exceptions import LdapNotFound, LdapBindError
from app.repositories.roles import get_default_role_id

def auth_sync(email, password):
    entry = search_user(email)
    if not entry:
        raise LdapNotFound("User not found in LDAP")

    attrs = entry_to_dict(entry)

    if bind_check(attrs.get("email") or email, password):
        return attrs

    dn = attrs.get("dn")
    if dn and bind_check(dn, password):
        return attrs
    raise LdapBindError("Invalid credentials")

async def ldap_auth(email: str, password: str):
    return await anyio.to_thread.run_sync(auth_sync, email, password)

async def upsert_user_from_ldap(session, attrs):
    email = attrs.get("email")
    if not email:
        return None

    res = await session.execute(select(User).where(User.email == email))
    user = res.scalars().first()

    full_name = attrs.get("display_name") or " ".join(
        [x for x in [attrs.get("first_name"), attrs.get("last_name")] if x]
    )

    if user is None:
        default_role_id = await get_default_role_id(session)
        user = User(email=email, full_name=full_name or "", is_active=True, auth_provider="ldap", hashed_password=None, role_id=default_role_id)
        session.add(user)
    else:
        if user.auth_provider != "ldap":
            user.auth_provider = "ldap"
        if full_name:
            user.full_name = full_name

    await session.commit()
    await session.refresh(user)
    return user
