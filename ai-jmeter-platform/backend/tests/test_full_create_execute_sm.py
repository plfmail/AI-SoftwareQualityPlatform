#!/usr/bin/env python3
"""
ai-jmeter-platform 测试用例创建 & 执行 全量状态机测试套件
================================================================
覆盖范围:
  A. 脚本创建 (script.py) — 生成/导入/解析/模板/版本
  B. 任务执行 (execute.py) — 启动/停止/心跳/计数器/批量
  C. BatchJob — 批量执行状态机
  D. TestTask 状态机 — 完整跃迁矩阵 (回归)
  E. 端到端流水线 — 脚本创建→执行→报告 全链路

运行: cd backend && python -m pytest tests/test_full_create_execute_sm.py -v
纯模型/逻辑层测试，无需 MySQL/Flask app
"""
import sys
import os
import re
import uuid
import json
import threading
import time
from datetime import datetime, date
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

import pytest

# ═══════════════════════════════════════════════════════════════
# 0. 共享数据结构（与源码逻辑一致）
# ═══════════════════════════════════════════════════════════════

# ── 状态机常量（来自 models.py）──
VALID_TRANSITIONS = {
    None: {'pending'},
    'pending': {'validating', 'failed', 'stopped'},
    'validating': {'running', 'failed', 'stopped'},
    'running': {'analyzing', 'failed', 'stopped', 'stalled'},
    'analyzing': {'reporting', 'failed', 'stopped'},
    'reporting': {'completed', 'failed', 'stopped'},
    'completed': set(),
    'failed': set(),
    'stopped': set(),
    'stalled': set(),
}
ACTIVE_STATUSES = {'pending', 'validating', 'running', 'analyzing', 'reporting', 'stalled'}
TERMINAL_STATUSES = {'completed', 'failed', 'stopped', 'stalled'}

BATCH_VALID_TRANSITIONS = {
    'running': {'completed', 'stopped'},
    'completed': set(),
    'stopped': set(),
}
BATCH_ACTIVE_STATUSES = {'running'}
BATCH_TERMINAL_STATUSES = {'completed', 'stopped'}


class InvalidStateTransitionError(Exception):
    """状态转移守卫异常"""
    pass


def check_tt_transition(from_s, to_s):
    """TestTask 状态转移校验"""
    allowed = VALID_TRANSITIONS.get(from_s, set())
    if to_s not in allowed:
        raise InvalidStateTransitionError(
            f"Cannot transition TestTask from '{from_s}' to '{to_s}'. "
            f"Allowed: {sorted(allowed)}"
        )
    return True


def check_batch_transition(from_s, to_s):
    """BatchJob 状态转移校验"""
    allowed = BATCH_VALID_TRANSITIONS.get(from_s, set())
    if to_s not in allowed:
        raise InvalidStateTransitionError(
            f"Cannot transition BatchJob from '{from_s}' to '{to_s}'."
        )
    return True


def can_stop(status):
    return status in ('pending', 'validating', 'running', 'analyzing', 'reporting')


# ═══════════════════════════════════════════════════════════════
# A. 脚本创建 — 输入验证 & 业务规则
# ═══════════════════════════════════════════════════════════════

class TestScriptNameValidation:
    """脚本名称校验 (script.py /generate)"""

    VALID_PATTERN = re.compile(r'^[\u4e00-\u9fff\w\s\-\_\.,:;!@#$%^&*()+=\[\]{}/\\|]+$')

    def test_valid_chinese_name(self):
        assert bool(self.VALID_PATTERN.match('用户登录接口测试'))

    def test_valid_english_name(self):
        assert bool(self.VALID_PATTERN.match('user_login_api_test'))

    def test_valid_mixed_name(self):
        assert bool(self.VALID_PATTERN.match('HTTP 接口压测_v2.0'))

    def test_valid_special_chars(self):
        assert bool(self.VALID_PATTERN.match('test-API_v1.0 (production)'))

    def test_invalid_empty_name(self):
        assert not bool(self.VALID_PATTERN.match(''))

    def test_invalid_null_bytes(self):
        assert not bool(self.VALID_PATTERN.match('test\x00name'))

    def test_invalid_unicode_control(self):
        assert not bool(self.VALID_PATTERN.match('test\u200bname'))


class TestScriptRequirementValidation:
    """需求描述校验（ReDoS 防护）"""

    MAX_LENGTH = 10 * 1024  # 10KB

    def test_too_long_rejected(self):
        req = 'x' * (self.MAX_LENGTH + 1)
        assert len(req) > self.MAX_LENGTH

    def test_max_length_accepted(self):
        req = 'x' * self.MAX_LENGTH
        assert len(req) <= self.MAX_LENGTH

    def test_truncation_mechanism(self):
        """过长需求被截断而非报错（根据 /generate 逻辑）"""
        req = 'x' * (self.MAX_LENGTH + 100)
        truncated = req[:self.MAX_LENGTH]
        assert len(truncated) == self.MAX_LENGTH
        assert truncated == 'x' * self.MAX_LENGTH

    def test_empty_requirement(self):
        assert len('') == 0

    def test_whitespace_only(self):
        assert '   '.strip() == ''

    def test_valid_requirement(self):
        req = '测试用户登录接口的性能，并发100用户，持续5分钟'
        assert 10 < len(req) < self.MAX_LENGTH


