from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from src.routers.system import set_app_instance, system_router
from src.routers.admin import router as admin_router
from src.routers import api_router
from src.core.config import settings
from src.core.database import close_db, init_db
from src.core.logger import logger, shutdown_logging
from src.core.error_handlers import app_error_handler, http_error_handler
from src.errors.exceptions import AppError
from src.routers.telegram import router as telegram_router, start_polling
from src.routers.webapp import router as webapp_router
from src.routers.api_uploads import router as uploads_router
from src.core.main_scheduler import set_jobs, stop_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Контекст жизненного цикла приложения"""
    logger.info("Initializing database connection...")
    await init_db()


    # Start Telegram polling if enabled
    if settings.TELEGRAM_POLLING_ENABLED:
        import asyncio

        logger.info("Starting Telegram polling mode...")
        app.state._tg_polling_task = asyncio.create_task(start_polling(app))

    # Start scheduler
    logger.info("Starting scheduler...")
    await set_jobs()

    logger.info("Application startup complete")
    yield

    # Shutdown
    logger.info("Shutting down application...")
    if getattr(app.state, "_tg_polling_task", None):
        app.state._tg_polling_task.cancel()
    await stop_scheduler()
    await close_db()

    shutdown_logging()
    logger.info("Application shutdown complete")


app = FastAPI(
    lifespan=lifespan,
    title=f"Web {settings.APP_NAME} API Documentation",
    description=f"{settings.APP_NAME} api",
    version="1.0.0",
    openapi_url=None,
    docs_url=None,
    redoc_url=None,
)

app.include_router(system_router)
app.include_router(api_router, prefix="/api")
app.include_router(admin_router)
app.include_router(telegram_router)
app.include_router(webapp_router)
app.include_router(uploads_router)

app.add_exception_handler(AppError, app_error_handler)
from fastapi.exceptions import HTTPException

app.add_exception_handler(HTTPException, http_error_handler)

set_app_instance(app)
app.state.TG_WEBHOOK_SECRET = settings.TELEGRAM_WEBHOOK_SECRET

# Serve static policy/offer files
try:
    app.mount("/static", StaticFiles(directory="static_files"), name="static")
except Exception:
    pass
