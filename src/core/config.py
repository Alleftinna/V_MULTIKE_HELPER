from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Application settings
    APP_NAME: str
    DEBUG: bool = False
    COMPOSE_PROFILES: str = "DEV"
    HOST_PORT: int = 8081
    ADMIN_API_TOKEN: str = ""

    # S3 settings
    S3_ENDPOINT_URL: str
    S3_BUCKET_NAME: str
    S3_BUCKET_NAME_ADMIN: str = ""
    S3_BUCKET_NAME_USER: str = ""
    S3_ACCESS_KEY: str
    S3_SECRET_KEY: str

    # DB settings
    DB_USER: str
    DB_PASS: str
    DB_NAME: str
    DB_HOST: str = ""  # Имя контейнера базы данных из другого проекта
    DB_PORT: int = 5432
    DATABASE_ECHO: bool

    # Logging settings
    SQL_LOG_LEVEL: str = "INFO"  # DEBUG, INFO, WARNING, ERROR
    SQL_LOG_TO_CONSOLE: bool = False  # Отключаем SQL логи в консоли по умолчанию
    SQL_LOG_TO_FILE: bool = True  # Включаем SQL логи в файл по умолчанию

    # Telegram settings
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_BOT_USERNAME: str = ""  # e.g. my_bot
    TELEGRAM_WEBHOOK_SECRET: str = ""
    TELEGRAM_POLLING_ENABLED: bool = True
    TELEGRAM_LONG_POLL_TIMEOUT: int = 30
    # Кнопка в сообщении запроса email
    TELEGRAM_EMAIL_REQUEST_BUTTON_TEXT: str = "Поздравления для взрослых. Заказать."
    TELEGRAM_EMAIL_REQUEST_BUTTON_URL: str = "https://t.me/Ostrov_pozdravleniy_bot"  # Ссылка на бота (например, https://t.me/botname?start=...)
    # Проксирование видео через бота (скачивание и загрузка через multipart вместо прямой ссылки)
    TELEGRAM_PROXY_VIDEOS: bool = True  # Для теста: всегда проксировать видео через бота

    # Screen buttons layout
    SCREEN_ROW_LEN: int = 3
    MAX_SCREEN_ROW_COUNT: int = 3

    # Scheduler settings
    CHECK_ORDERS_READINESS_INTERVAL: int = 1

    # External MySQL integration
    MYSQL_HOST: str = ""
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = ""
    MYSQL_PASSWORD: str = ""
    MYSQL_DB: str = ""
    MYSQL_POOL_MIN: int = 1
    MYSQL_POOL_MAX: int = 5
    MYSQL_TABLE_NAME_PRODUCT_DATA: str = "user_test"
    MYSQL_TABLE_NAME_PROMOCODE_USAGE: str = "promocode_user_usage"
    # Public URL for building links
    PUBLIC_BASE_URL: str = "https://cropper.ostrov-pozdravleniy.ru/"

    # CloudPayments settings
    CLOUDPAYMENTS_PUBLIC_ID: str = ""
    CLOUDPAYMENTS_API_SECRET: str = ""

    # Secrets encryption
    SECRETS_KEY: str = ""  # base64 urlsafe 32-byte key for Fernet

    @property
    def database_echo(self) -> bool:
        """Преобразует строковое значение DEBUG в bool"""
        return str(self.DATABASE_ECHO).lower() in ["True", "true", "1"]

    @property
    def debug_enabled(self) -> bool:
        """Преобразует строковое значение DEBUG в bool"""
        return str(self.DEBUG).lower() in ["True", "true", "1"]

    @property
    def async_database_url(self):
        db_host = self.DB_HOST or f"{self.APP_NAME}_db"
        return f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASS}@{db_host}:{self.DB_PORT}/{self.DB_NAME}"


settings = Settings()