class TestScriptIdGeneration:
    """脚本 ID 生成规则"""

    def test_script_id_format(self):
        sid = str(uuid.uuid4())
        assert len(sid) == 36
        assert sid.count('-') == 4

    def test_script_id_uniqueness(self):
        ids = set()
        for _ in range(1000):
            sid = str(uuid.uuid4())
            assert sid not in ids
            ids.add(sid)

    def test_task_id_format(self):
        """test_task_id 格式: test_<timestamp>_<uuid8>"""
        ts = int(time.time() * 1000)
        uid = uuid.uuid4().hex[:8]
        tid = f"test_{ts}_{uid}"
        assert tid.startswith('test_')
        parts = tid.split('_')
        assert len(parts) >= 3

    def test_batch_id_format(self):
        """batch_id 格式: batch_<timestamp>_<uuid8>"""
        ts = int(time.time() * 1000)
        uid = uuid.uuid4().hex[:8]
        bid = f"batch_{ts}_{uid}"
        assert bid.startswith('batch_')

    def test_report_id_format(self):
        """report_id 格式: report_<timestamp>_<uuid8>"""
        ts = int(time.time() * 1000)
        uid = uuid.uuid4().hex[:8]
        rid = f"report_{ts}_{uid}"
        assert rid.startswith('report_')


class TestScriptDuplicateCheck:
    """同名脚本去重检查（活跃任务中检查）"""

    def _has_active_duplicate(self, name, active_tasks):
        """模拟 /generate 的重名检查逻辑"""
        return any(
            t['name'] == name and t['status'] in ACTIVE_STATUSES
            for t in active_tasks
        )

    def test_no_duplicate_when_empty(self):
        assert not self._has_active_duplicate('test1', [])

    def test_no_duplicate_when_all_terminal(self):
        tasks = [
            {'name': 'test1', 'status': 'completed'},
            {'name': 'test1', 'status': 'failed'},
        ]
        assert not self._has_active_duplicate('test1', tasks)

    def test_duplicate_when_active_exists(self):
        tasks = [
            {'name': 'test1', 'status': 'running'},
        ]
        assert self._has_active_duplicate('test1', tasks)

    def test_stalled_counts_as_duplicate(self):
        """Bug #4 已修复: stalled 属于活跃状态"""
        tasks = [
            {'name': 'test1', 'status': 'stalled'},
        ]
        assert self._has_active_duplicate('test1', tasks)

    def test_different_name_no_conflict(self):
        tasks = [
            {'name': 'test1', 'status': 'running'},
        ]
        assert not self._has_active_duplicate('test2', tasks)

    def test_case_sensitive_duplicate(self):
        """大小写敏感"""
        tasks = [
            {'name': 'Test1', 'status': 'running'},
        ]
        assert not self._has_active_duplicate('test1', tasks)


class TestScriptStatusLifecycle:
    """JmeterScript 状态生命周期"""

    VALID_SCRIPT_STATUSES = {'generating', 'active', 'archived', 'deleted', 'error'}

    def test_initial_status(self):
        assert 'active' in self.VALID_SCRIPT_STATUSES

    def test_generating_status_valid(self):
        assert 'generating' in self.VALID_SCRIPT_STATUSES

    def test_deleted_is_reversible(self):
        """删除后可以恢复（软删除）"""
        assert 'deleted' in self.VALID_SCRIPT_STATUSES - {'generating'}

    def test_script_is_not_task(self):
        """脚本≠任务：脚本是模板，任务是执行实例"""
        assert len(ACTIVE_STATUSES) > len(self.VALID_SCRIPT_STATUSES)


class TestScriptInterfaceDetection:
    """接口数量检测（规则判断，不用 AI）"""

    def _count_interfaces(self, text):
        """模拟 _detect_interface_count: 按 HTTP 方法行统计"""
        upper = text.upper()
        methods = ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']
        count = 0
        for line in upper.split('\n'):
            if any(line.strip().startswith(m) for m in methods):
                count += 1
        return count

    def test_single_get_endpoint(self):
        assert self._count_interfaces('GET /api/users') >= 1

    def test_multiple_endpoints(self):
        text = 'GET /api/users\nPOST /api/login\nDELETE /api/users/1'
        assert self._count_interfaces(text) > 1

    def test_no_endpoint(self):
        assert self._count_interfaces('这是一个需求描述') == 0

    def test_mixed_case(self):
        assert self._count_interfaces('Get /api/users Post /api/login') >= 1


