from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class User(BaseModel):
    user_id: str
    email: str
    name: str = ""
    picture: Optional[str] = None
    is_demo: bool = False


class SessionIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=500)


class DetailsIn(BaseModel):
    owner_name: Optional[str] = Field(None, max_length=100)
    business_name: Optional[str] = Field(None, max_length=120)
    cell_phone: Optional[str] = Field(None, max_length=40)
    website: Optional[str] = Field(None, max_length=300)
    final: bool = False


class VoiceIn(BaseModel):
    voice_preset_id: str = Field(max_length=50)
    assistant_name: str = Field(max_length=30)


class ProgressIn(BaseModel):
    step: int = Field(ge=1, le=5)
    customers_skipped: Optional[bool] = None


class CheckoutIn(BaseModel):
    model_config = ConfigDict(extra="ignore")
    plan_id: str = Field(max_length=50)
    origin_url: str = Field(max_length=300)
