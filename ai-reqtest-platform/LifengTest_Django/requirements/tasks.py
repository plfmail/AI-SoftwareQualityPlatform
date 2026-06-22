"""
需求评审异步任务
"""
import logging
from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task(bind=True, name='requirements.execute_requirement_review')
def execute_requirement_review(self, document_id, analysis_options=None, review_type='comprehensive', user_id=None):
    """
    异步执行需求评审任务
    
    Args:
        document_id: 文档ID
        analysis_options: 分析选项
        review_type: 评审类型 ('direct' 或 'comprehensive')
        user_id: 用户ID（用于获取用户的提示词配置）
    """
    from .models import RequirementDocument, ReviewReport
    from .services import RequirementReviewService
    from django.contrib.auth import get_user_model
    
    User = get_user_model()
    
    try:
        # 获取文档
        document = RequirementDocument.objects.get(id=document_id)
        
        # 获取用户对象
        user = None
        if user_id:
            try:
                user = User.objects.get(id=user_id)
                logger.info(f"开始异步评审文档: {document.title}, 类型: {review_type}, 用户: {user.username}")
            except User.DoesNotExist:
                logger.warning(f"用户 {user_id} 不存在，使用默认配置")
        
        # 文档状态应该已经在视图中设置为 reviewing 了，这里不需要重复设置
        
        # 创建评审服务，传入用户对象
        review_service = RequirementReviewService(user=user)
        
        # 根据类型执行评审
        if review_type == 'direct':
            review_report = review_service.start_direct_review(
                document,
                analysis_options or {}
            )
        else:
            review_report = review_service.start_comprehensive_review(
                document,
                analysis_options or {}  # 传递完整的analysis_options
            )
        
        logger.info(f"文档 {document.title} 评审完成, 报告ID: {review_report.id}")

        # 评审通过后，触发各平台测试脚本生成
        if review_report.completion_score and review_report.completion_score > 0:
            _trigger_platform_test_generation(document, review_report)

        return {
            'status': 'success',
            'document_id': str(document_id),
            'report_id': str(review_report.id),
            'completion_score': review_report.completion_score,
            'total_issues': review_report.total_issues
        }
        
    except RequirementDocument.DoesNotExist:
        logger.error(f"文档不存在: {document_id}")
        return {
            'status': 'error',
            'message': f'文档不存在: {document_id}'
        }
    except Exception as e:
        logger.error(f"评审任务失败: {e}", exc_info=True)
        
        # 更新文档状态为失败
        try:
            document = RequirementDocument.objects.get(id=document_id)
            document.status = 'failed'
            document.save()
        except:
            pass
        
        return {
            'status': 'error',
            'message': str(e)
        }


def _trigger_platform_test_generation(document, review_report):
    """评审完成后，触发所有已绑定的外部平台生成测试脚本。"""
    try:
        from platforms.models import ProjectPlatformBinding

        bindings = ProjectPlatformBinding.objects.filter(
            project=document.project,
            is_active=True,
            platform__is_active=True,
        ).select_related('platform')

        if not bindings.exists():
            logger.info(f"[TestGen] No platform bindings for {document.project.name}, skip")
            return

        issues = list(review_report.issues.values('name', 'description', 'priority')[:20])
        context = {
            'requirement_text': document.content or document.title,
            'issues': issues,
        }

        for binding in bindings:
            try:
                _call_platform_generate(binding, context)
            except Exception as e:
                logger.warning(f"[TestGen] Failed for {binding.platform.name}: {e}")

    except Exception as e:
        logger.warning(f"[TestGen] Trigger failed: {e}")


def _call_platform_generate(binding, context: dict):
    """调用单个平台生成脚本/api。"""
    import httpx

    cfg = binding.platform
    timeout = cfg.config_json.get('timeout', 60)

    with httpx.Client(base_url=cfg.base_url.rstrip('/'), timeout=httpx.Timeout(timeout)) as client:
        headers = {'Content-Type': 'application/json', 'Accept': 'application/json'}
        if cfg.api_key:
            headers['Authorization'] = f'Bearer {cfg.api_key}'

        payload = {
            'requirement': context['requirement_text'],
            'target_url': binding.target_url or '',
            'issues': context.get('issues', []),
        }

        if cfg.platform_type == 'jmeter':
            resp = client.post('/api/script/generate', headers=headers, json=payload)
        elif cfg.platform_type == 'playwright':
            resp = client.post('/api/playwright/generate', headers=headers, json=payload)
        elif cfg.platform_type == 'sonarqube':
            resp = client.post('/api/sonarqube/trigger', headers=headers, json={
                'project_key': binding.external_project_id or ''})
        elif cfg.platform_type == 'nmap':
            resp = client.post('/api/nmap/generate', headers=headers, json=payload)
        else:
            return

        resp.raise_for_status()
        data = resp.json()
        logger.info(f"[TestGen] {cfg.name}: id={data.get('script_id', data.get('scan_id', 'N/A'))}")