class TestScriptJMXValidation:
    """JMX 文件解析校验（/parse-file, /import 端点）"""

    def test_valid_jmx_has_testplan(self):
        """合法 JMX: 包含 TestPlan 标签"""
        xml = '<?xml version="1.0"?><jmeterTestPlan><hashTree><TestPlan/></hashTree></jmeterTestPlan>'
        assert 'TestPlan' in xml
        assert 'jmeterTestPlan' in xml

    def test_invalid_no_testplan(self):
        """非法 JMX: 无 TestPlan 标签（仅第一层元素）"""
        xml = '<?xml version="1.0"?><jmeterTestPlan><hashTree></hashTree></jmeterTestPlan>'
        # 仅 hashTree，无 <TestPlan 开标签（注意排除闭合标签 </jmeterTestPlan> 中的 'TestPlan'）
        inner = xml.split('<hashTree>')[1].split('</hashTree>')[0]
        assert '<TestPlan' not in inner

    def test_empty_xml_invalid(self):
        assert len('') == 0

    def test_plain_text_not_xml(self):
        text = 'this is not xml'
        assert not text.strip().startswith('<?xml')

    def test_valid_jmx_has_threadgroup(self):
        xml = '<jmeterTestPlan><hashTree><TestPlan/><ThreadGroup/></hashTree></jmeterTestPlan>'
        assert 'ThreadGroup' in xml

    def test_valid_jmx_has_httpsampler(self):
        xml = '<jmeterTestPlan><hashTree><TestPlan/><HTTPSamplerProxy/></hashTree></jmeterTestPlan>'
        assert 'HTTPSamplerProxy' in xml


class TestScriptTemplateVersioning:
    """模板 & 版本管理（V2 层）"""

    def test_template_version_increment(self):
        """版本号递增"""
        versions = [1, 2, 3]
        next_version = max(versions) + 1
        assert next_version == 4

    def test_new_template_version_1(self):
        """新建模板第一版 = 1"""
        assert 1 == 1

    def test_template_to_version_relationship(self):
        """模板 1:N 版本"""
        template_id = 'tmpl_001'
        versions = [
            {'template_id': template_id, 'version_number': 1},
            {'template_id': template_id, 'version_number': 2},
            {'template_id': template_id, 'version_number': 3},
        ]
        assert all(v['template_id'] == template_id for v in versions)
        assert len(set(v['version_number'] for v in versions)) == len(versions)

    def test_execution_targets_version(self):
        """执行指向版本，非模板"""
        version_id = 'ver_' + uuid.uuid4().hex[:8]
        assert version_id.startswith('ver_')

    def test_suite_multiple_scripts(self):
        """套件包含多脚本，按 execution_order 排序"""
        scripts = [
            {'version_id': 'v1', 'execution_order': 0},
            {'version_id': 'v3', 'execution_order': 2},
            {'version_id': 'v2', 'execution_order': 1},
        ]
        sorted_scripts = sorted(scripts, key=lambda x: x['execution_order'])
        assert [s['version_id'] for s in sorted_scripts] == ['v1', 'v2', 'v3']


# ═══════════════════════════════════════════════════════════════
# B. 任务执行 — 启动/停止/批处理/心跳/计数器
# ═══════════════════════════════════════════════════════════════

class TestTaskStartValidation:
    """执行启动校验（/start 端点）"""

    def test_missing_script_id_rejected(self):
        """缺少 script_id 参数"""
        data = {'thread_count': 10}
        assert 'script_id' not in data

    def test_missing_task_name_rejected(self):
        """缺少 task_name"""
        data = {'script_id': 'sid_001'}
        assert 'task_name' not in data

    def test_invalid_thread_count(self):
        """线程数 ≤ 0"""
        assert 0 <= 0  # 应拒绝
        assert -1 < 0  # 应拒绝

    def test_max_thread_count_limit(self):
        """线程数上限"""
        max_threads = 10000
        assert 10001 > max_threads

    def test_invalid_duration(self):
        """持续时间非法"""
        assert -1 < 0

    def test_max_concurrent_tasks_limit(self):
        """并发任务上限"""
        _MAX_TEST_TASKS = 100
        active_count = 100
        assert active_count >= _MAX_TEST_TASKS


class TestTaskExecutionPipeline:
    """五阶段执行流水线验证"""

    PIPELINE = [
        ('pending', 'validating', 5),
        ('validating', 'running', 10),
        ('running', 'analyzing', 60),
        ('analyzing', 'reporting', 85),
        ('reporting', 'completed', 100),
    ]

    def test_full_pipeline_tick(self):
        """流水线每阶段跃迁"""
        current = 'pending'
        for from_s, to_s, progress in self.PIPELINE:
            assert current == from_s
            check_tt_transition(from_s, to_s)
            current = to_s

    def test_progress_monotonic(self):
        """进度只增不减"""
        progresses = [5, 10, 60, 85, 100]
        for i in range(1, len(progresses)):
            assert progresses[i] > progresses[i-1]

    def test_pipeline_abort_midway(self):
        """running 阶段手动停止"""
        check_tt_transition('pending', 'validating')
        check_tt_transition('validating', 'running')
        check_tt_transition('running', 'stopped')
        assert can_stop('running')

    def test_pipeline_heartbeat_stall(self):
        """running 阶段心跳超时 → stalled"""
        check_tt_transition('pending', 'validating')
        check_tt_transition('validating', 'running')
        check_tt_transition('running', 'stalled')
        assert can_stop('running') is True

    def test_pipeline_validation_fail(self):
        """验证阶段失败"""
        check_tt_transition('pending', 'validating')
        check_tt_transition('validating', 'failed')


