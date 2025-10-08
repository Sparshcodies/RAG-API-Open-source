from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime

# ---- Auth / User ----
class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: Optional[str] = None

class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: Optional[str]
    is_active: bool
    created_at: datetime

    class Config:
        from_attribute = True

# ---- Token ----
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    sub: Optional[str] = None

# ---- Documents / Query ----
class DocumentOut(BaseModel):
    id: int
    filename: str
    content_type: Optional[str]
    storage_path: str
    uploaded_at: datetime
    status: str

    class Config:
        from_attribute = True

class QueryRequest(BaseModel):
    query: str
    top_k: Optional[int] = 5

class QueryResponse(BaseModel):
    answer: str
    sources: List[str] = []
