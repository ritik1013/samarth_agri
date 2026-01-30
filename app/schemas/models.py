from pydantic import BaseModel
from typing import Optional, List

class Token(BaseModel):
    access_token: str
    token_type: str
    role: str
    username: str

class LoginRequest(BaseModel):
    username: str
    password: str

class ZoneValues(BaseModel):
    id: str
    name: str
    client_count: int = 0

class ClientBreakup(BaseModel):
    id: str
    name: str
    balance: float
    status: str # 'high', 'mid', 'low'