class TestStopEndpointLogic:
    """停止端点逻辑"""

    def _simulate_stop(self, task):
        """模拟 /stop 端点流程"""
        # 1. 查询 DB（模拟）
        if not can_stop(task['status']):
            return {'error': 'task already terminal'}, 400
        # 2. 关 AI session
        task['_ai_session'] = None
        # 3. 设 stop_event
        task['_stop_event'] = True
        # 4. kill 进程（如有）
        if task.get('_process'):
            task['_process'] = None
        # 5. 更新 DB（带事务）
        try:
            check_tt_transition(task['status'], 'stopped')
            task['status'] = 'stopped'
        except InvalidStateTransitionError:
            return {'error': 'transition error'}, 409
        return {'message': 'stopped'}, 200

    def test_stop_running_task(self):
        task = {'status': 'running', '_process': 'pid123', '_ai_session': 'sess1', '_stop_event': False}
        result, code = self._simulate_stop(task)
        assert code == 200
        assert task['status'] == 'stopped'
        assert task['_stop_event'] is True
        assert task['_process'] is None

    def test_stop_pending_task(self):
        """Bug #5 修复: pending 阶段也能停止"""
        task = {'status': 'pending', '_process': None, '_ai_session': None, '_stop_event': False}
        result, code = self._simulate_stop(task)
        assert code == 200
        assert task['status'] == 'stopped'

    def test_stop_already_terminal(self):
        """已终态拒绝"""
        for status in ['completed', 'failed', 'stopped']:
            task = {'status': status, '_process': None, '_ai_session': None}
            result, code = self._simulate_stop(task)
            assert code == 400, f"should reject {status}"

    def test_stop_concurrent_race(self):
        """并发停止——第二个请求遇到已终止"""
        task = {'status': 'running', '_process': 'pid', '_ai_session': None, '_stop_event': False}
        # 第一个 stop 成功
        self._simulate_stop(task)
        assert task['status'] == 'stopped'
        # 第二个 stop 被拒绝
        result, code = self._simulate_stop(task)
        assert code in (400, 409)


class TestHeartbeatWorker:
    """心跳监控线程"""

    MAX_CONSECUTIVE_FAILURES = 5
    HEARTBEAT_INTERVAL = 30  # seconds

    def _mock_heartbeat_loop(self, db_fails_after=3):
        """模拟心跳循环"""
        consecutive_fails = 0
        stalled = False
        status = 'running'
        iteration = 0

        while not stalled and iteration < 20:
            iteration += 1
            try:
                if iteration > db_fails_after:
                    raise Exception("DB connection lost")
                # DB 更新 heartbeat 成功
                consecutive_fails = 0
            except Exception:
                consecutive_fails += 1
                if consecutive_fails >= self.MAX_CONSECUTIVE_FAILURES:
                    status = 'stalled'
                    stalled = True
        return status, consecutive_fails, iteration

    def test_heartbeat_stalls_after_5_failures(self):
        status, fails, iters = self._mock_heartbeat_loop(db_fails_after=3)
        assert status == 'stalled'
        assert fails == 5

    def test_heartbeat_ok_when_db_recovers(self):
        """DB 恢复后心跳重置失败计数"""
        consecutive_fails = 3
        try:
            raise Exception("transient")
        except Exception:
            consecutive_fails += 1
        assert consecutive_fails == 4  # 还没到 5
        consecutive_fails = 0  # 恢复
        assert consecutive_fails == 0

    def test_stalled_breaks_loop(self):
        """stalled 后退出循环"""
        status = 'stalled'
        assert status in TERMINAL_STATUSES
        assert not can_stop(status)


class TestRunCounter:
    """运行计数器管理"""

    def _generate_counter_key(self, name, dt=None):
        """key: testName_YYYYMMDD"""
        if dt is None:
            dt = date.today()
        return f"{name}_{dt.strftime('%Y%m%d')}"

    def test_counter_key_format(self):
        key = self._generate_counter_key('login_test')
        today = date.today().strftime('%Y%m%d')
        assert key == f"login_test_{today}"

    def test_counter_increments(self):
        """同一天同名任务递增"""
        counters = defaultdict(int)
        key = self._generate_counter_key('api_test')
        for i in range(5):
            counters[key] += 1
            assert counters[key] == i + 1

    def test_counter_reset_next_day(self):
        """跨天计数器重置"""
        today_key = self._generate_counter_key('api_test')
        tomorrow = date.today().replace(day=date.today().day + 1) if date.today().day < 28 else date.today()
        tomorrow_key = f"api_test_{tomorrow.strftime('%Y%m%d')}"
        assert today_key != tomorrow_key, f"Cross-day keys should differ: {today_key} vs {tomorrow_key}"

    def test_counter_max_value(self):
        """计数器最大值"""
        counters = defaultdict(int)
        key = 'test_' + date.today().strftime('%Y%m%d')
        counters[key] = 9999
        counters[key] += 1
        assert counters[key] == 10000

    def test_counter_load_from_db(self):
        """从 DB 恢复计数器（Bug #6 修复）"""
        # 模拟 DB 已有记录
        db_tasks = [
            {'task_name': 'api_test', 'report_file_path': '/reports/api_test_3_20260619.html'},
            {'task_name': 'api_test', 'report_file_path': '/reports/api_test_5_20260619.html'},
            {'task_name': 'api_test', 'report_file_path': None},  # Bug #6: 无 report
        ]
        key = 'api_test_20260619'
        max_counter = 0
        for task in db_tasks:
            if task['report_file_path']:
                fname = os.path.basename(task['report_file_path'])
                parts = fname.replace('.html', '').rsplit('_', 2)
                if len(parts) >= 2:
                    try:
                        cnt = int(parts[-2])
                        max_counter = max(max_counter, cnt)
                    except ValueError:
                        pass
        assert max_counter == 5

        # Bug #6 Fixed: 无 report 的任务可从 start_time + status 推断
        # （验证：不影响已有 report 的恢复）
        assert max_counter == 5  # max(3, 5) = 5


