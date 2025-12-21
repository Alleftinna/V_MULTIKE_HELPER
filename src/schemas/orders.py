from pydantic import BaseModel, Field

from src.enums.enums import Currency, OrderStatus, PaymentMethod


class OrderCreate(BaseModel):
    user_id: int
    product_id: int | None = None
    promocode_id: int | None = None
    result_file_id: int | None = None
    cropped_image_file_id: int | None = None
    payment_method: PaymentMethod = PaymentMethod.OTHER
    amount: float = 0
    currency: Currency = Currency.RUB
    payment_external_id: str | None = Field(default=None, max_length=255)


class OrderUpdate(BaseModel):
    product_id: int | None = None
    promocode_id: int | None = None
    result_file_id: int | None = None
    cropped_image_file_id: int | None = None
    payment_method: PaymentMethod | None = None
    status: OrderStatus | None = None
    amount: float | None = None
    currency: Currency | None = None
    payment_external_id: str | None = Field(default=None, max_length=255)


class OrderOut(BaseModel):
    id: int
    user_id: int
    product_id: int | None
    promocode_id: int | None
    result_file_id: int | None
    cropped_image_file_id: int | None
    payment_method: PaymentMethod
    status: OrderStatus
    amount: float
    currency: Currency
    payment_external_id: str | None
    external_order_id: int | None

    class Config:
        from_attributes = True
