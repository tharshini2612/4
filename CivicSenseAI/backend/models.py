from pydantic import BaseModel, EmailStr, Field
from typing import Optional


class OTPRequestIn(BaseModel):
    email: EmailStr


class OTPVerifyIn(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=4, max_length=8)


class OTPVerifyOut(BaseModel):
    verified: bool
    verify_token: Optional[str] = None
    message: str


class AdminLoginIn(BaseModel):
    user_id: str
    password: str


class AdminUpdateIn(BaseModel):
    status: Optional[str] = None
    remarks: Optional[str] = None
    department: Optional[str] = None
    priority: Optional[str] = None


class UpvoteIn(BaseModel):
    device_id: str