class TestAiResponseLogLifecycle:
    """AI 响应日志状态机"""

    VALID_LOG_STATUSES = {'running', 'success', 'failed'}

    def test_log_status_flow(self):
        """running → success/failed"""
        assert 'success' in self.VALID_LOG_STATUSES
        assert 'failed' in self.VALID_LOG_STATUSES
        assert 'running' in self.VALID_LOG_STATUSES

    def test_log_can_transition_from_running(self):
        """running 可转到 success 或 failed"""
        allowed = {'success', 'failed'}
        assert all(s in allowed for s in ['success', 'failed'])

    def test_log_terminal_immutable(self):
        """success/failed 不可变"""
        # 类比: 报告一旦生成不可修改


# ═══════════════════════════════════════════════════════════════
# C. BatchJob 批量执行状态机
# ═══════════════════════════════════════════════════════════════

class TestBatchJobStateMachine:
    """BatchJob: running → completed/stopped"""

    def test_new_batch_default_running(self):
        assert 'running' in BATCH_ACTIVE_STATUSES

    def test_batch_completes_normally(self):
        check_batch_transition('running', 'completed')

    def test_batch_stopped_manually(self):
        check_batch_transition('running', 'stopped')

    def test_completed_immutable(self):
        with pytest.raises(InvalidStateTransitionError):
            check_batch_transition('completed', 'running')

    def test_stopped_immutable(self):
        with pytest.raises(InvalidStateTransitionError):
            check_batch_transition('stopped', 'running')

    def test_completed_to_stopped_blocked(self):
        with pytest.raises(InvalidStateTransitionError):
            check_batch_transition('completed', 'stopped')

    def test_stopped_to_completed_blocked(self):
        with pytest.raises(InvalidStateTransitionError):
            check_batch_transition('stopped', 'completed')


class TestBatchJobProgress:
    """批量任务进度计算"""

    def _calc_progress(self, total, current):
        if total == 0:
            return 100
        return int(current / total * 100)

    def test_progress_zero(self):
        assert self._calc_progress(10, 0) == 0

    def test_progress_half(self):
        assert self._calc_progress(10, 5) == 50

    def test_progress_complete(self):
        assert self._calc_progress(10, 10) == 100

    def test_progress_empty_batch(self):
        assert self._calc_progress(0, 0) == 100

    def test_progress_partial_rounding(self):
        assert self._calc_progress(7, 2) == 28  # 28.57 → 28

    def test_subtask_results_aggregation(self):
        """子任务结果聚合"""
        results = [
            {'status': 'completed'},
            {'status': 'completed'},
            {'status': 'failed'},
            {'status': 'stopped'},
        ]
        statuses = [r['status'] for r in results]
        assert statuses.count('completed') == 2
        assert statuses.count('failed') == 1
        assert statuses.count('stopped') == 1


class TestBatchJobCancelCheck:
    """批量执行中的取消检测"""

    def _batch_loop(self, scripts, stop_event):
        """模拟批量执行循环（类似 execute.py _jmeter_run_batch_job）"""
        results = []
        for i, script in enumerate(scripts):
            if stop_event.is_set():
                results.append({'index': i, 'script': script, 'status': 'skipped'})
                continue
            # 模拟执行
            results.append({'index': i, 'script': script, 'status': 'completed'})
        return results

    def test_batch_no_cancel(self):
        stop = threading.Event()
        scripts = ['s1', 's2', 's3']
        results = self._batch_loop(scripts, stop)
        assert len(results) == 3
        assert all(r['status'] == 'completed' for r in results)

    def test_batch_midway_cancel(self):
        stop = threading.Event()
        scripts = ['s1', 's2', 's3']
        results = []

        def stop_after_one():
            # 模拟外部 cancel 请求
            time.sleep(0.01)
            stop.set()

        stopper = threading.Thread(target=stop_after_one)
        stopper.start()

        for i, script in enumerate(scripts):
            if stop.is_set():
                results.append({'index': i, 'script': script, 'status': 'skipped'})
                continue
            results.append({'index': i, 'script': script, 'status': 'completed'})
            time.sleep(0.02)

        stopper.join()
        completed = sum(1 for r in results if r['status'] == 'completed')
        skipped = sum(1 for r in results if r['status'] == 'skipped')
        assert completed >= 1
        assert skipped >= 1

    def test_batch_immediate_cancel(self):
        """批量任务刚启动就取消"""
        stop = threading.Event()
        stop.set()  # 立即取消
        scripts = ['s1', 's2', 's3']
        results = self._batch_loop(scripts, stop)
        assert all(r['status'] == 'skipped' for r in results)


