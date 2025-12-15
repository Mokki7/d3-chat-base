from pydantic import BaseModel, EmailStr
from typing import Optional, List

class RoleCreateIn(BaseModel):
    name: str
    collection_name: str
    description: Optional[str] = ""

class RoleUpdateIn(BaseModel):
    name: Optional[str] = None
    collection_name: Optional[str] = None
    description: Optional[str] = None

class RoleOut(BaseModel):
    id: str
    name: str
    collection_name: str
    description: str

class AdminUserCreateIn(BaseModel):
    email: EmailStr
    password: str
    full_name: Optional[str] = ""
    role_id: Optional[str] = None

class AdminUserUpdateIn(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    is_active: Optional[bool] = None
    role_id: Optional[str] = None

class AdminUserOut(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    is_active: bool
    role_id: Optional[str]
    role: Optional[str]

class AdminUserPageOut(BaseModel):
    total: int
    limit: int
    offset: int
    items: List[AdminUserOut]