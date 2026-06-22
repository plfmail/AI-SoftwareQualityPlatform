"""
状态机改造 — PlaywrightTask/PytestTask/BatchJob 模型层单元测试（V3 9状态）
测试范围：transition_to() 合法/非法转换, can_stop(), 终态守卫
"""
import unittest
from unittest.mock import patch, MagicMock
import sys

# ── Mock SQLAlchemy & Flask-SQLAlchemy ──
class FakeColumn:
    """Mock SQLAlchemy Column"""
    def __init__(self, *args, **kwargs):
        self._default = kwargs.get('default', None)
        self._name = '_fake_col'

    def __set_name__(self, owner, name):
        self._name = f'_fake_{name}'

    def __get__(self, obj, objtype=None):
        if obj is None:
            return self
        return getattr(obj, self._name, self._default)

    def __set__(self, obj, value):
        setattr(obj, self._name, value)

fake_db = MagicMock()
fake_db.Model = type('Model', (), {})
fake_db.Column = FakeColumn

mock_flask_sqlalchemy = MagicMock()
mock_flask_sqlalchemy.SQLAlchemy.return_value = fake_db

with patch.dict('sys.modules', {
    'flask_sqlalchemy': mock_flask_sqlalchemy,
    'sqlalchemy': MagicMock(),
}):
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "backend.models",
        r"C:\Users\panlifeng\Desktop\AI-CICD-Solution0618\CI部分\03AI质量平台\ai-playwright-platform\backend\models.py"
    )
    models_module = importlib.util.module_from_spec(spec)
    models_module.db = fake_db
    models_module.datetime = __import__('datetime').datetime
    sys.modules['backend.models'] = models_module
    spec.loader.exec_module(models_module)

InvalidStateTransitionError = models_module.InvalidStateTransitionError
PlaywrightTask = models_module.PlaywrightTask
PytestTask = models_module.PytestTask
BatchJob = models_module.BatchJob

# ── 常量 ──
PW_TERMINAL = {'completed', 'failed', 'stopped', 'stalled'}
PW_ACTIVE = {'pending', 'validating', 'running', 'analyzing', 'reporting', 'stalled'}
PW_ALL = ['pending', 'validating', 'running', 'analyzing', 'reporting', 'completed', 'failed', 'stopped', 'stalled']


# ═══════════════════════════════════════════════════════════════
# PlaywrightTask 9状态机测试
# ═══════════════════════════════════════════════════════════════