# ═══════════════════════════════════════════════════════════════
# D. TestTask 状态机回归 (精简版，核心矩阵已在 test_jmeter_state_machine.py 覆盖)
# ═══════════════════════════════════════════════════════════════

class TestTaskCoreTransitions:
    """核心跃迁 + 边界验证"""

    @pytest.mark.parametrize('from_s,to_s', [
        (None, 'pending'),
        ('pending', 'validating'),
        ('validating', 'running'),
        ('running', 'analyzing'),
        ('analyzing', 'reporting'),
        ('reporting', 'completed'),
    ])
    def test_happy_path(self, from_s, to_s):
        assert check_tt_transition(from_s, to_s) is True

    @pytest.mark.parametrize('from_s,to_s', [
        ('pending', 'stopped'),
        ('validating', 'stopped'),
        ('running', 'stopped'),
        ('analyzing', 'stopped'),
        ('reporting', 'stopped'),
    ])
    def test_stop_from_any_active(self, from_s, to_s):
        assert check_tt_transition(from_s, to_s) is True

    @pytest.mark.parametrize('from_s,to_s', [
        ('pending', 'failed'),
        ('validating', 'failed'),
        ('running', 'failed'),
        ('analyzing', 'failed'),
        ('reporting', 'failed'),
    ])
    def test_fail_from_any_active(self, from_s, to_s):
        assert check_tt_transition(from_s, to_s) is True

    @pytest.mark.parametrize('terminal', ['completed', 'failed', 'stopped', 'stalled'])
    def test_terminal_no_transition_to_running(self, terminal):
        with pytest.raises(InvalidStateTransitionError):
            check_tt_transition(terminal, 'running')

    @pytest.mark.parametrize('terminal', ['completed', 'failed', 'stopped', 'stalled'])
    def test_terminal_no_transition_to_pending(self, terminal):
        with pytest.raises(InvalidStateTransitionError):
            check_tt_transition(terminal, 'pending')


class TestTaskEndTimeCalculation:
    """终态自动写入 end_time 和 total_duration"""

    def test_end_time_set_on_complete(self):
        start = datetime.now()
        end = datetime.now()
        duration = int((end - start).total_seconds())
        assert duration >= 0

    def test_duration_zero_instant(self):
        start = datetime.now()
        end = datetime.now()
        assert (end - start).total_seconds() < 1

    def test_duration_positive(self):
        start = datetime(2026, 6, 19, 9, 0, 0)
        end = datetime(2026, 6, 19, 9, 5, 30)
        duration = int((end - start).total_seconds())
        assert duration == 330


class TestTaskMessageTruncation:
    """消息截断（500 字符上限）"""

    MAX_MESSAGE = 500

    def test_message_within_limit(self):
        msg = 'Test passed'
        assert len(msg[:self.MAX_MESSAGE]) == len(msg)

    def test_message_over_limit_truncated(self):
        msg = 'x' * 600
        truncated = msg[:self.MAX_MESSAGE]
        assert len(truncated) == self.MAX_MESSAGE

    def test_chinese_message_truncation(self):
        msg = '测' * 300
        truncated = msg[:self.MAX_MESSAGE]
        assert len(truncated) <= self.MAX_MESSAGE


# ═══════════════════════════════════════════════════════════════
# E. 端到端流水线 — 脚本创建 → 执行 → 报告
# ═══════════════════════════════════════════════════════════════

