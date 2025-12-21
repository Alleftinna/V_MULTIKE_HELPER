from datetime import datetime
from pydantic import BaseModel, Field


class ProductDataInsert(BaseModel):
    email: str | None = None
    child_name: str | None = None
    male: str = None
    age: str | None
    BirthData: str | None = None
    type_hair: str = None
    color_hair: str = None
    status: str = "111"
    error: str | None = None
    num_series: int = None
    phone: str | None = None
    date: datetime | None = datetime.now()
    finish_date: datetime | None
    url_to_photo: str | None = None
    photo_id_avatar: str | None = None
    url_to_audio: str | None = None
    url_to_video: str | None = None
    ownerMail: str | None = None
    promo: str | None = None
    gift: str | None = None
    oldId: str | None = None


class ProductDataGet(BaseModel):
    id: int
    email: str | None
    child_name: str | None
    male: str
    age: str | None
    BirthData: str | None
    type_hair: str
    color_hair: str
    status: str
    error: str | None
    num_series: int
    phone: str | None
    date: datetime | None
    finish_date: datetime | None
    url_to_photo: str | None
    photo_id_avatar: str | None
    url_to_audio: str | None
    url_to_video: str | None
    ownerMail: str | None
    promo: str | None
    gift: str | None
    oldId: str | None
