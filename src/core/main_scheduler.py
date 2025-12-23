from apscheduler.schedulers.asyncio import AsyncIOScheduler
from src.tasks.external_orders import task_check_single_order
from src.core.config import settings


scheduler = AsyncIOScheduler()


async def set_jobs():
    # scheduler.add_job(
    #     task_check_single_order,
    #     "interval",
    #     minutes=settings.CHECK_ORDERS_READINESS_INTERVAL,
    #     id="check_orders_readiness",
    # )
    scheduler.start()


async def stop_scheduler():
    scheduler.shutdown()