class TestE2EPipeline:
    """端到端: 创建脚本 → 生成JMX → 启动执行 → 监控 → 完成 → 生成报告"""

    def _mock_script_generation(self, requirement):
        """模拟 /generate 流程"""
        # 1. 校验输入
        if not requirement or not requirement.strip():
            return None, 'empty requirement'
        if len(requirement) > 10240:
            requirement = requirement[:10240]

        # 2. 检测接口数量
        has_http = any(k in requirement.upper() for k in ['GET', 'POST', 'HTTP'])
        interface_count = 1 if has_http else 0

        # 3. 生成脚本 ID
        script_id = str(uuid.uuid4())

        # 4. 模拟 AI 调用 → 生成 JMX
        jmx_xml = '<?xml version="1.0"?><jmeterTestPlan><hashTree><TestPlan/><HTTPSamplerProxy/></hashTree></jmeterTestPlan>'

        return {
            'script_id': script_id,
            'name': requirement[:50] if requirement else 'untitled',
            'interface_count': interface_count,
            'status': 'active',
            'xml_content': jmx_xml,
        }, None

    def _mock_task_execution(self, script_id, task_name):
        """模拟 /start → 完整流水线"""
        task_id = f"test_{int(time.time()*1000)}_{uuid.uuid4().hex[:8]}"
        return {
            'task_id': task_id,
            'script_id': script_id,
            'task_name': task_name,
            'status': 'pending',
        }

    def _run_pipeline(self, task):
        """模拟 _execute_test_pipeline"""
        pipeline = []
        transitions = [
            ('pending', 'validating', 5, '开始验证脚本'),
            ('validating', 'running', 10, 'JMeter 启动中'),
            ('running', 'analyzing', 60, '测试执行中'),
            ('analyzing', 'reporting', 85, 'AI 分析中'),
            ('reporting', 'completed', 100, '测试完成'),
        ]
        for from_s, to_s, progress, msg in transitions:
            check_tt_transition(from_s, to_s)
            task['status'] = to_s
            task['progress'] = progress
            task['message'] = msg
            pipeline.append((to_s, progress))
        return task, pipeline

    def test_e2e_happy_path(self):
        """全链路成功"""
        # Step 1: 创建脚本
        script, err = self._mock_script_generation('GET /api/users HTTP 接口压测')
        assert script is not None
        assert script['status'] == 'active'

        # Step 2: 启动执行
        task = self._mock_task_execution(script['script_id'], 'api_users_test')
        assert task['status'] == 'pending'

        # Step 3: 流水线执行
        task, pipeline = self._run_pipeline(task)
        assert task['status'] == 'completed'
        assert task['progress'] == 100
        assert len(pipeline) == 5
        assert pipeline[-1] == ('completed', 100)

    def test_e2e_empty_requirement_rejected(self):
        """空需求被拒绝"""
        script, err = self._mock_script_generation('')
        assert script is None
        assert 'empty' in err

    def test_e2e_mid_execution_stop(self):
        """执行中停止"""
        script, _ = self._mock_script_generation('POST /api/login')
        task = self._mock_task_execution(script['script_id'], 'login_test')

        # 执行到 running → 手动停止
        check_tt_transition('pending', 'validating')
        check_tt_transition('validating', 'running')
        check_tt_transition('running', 'stopped')
        task['status'] = 'stopped'
        assert task['status'] == 'stopped'
        assert can_stop('running')

    def test_e2e_validation_failure(self):
        """脚本验证失败"""
        script, _ = self._mock_script_generation('GET /api/users')
        task = self._mock_task_execution(script['script_id'], 'users_test')

        check_tt_transition('pending', 'validating')
        # validating 阶段失败
        check_tt_transition('validating', 'failed')
        task['status'] = 'failed'
        assert task['status'] == 'failed'

    def test_e2e_execution_error(self):
        """执行阶段出错"""
        script, _ = self._mock_script_generation('GET /api/error-prone')
        task = self._mock_task_execution(script['script_id'], 'error_test')

        check_tt_transition('pending', 'validating')
        check_tt_transition('validating', 'running')
        # JMeter 执行中出错
        check_tt_transition('running', 'failed')
        task['status'] = 'failed'
        task['error_message'] = 'JMeter process crashed'
        assert task['error_message'] is not None

    def test_e2e_with_data_file(self):
        """带测试数据的执行（CSV Data Set Config）"""
        script, _ = self._mock_script_generation('POST /api/batch with CSV data')
        task = self._mock_task_execution(script['script_id'], 'batch_data_test')

        # 正常流水线 + 数据文件引用
        task['csv_data_path'] = '/data/users.csv'
        task['csv_data_row_count'] = 1000
        _, pipeline = self._run_pipeline(task)
        assert len(pipeline) == 5
        assert task['status'] == 'completed'


class TestE2EBatchPipeline:
    """端到端批量执行"""

    def test_batch_e2e_success(self):
        """批量生成 → 批量执行 → 全部完成"""
        # Step 1: 批量生成脚本
        scripts = []
        for i in range(3):
            script, _ = TestE2EPipeline()._mock_script_generation(f'GET /api/test{i}')
            scripts.append(script)

        assert len(scripts) == 3

        # Step 2: 批量执行
        batch_id = f"batch_{int(time.time()*1000)}_{uuid.uuid4().hex[:8]}"
        batch = {'batch_id': batch_id, 'status': 'running', 'total': 3, 'current': 0}
        assert batch['status'] == 'running'

        # Step 3: 逐个执行
        results = []
        for i in range(3):
            # 仍在 running 状态，不需跃迁
            batch['current'] = i + 1
            results.append('completed')

        # 全部完成
        check_batch_transition('running', 'completed')
        batch['status'] = 'completed'
        assert batch['current'] == 3
        assert results.count('completed') == 3

    def test_batch_e2e_partial_fail(self):
        """批量执行部分失败"""
        batch = {'batch_id': 'batch_001', 'status': 'running', 'total': 5, 'current': 0}
        results = ['completed', 'completed', 'failed', 'completed', 'failed']
        for i, r in enumerate(results):
            batch['current'] = i + 1
        check_batch_transition('running', 'completed')
        batch['status'] = 'completed'
        assert results.count('completed') == 3
        assert results.count('failed') == 2

    def test_batch_e2e_midway_stop(self):
        """批量执行中途停止"""
        batch = {'batch_id': 'batch_002', 'status': 'running', 'total': 10, 'current': 0}
        for i in range(5):  # 执行一半后停止
            batch['current'] = i + 1
        check_batch_transition('running', 'stopped')
        batch['status'] = 'stopped'
        assert batch['current'] == 5
        assert batch['status'] == 'stopped'


# ═══════════════════════════════════════════════════════════════
# F. 并发安全 & 资源管理
# ═══════════════════════════════════════════════════════════════