class TestPlaywrightTask(unittest.TestCase):

    def setUp(self):
        self.task = PlaywrightTask()

    # ── transition_to 核心 ──
    def test_default_status_is_pending(self):
        self.assertEqual(self.task.status, 'pending')

    def test_ACTIVE_STATUSES(self):
        self.assertEqual(PlaywrightTask.ACTIVE_STATUSES, PW_ACTIVE)

    def test_TERMINAL_STATUSES(self):
        self.assertEqual(PlaywrightTask.TERMINAL_STATUSES, PW_TERMINAL)

    # ── pending → validating ──
    def test_pending_to_validating(self):
        self.task.transition_to('validating')
        self.assertEqual(self.task.status, 'validating')

    def test_validating_to_running(self):
        self.task.status = 'validating'
        self.task.transition_to('running')
        self.assertEqual(self.task.status, 'running')

    def test_running_to_analyzing(self):
        self.task.status = 'running'
        self.task.transition_to('analyzing')
        self.assertEqual(self.task.status, 'analyzing')

    def test_analyzing_to_reporting(self):
        self.task.status = 'analyzing'
        self.task.transition_to('reporting')
        self.assertEqual(self.task.status, 'reporting')

    def test_reporting_to_completed(self):
        self.task.status = 'reporting'
        self.task.transition_to('completed')
        self.assertEqual(self.task.status, 'completed')

    # ── 提前失败 ──
    def test_pending_to_failed(self):
        self.task.transition_to('failed')
        self.assertEqual(self.task.status, 'failed')

    def test_validating_to_failed(self):
        self.task.status = 'validating'
        self.task.transition_to('failed')
        self.assertEqual(self.task.status, 'failed')

    def test_running_to_failed(self):
        self.task.status = 'running'
        self.task.transition_to('failed')
        self.assertEqual(self.task.status, 'failed')

    def test_analyzing_to_failed(self):
        self.task.status = 'analyzing'
        self.task.transition_to('failed')
        self.assertEqual(self.task.status, 'failed')

    def test_reporting_to_failed(self):
        self.task.status = 'reporting'
        self.task.transition_to('failed')
        self.assertEqual(self.task.status, 'failed')

    # ── 提前停止 ──
    def test_pending_to_stopped(self):
        self.task.transition_to('stopped')
        self.assertEqual(self.task.status, 'stopped')

    def test_validating_to_stopped(self):
        self.task.status = 'validating'
        self.task.transition_to('stopped')
        self.assertEqual(self.task.status, 'stopped')

    def test_running_to_stopped(self):
        self.task.status = 'running'
        self.task.transition_to('stopped')
        self.assertEqual(self.task.status, 'stopped')

    def test_analyzing_to_stopped(self):
        self.task.status = 'analyzing'
        self.task.transition_to('stopped')
        self.assertEqual(self.task.status, 'stopped')

    def test_reporting_to_stopped(self):
        self.task.status = 'reporting'
        self.task.transition_to('stopped')
        self.assertEqual(self.task.status, 'stopped')

    # ── stalled ──
    def test_running_to_stalled(self):
        self.task.status = 'running'
        self.task.transition_to('stalled')
        self.assertEqual(self.task.status, 'stalled')

    # ── 非法转换 ──
    def test_blocked_completed_to_anything(self):
        self.task.status = 'completed'
        for s in PW_ALL:
            with self.subTest(state=s):
                with self.assertRaises(InvalidStateTransitionError):
                    self.task.transition_to(s)

    def test_blocked_failed_to_anything(self):
        self.task.status = 'failed'
        for s in PW_ALL:
            with self.subTest(state=s):
                with self.assertRaises(InvalidStateTransitionError):
                    self.task.transition_to(s)

    def test_blocked_stopped_to_anything(self):
        self.task.status = 'stopped'
        for s in PW_ALL:
            with self.subTest(state=s):
                with self.assertRaises(InvalidStateTransitionError):
                    self.task.transition_to(s)

    def test_blocked_stalled_to_anything(self):
        self.task.status = 'stalled'
        for s in PW_ALL:
            with self.subTest(state=s):
                with self.assertRaises(InvalidStateTransitionError):
                    self.task.transition_to(s)

    def test_pending_to_running_shortcut(self):
        """向后兼容快捷路径: pending → running (跳过了 validating)"""
        self.task.transition_to('running')
        self.assertEqual(self.task.status, 'running')

    def test_blocked_pending_to_analyzing(self):
        with self.assertRaises(InvalidStateTransitionError):
            self.task.transition_to('analyzing')

    def test_blocked_pending_to_reporting(self):
        with self.assertRaises(InvalidStateTransitionError):
            self.task.transition_to('reporting')

    def test_blocked_validating_to_completed(self):
        self.task.status = 'validating'
        with self.assertRaises(InvalidStateTransitionError):
            self.task.transition_to('completed')

    def test_blocked_running_to_completed(self):
        self.task.status = 'running'
        with self.assertRaises(InvalidStateTransitionError):
            self.task.transition_to('completed')

    # ── can_stop ──
    def test_can_stop_active(self):
        for s in ['pending', 'validating', 'running', 'analyzing', 'reporting']:
            with self.subTest(state=s):
                self.task.status = s
                self.assertTrue(self.task.can_stop(), f"should be stoppable from {s}")

    def test_cannot_stop_terminal(self):
        for s in ['completed', 'failed', 'stopped', 'stalled']:
            with self.subTest(state=s):
                self.task.status = s
                self.assertFalse(self.task.can_stop(), f"should NOT be stoppable from {s}")

    # ── 全生命周期 success ──
    def test_full_lifecycle_success(self):
        self.task.status = 'pending'
        self.task.transition_to('validating')
        self.assertEqual(self.task.status, 'validating')
        self.task.transition_to('running')
        self.assertEqual(self.task.status, 'running')
        self.task.transition_to('analyzing')
        self.assertEqual(self.task.status, 'analyzing')
        self.task.transition_to('reporting')
        self.assertEqual(self.task.status, 'reporting')
        self.task.transition_to('completed')
        self.assertEqual(self.task.status, 'completed')

    def test_full_lifecycle_fail_midway(self):
        self.task.status = 'pending'
        self.task.transition_to('validating', progress=25)
        self.assertEqual(self.task.status, 'validating')
        self.assertEqual(self.task.progress, 25)
        self.task.transition_to('running', progress=50)
        self.assertEqual(self.task.status, 'running')
        self.task.transition_to('failed', error_message='Test error')
        self.assertEqual(self.task.status, 'failed')
        self.assertEqual(self.task.error_message, 'Test error')

    def test_full_lifecycle_stop(self):
        self.task.status = 'pending'
        self.task.transition_to('stopped')
        self.assertEqual(self.task.status, 'stopped')

    def test_stalled_recovery(self):
        """stalled 也是终态，不可再转"""
        self.task.status = 'running'
        self.task.transition_to('stalled')
        self.assertEqual(self.task.status, 'stalled')
        with self.assertRaises(InvalidStateTransitionError):
            self.task.transition_to('running')  # 终态不可逆

    # ── transition_to 额外参数 ──
    def test_transition_with_progress_message(self):
        self.task.status = 'running'
        self.task.transition_to('analyzing', progress=60, message='Analyzing...')
        self.assertEqual(self.task.progress, 60)
        self.assertEqual(self.task.message, 'Analyzing...')


