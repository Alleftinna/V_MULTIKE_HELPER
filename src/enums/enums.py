from enum import Enum


class FileType(Enum):
    """Типы файлов."""

    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    DOCUMENT = "document"
    OTHER = "other"


class ScreenType(Enum):
    """Типы экранов в боте."""

    INFO = "info"  # информационный экран для навигации
    QUESTION = "question"  # экран с вопросом к пользователю
    PRODUCT = "product"  # экран выбора продукта


class ButtonActionType(Enum):
    """Тип действия кнопки на экране."""

    NAVIGATE = "navigate"  # перейти на другой экран
    OPEN_PRODUCT = "open_product"  # открыть продукт/показать превью
    OPEN_URL = "open_url"  # открыть внешнюю ссылку


class UserRole(Enum):
    """Роли пользователей."""

    USER = "user"
    ADMIN = "admin"


class PaymentMethod(Enum):
    """Методы оплаты."""

    PROMOCODE = "promocode"
    CARD = "card"
    FREE = "free"
    OTHER = "other"


class OrderStatus(Enum):
    """Статусы заказа."""

    NEW = "new"
    PENDING_PAYMENT = "pending_payment"
    PAID = "paid"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELED = "canceled"


class Currency(Enum):
    """Валюты для оплаты."""

    RUB = "RUB"
    USD = "USD"
    EUR = "EUR"


class BroadcastDeliveryStatus(Enum):
    """Статусы доставки сообщения рассылки пользователю."""

    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"
    SKIPPED = "skipped"