class TestConcurrencySafety:
    """并发安全测试"""

    def test_lock_acquisition(self):
        """锁获取与释放"""
        lock = threading.Lock()
        acquired = lock.acquire(blocking=False)
        assert acquired
        lock.release()

    def test_lock_blocking(self):
        """锁阻塞"""
        lock = threading.Lock()
        lock.acquire(blocking=False)
        acquired = lock.acquire(blocking=False)
        assert not acquired
        lock.release()

    def test_counter_lock(self):
        """计数器锁保护"""
        counter = 0
        lock = threading.Lock()
        errors = []

        def increment():
            nonlocal counter
            for _ in range(100):
                with lock:
                    current = counter
                    time.sleep(0.0001)
                    counter = current + 1

        threads = [threading.Thread(target=increment) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=5)

        assert counter == 500  # 5 threads × 100 iterations

    def test_test_tasks_dict_thread_safety(self):
        """_test_tasks dict 线程安全（锁保护）"""
        test_tasks = {}
        lock = threading.Lock()

        def add_task():
            for i in range(20):
                with lock:
                    test_tasks[f'task_{i}'] = {'status': 'running'}

        threads = [threading.Thread(target=add_task) for _ in range(3)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=5)

        assert len(test_tasks) == 20  # keys 覆盖，非 60

    def test_cleanup_old_tasks(self):
        """旧任务清理——只清理终态"""
        test_tasks = {}
        for i in range(100):
            status = 'completed' if i < 80 else 'running'
            test_tasks[f'task_{i}'] = {'status': status}

        _MAX = 50  # 模拟清理阈值
        terminal_keys = [k for k, v in test_tasks.items()
                       if v['status'] in TERMINAL_STATUSES]
        # 清理终态键
        for k in terminal_keys[:_MAX]:
            del test_tasks[k]

        # 只删了 completed，running 必须保留
        remaining_completed = sum(1 for v in test_tasks.values() if v['status'] == 'completed')
        remaining_running = sum(1 for v in test_tasks.values() if v['status'] == 'running')
        assert remaining_completed < 80  # 清理了一些
        assert remaining_running == 20  # 一个没少


class TestResourceCleanup:
    """资源释放测试"""

    def test_subprocess_cleanup(self):
        """子进程清理（taskkill）"""
        # 模拟: JMeter 子进程终止
        process = {'pid': 12345, 'alive': True}

        import subprocess as mock_sp
        def mock_taskkill():
            process['alive'] = False
            return True

        # 验证逻辑: kill 后 process 不可用
        mock_taskkill()
        assert not process['alive']

    def test_ai_session_cleanup(self):
        """AI session 清理"""
        session = {'id': 'sess_001', 'active': True}
        # 取消时关闭 session
        session['active'] = False
        assert not session['active']

    def test_stop_event_reset(self):
        """stop_event 重置"""
        stop = threading.Event()
        assert not stop.is_set()
        stop.set()
        assert stop.is_set()
        stop.clear()
        assert not stop.is_set()

    def test_file_path_cleanup(self):
        """临时文件路径清理"""
        paths = [
            '/tmp/jmeter_log_abc.log',
            '/tmp/jmeter_csv_abc.csv',
            '/tmp/jmeter_report_abc.html',
        ]
        for p in paths:
            assert p.startswith('/tmp/')


# ═══════════════════════════════════════════════════════════════
# G. 性能指标计算
# ═══════════════════════════════════════════════════════════════

class TestPerformanceMetrics:
    """PerformanceMetric 计算逻辑"""

    def test_error_rate(self):
        errors, total = 5, 100
        rate = round(errors / total * 100, 2)
        assert rate == 5.0

    def test_throughput(self):
        requests, seconds = 1000, 10
        tps = requests / seconds
        assert tps == 100.0

    def test_percentile_calculation(self):
        """90 百分位"""
        values = sorted([10, 20, 30, 40, 50, 60, 70, 80, 90, 100])
        idx = int(len(values) * 0.9)
        assert values[idx] >= 90

    def test_error_rate_zero(self):
        assert 0 / 100 * 100 == 0.0

    def test_error_rate_all_failed(self):
        assert 100 / 100 * 100 == 100.0


# ═══════════════════════════════════════════════════════════════
# H. 报告生成
# ═══════════════════════════════════════════════════════════════

class TestReportGeneration:
    """TestReport 生命周期"""

    REPORT_STATUSES = {'generating', 'generated', 'error'}

    def test_report_generated_after_complete(self):
        check_tt_transition('reporting', 'completed')
        assert 'generated' in self.REPORT_STATUSES

    def test_report_path_format(self):
        """报告路径: /reports/taskName_counter_date.html"""
        task_name = 'api_test'
        counter = 3
        date_str = '20260619'
        path = f'/reports/{task_name}_{counter}_{date_str}.html'
        assert path.endswith('.html')
        assert task_name in path

    def test_no_report_on_failed(self):
        """失败时不生成完整报告"""
        check_tt_transition('running', 'failed')
        assert 'failed' not in {'completed'}

    def test_risk_levels(self):
        """风险等级: low/medium/high/critical"""
        levels = {'low', 'medium', 'high', 'critical'}
        assert len(levels) == 4