# ═══════════════════════════════════════════════════════════════
# PytestTask 9状态机测试
# ═══════════════════════════════════════════════════════════════

class TestPytestTask(unittest.TestCase):

    def setUp(self):
        self.task = PytestTask()

    def test_default_status_is_pending(self):
        self.assertEqual(self.task.status, 'pending')

    def test_ACTIVE_STATUSES(self):
        self.assertEqual(PytestTask.ACTIVE_STATUSES, PW_ACTIVE)

    def test_TERMINAL_STATUSES(self):
        self.assertEqual(PytestTask.TERMINAL_STATUSES, PW_TERMINAL)

    # ── 合法路径 ──
    def test_pending_to_validating(self):
        self.task.transition_to('validating')
        self.assertEqual(self.task.status, 'validating')

    def test_validating_to_running(self):
        self.task.status = 'validating'
        self.task.transition_to('running')
        self.assertEqual(self.task.status, 'running')

    def test_running_to_analyzing(self):
        self.task.status = 'running'
        self.task.transition_to('analyzing')
        self.assertEqual(self.task.status, 'analyzing')

    def test_analyzing_to_reporting(self):
        self.task.status = 'analyzing'
        self.task.transition_to('reporting')
        self.assertEqual(self.task.status, 'reporting')

    def test_reporting_to_completed(self):
        self.task.status = 'reporting'
        self.task.transition_to('completed')
        self.assertEqual(self.task.status, 'completed')

    def test_pending_to_failed(self):
        self.task.transition_to('failed')
        self.assertEqual(self.task.status, 'failed')

    def test_running_to_stalled(self):
        self.task.status = 'running'
        self.task.transition_to('stalled')
        self.assertEqual(self.task.status, 'stalled')

    # ── 终态守卫 ──
    def test_blocked_completed(self):
        self.task.status = 'completed'
        with self.assertRaises(InvalidStateTransitionError):
            self.task.transition_to('running')

    def test_blocked_failed(self):
        self.task.status = 'failed'
        with self.assertRaises(InvalidStateTransitionError):
            self.task.transition_to('validating')

    def test_blocked_stalled(self):
        self.task.status = 'stalled'
        with self.assertRaises(InvalidStateTransitionError):
            self.task.transition_to('running')

    # ── can_stop ──
    def test_can_stop_active(self):
        for s in ['pending', 'validating', 'running', 'analyzing', 'reporting']:
            with self.subTest(state=s):
                self.task.status = s
                self.assertTrue(self.task.can_stop())

    def test_cannot_stop_terminal(self):
        for s in ['completed', 'failed', 'stopped', 'stalled']:
            with self.subTest(state=s):
                self.task.status = s
                self.assertFalse(self.task.can_stop())

    # ── 全生命周期 ──
    def test_full_lifecycle_success(self):
        self.task.status = 'pending'
        self.task.transition_to('validating')
        self.task.transition_to('running')
        self.task.transition_to('analyzing')
        self.task.transition_to('reporting')
        self.task.transition_to('completed')
        self.assertEqual(self.task.status, 'completed')

    def test_full_lifecycle_error(self):
        self.task.status = 'pending'
        self.task.transition_to('validating')
        self.task.transition_to('running')
        self.task.transition_to('failed', error_message='Pytest error')
        self.assertEqual(self.task.status, 'failed')
        self.assertEqual(self.task.error_message, 'Pytest error')
        # 终态不可再转
        with self.assertRaises(InvalidStateTransitionError):
            self.task.transition_to('completed')

    def test_full_lifecycle_timeout(self):
        self.task.status = 'pending'
        self.task.transition_to('validating')
        self.task.transition_to('running')
        self.task.transition_to('stalled')  # timeout → stalled
        self.assertEqual(self.task.status, 'stalled')


