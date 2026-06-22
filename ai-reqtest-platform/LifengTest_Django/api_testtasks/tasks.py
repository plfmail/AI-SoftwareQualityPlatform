import logging
from celery import shared_task
from .models import ApiTestTaskExecution
from .services import ApiTestTaskExecutionService

logger = logging.getLogger(__name__)


@shared_task(bind=True, name='api_testtasks.execute_api_task_async')
def execute_api_task_async(self, execution_id):
    """Async celery task for executing a test task suite."""
    logger.info(f"Starting async task execution [ID={execution_id}]")

    # Write celery task ID to execution record for revoke support
    try:
        ApiTestTaskExecution.objects.filter(id=execution_id).update(
            task_id=self.request.id
        )
    except Exception as e:
        logger.warning(f"Failed to write celery task_id: {str(e)}")

    try:
        ApiTestTaskExecutionService.execute_task_async(execution_id)
        logger.info(f"Async task execution [ID={execution_id}] completed")
        return True
    except Exception as e:
        logger.error(f"Async task execution [ID={execution_id}] failed: {str(e)}")
        return False
