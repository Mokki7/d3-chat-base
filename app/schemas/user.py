from pydantic import BaseModel, EmailStr, Field

class MeOut(BaseModel):
    id: str
    email: str
    full_name: str
    role_id: str | None = None
    role: str | None = None

class UserUpdateIn(BaseModel):
    email: EmailStr | None = None
    full_name: str | None = Field(default=None, max_length=200)

class PasswordChangeIn(BaseModel):
    old_password: str
    new_password: str