# ═══════════════════════════════════════════════════════════════
# BatchJob 测试（5状态，不变）
# ═══════════════════════════════════════════════════════════════

class TestBatchJob(unittest.TestCase):

    def setUp(self):
        self.batch = BatchJob()

    def test_default_status_is_pending(self):
        b = BatchJob()
        self.assertEqual(b.status, 'pending')

    # ── start() : pending→running, running→running（幂等）──
    def test_start_from_pending(self):
        self.batch.status = 'pending'
        self.batch.start()
        self.assertEqual(self.batch.status, 'running')

    def test_start_from_running_idempotent(self):
        self.batch.status = 'running'
        self.batch.start()
        self.assertEqual(self.batch.status, 'running')

    def test_start_blocked_from_completed(self):
        self.batch.status = 'completed'
        with self.assertRaises(InvalidStateTransitionError):
            self.batch.start()

    def test_start_blocked_from_stopped(self):
        self.batch.status = 'stopped'
        with self.assertRaises(InvalidStateTransitionError):
            self.batch.start()

    def test_start_blocked_from_failed(self):
        self.batch.status = 'failed'
        with self.assertRaises(InvalidStateTransitionError):
            self.batch.start()

    # ── complete() ──
    def test_complete_from_running(self):
        self.batch.status = 'running'
        self.batch.complete()
        self.assertEqual(self.batch.status, 'completed')

    def test_complete_blocked_from_pending(self):
        self.batch.status = 'pending'
        with self.assertRaises(InvalidStateTransitionError):
            self.batch.complete()

    def test_complete_blocked_from_terminals(self):
        for s in ['completed', 'stopped', 'failed']:
            with self.subTest(state=s):
                self.batch.status = s
                with self.assertRaises(InvalidStateTransitionError):
                    self.batch.complete()

    # ── cancel() ──
    def test_cancel_from_running(self):
        self.batch.status = 'running'
        self.batch.cancel()
        self.assertEqual(self.batch.status, 'stopped')

    def test_cancel_blocked_from_terminals(self):
        for s in ['completed', 'stopped', 'failed']:
            with self.subTest(state=s):
                self.batch.status = s
                with self.assertRaises(InvalidStateTransitionError):
                    self.batch.cancel()

    # ── fail() ──
    def test_fail_from_running(self):
        self.batch.status = 'running'
        self.batch.fail()
        self.assertEqual(self.batch.status, 'failed')

    def test_fail_blocked_from_pending(self):
        self.batch.status = 'pending'
        with self.assertRaises(InvalidStateTransitionError):
            self.batch.fail()

    def test_fail_blocked_from_terminals(self):
        for s in ['completed', 'stopped', 'failed']:
            with self.subTest(state=s):
                self.batch.status = s
                with self.assertRaises(InvalidStateTransitionError):
                    self.batch.fail()

    # ── 终态不可再转 ──
    def test_completed_is_terminal(self):
        self.batch.status = 'completed'
        for method in ['start', 'complete', 'cancel', 'fail']:
            with self.subTest(method=method):
                with self.assertRaises(InvalidStateTransitionError):
                    getattr(self.batch, method)()

    def test_stopped_is_terminal(self):
        self.batch.status = 'stopped'
        for method in ['start', 'complete', 'cancel', 'fail']:
            with self.subTest(method=method):
                with self.assertRaises(InvalidStateTransitionError):
                    getattr(self.batch, method)()

    def test_failed_is_terminal(self):
        self.batch.status = 'failed'
        for method in ['start', 'complete', 'cancel', 'fail']:
            with self.subTest(method=method):
                with self.assertRaises(InvalidStateTransitionError):
                    getattr(self.batch, method)()

    # ── 连续路径 ──
    def test_full_lifecycle_success(self):
        self.batch.status = 'pending'
        self.batch.start()
        self.assertEqual(self.batch.status, 'running')
        self.batch.complete()
        self.assertEqual(self.batch.status, 'completed')

    def test_full_lifecycle_fail(self):
        self.batch.status = 'pending'
        self.batch.start()
        self.batch.fail()
        self.assertEqual(self.batch.status, 'failed')

    def test_full_lifecycle_cancel(self):
        self.batch.status = 'pending'
        self.batch.start()
        self.batch.cancel()
        self.assertEqual(self.batch.status, 'stopped')


# ═══════════════════════════════════════════════════════════════
# run
# ═══════════════════════════════════════════════════════════════

if __name__ == '__main__':
    unittest.main(verbosity=2)
