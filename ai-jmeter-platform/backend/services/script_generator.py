"""
ScriptGenerator — JMeter 脚本 AI 生成服务类
职责分离：Prompt构建 / JMeter验证 / 文件持久化 / 日志审计
"""

import os
import re
import json
import uuid
import shutil
import logging
import tempfile
import subprocess
from datetime import datetime
from urllib.parse import urlparse

from config import Config
from services.ai_service import AIService
from models import db, ScriptGenerationHistory, JmeterScript, AiResponseLog

# ── 常量 ──
MAX_REQUIREMENT_LENGTH = 10 * 1024  # 10KB
MAX_RETRY_COUNT = 3
VALIDATION_TIMEOUT = 15  # JMeter 验证超时秒
MAX_RETRY_TOKEN_BUDGET = 50_000  # Token 预算上限（估算）


# ═══════════════════════════════════════════════════════════
# 步骤 3: Prompt 模板提取为独立模块
# ═══════════════════════════════════════════════════════════

SINGLE_API_TEMPLATE = """请严格按照以下 5 个标准步骤，为我生成一个 JMeter 5.6.3 版本的完整测试计划 XML 脚本。

## 需求描述

{requirement}

## 必须遵循的 5 个标准步骤

### 步骤 1️⃣：创建测试计划 (Test Plan)
- 测试计划是所有组件的根容器
- 必须包含：TestPlan.comments（注释）、TestPlan.functional_mode（功能模式）
- 必须包含：User Defined Variables（用户定义的变量）

### 步骤 2️⃣：配置线程组 (Thread Group)
- 线程组定义"虚拟用户"行为，是脚本核心
- 必须配置：num_threads、ramp_time、duration、loops

### 步骤 3️⃣：添加取样器 (Sampler)
- 每个 HTTP 请求必须配置：protocol、domain、port、method、path、body、headers

### 步骤 4️⃣：设置断言 (Assertion)
- 为每个请求添加 Response Assertion 验证响应状态

### 步骤 5️⃣：添加监听器 (Listener)
- 必须包含 Summary Report 和 View Results Tree

## 输出要求
1. 只返回 XML 内容，不要包含任何 markdown 代码块标记
2. 确保 XML 格式完全正确，符合 JMeter 5.6.3 规范
3. 每个步骤的组件都必须包含，且配置完整

## 参考模板（JMeter 5.6.3 原生导出格式）
```xml
<?xml version="1.0" encoding="UTF-8"?>
<jmeterTestPlan version="1.2" properties="5.0" jmeter="5.6.3">
  <hashTree>
    <TestPlan guiclass="TestPlanGui" testclass="TestPlan" testname="API Performance Test" enabled="true">
      <stringProp name="TestPlan.comments">性能测试计划</stringProp>
      <boolProp name="TestPlan.functional_mode">false</boolProp>
      <boolProp name="TestPlan.serialize_threadgroups">false</boolProp>
      <elementProp name="TestPlan.user_defined_variables" elementType="Arguments" guiclass="ArgumentsPanel" testclass="Arguments" testname="User Defined Variables" enabled="true">
        <collectionProp name="Arguments.arguments">
          <elementProp name="BASE_URL" elementType="Argument">
            <stringProp name="Argument.name">BASE_URL</stringProp>
            <stringProp name="Argument.value">https://api.example.com</stringProp>
            <stringProp name="Argument.metadata">=</stringProp>
          </elementProp>
        </collectionProp>
      </elementProp>
      <stringProp name="TestPlan.user_define_classpath"></stringProp>
    </TestPlan>
    <hashTree>
      <ThreadGroup guiclass="ThreadGroupGui" testclass="ThreadGroup" testname="Virtual Users" enabled="true">
        <stringProp name="ThreadGroup.on_sample_error">continue</stringProp>
        <elementProp name="ThreadGroup.main_controller" elementType="LoopController" guiclass="LoopControllerGui" testclass="LoopController" testname="Loop Controller" enabled="true">
          <boolProp name="LoopController.continue_forever">false</boolProp>
          <stringProp name="LoopController.loops">10</stringProp>
        </elementProp>
        <stringProp name="ThreadGroup.num_threads">100</stringProp>
        <stringProp name="ThreadGroup.ramp_time">30</stringProp>
        <boolProp name="ThreadGroup.scheduler">true</boolProp>
        <stringProp name="ThreadGroup.duration">60</stringProp>
        <stringProp name="ThreadGroup.delay">0</stringProp>
      </ThreadGroup>
      <hashTree>
        <HTTPSamplerProxy guiclass="HttpTestSampleGui" testclass="HTTPSamplerProxy" testname="POST /api/users" enabled="true">
          <boolProp name="HTTPSampler.postBodyRaw">true</boolProp>
          <stringProp name="HTTPSampler.arguments">
            <elementProp name="" elementType="HTTPArgument">
              <boolProp name="HTTPArgument.always_encode">true</boolProp>
              <stringProp name="Argument.value">{"name": "test"}</stringProp>
              <stringProp name="Argument.metadata">=</stringProp>
            </elementProp>
          </stringProp>
          <stringProp name="HTTPSampler.domain">${{BASE_URL}}</stringProp>
          <stringProp name="HTTPSampler.port">443</stringProp>
          <stringProp name="HTTPSampler.protocol">https</stringProp>
          <stringProp name="HTTPSampler.path">/api/users</stringProp>
          <stringProp name="HTTPSampler.method">POST</stringProp>
          <boolProp name="HTTPSampler.follow_redirects">true</boolProp>
          <boolProp name="HTTPSampler.use_keepalive">true</boolProp>
          <stringProp name="HTTPSampler.connectTimeout">5000</stringProp>
          <stringProp name="HTTPSampler.responseTimeout">30000</stringProp>
          <elementProp name="HTTPsampler.HeaderManager" elementType="HeaderManager" guiclass="HeaderPanel" testclass="HeaderManager" testname="HTTP Header Manager" enabled="true">
            <collectionProp name="HeaderManager.headers">
              <elementProp name="Content-Type" elementType="Header">
                <stringProp name="Header.name">Content-Type</stringProp>
                <stringProp name="Header.value">application/json</stringProp>
              </elementProp>
            </collectionProp>
          </elementProp>
        </HTTPSamplerProxy>
        <hashTree>
          <ResponseAssertion guiclass="ResponseAssertionGui" testclass="ResponseAssertion" testname="Verify Response" enabled="true">
            <collectionProp name="Asserion.test_strings">
              <stringProp name="0">"status":0</stringProp>
            </collectionProp>
            <stringProp name="Assertion.test_field">Assertion.response_data</stringProp>
            <boolProp name="Assertion.assume_success">false</boolProp>
            <intProp name="Assertion.test_type">2</intProp>
          </ResponseAssertion>
          <hashTree/>
          <ResultCollector guiclass="SummaryReport" testclass="ResultCollector" testname="Summary Report" enabled="true">
            <boolProp name="ResultCollector.error_logging">false</boolProp>
            <objProp>
              <name>saveConfig</name>
              <value class="SampleSaveConfiguration">
                <time>true</time>
                <latency>true</latency>
                <timestamp>true</timestamp>
                <success>true</success>
                <label>true</label>
                <code>true</code>
                <message>true</message>
                <threadName>true</threadName>
                <dataType>true</dataType>
                <encoding>false</encoding>
                <assertions>true</assertions>
                <subresults>true</subresults>
                <responseData>false</responseData>
                <samplerData>false</samplerData>
                <xml>false</xml>
                <fieldNames>true</fieldNames>
                <responseHeaders>false</responseHeaders>
                <requestHeaders>false</requestHeaders>
                <responseDataOnError>false</responseDataOnError>
                <saveAssertionResultsFailureMessage>true</saveAssertionResultsFailureMessage>
                <assertionsResultsToSave>0</assertionsResultsToSave>
                <bytes>true</bytes>
                <sentBytes>true</sentBytes>
                <url>true</url>
                <threadCounts>true</threadCounts>
                <idleTime>true</idleTime>
                <connectTime>true</connectTime>
              </value>
            </objProp>
            <stringProp name="filename"></stringProp>
          </ResultCollector>
          <hashTree/>
        </hashTree>
      </hashTree>
    </hashTree>
  </hashTree>
</jmeterTestPlan>
```

请根据需求描述生成完整的 JMX 文件，确保包含所有 5 个步骤的组件。直接输出 XML 内容："""


# ═══════════════════════════════════════════════════════════
# ScriptGenerator 服务类
# ═══════════════════════════════════════════════════════════

class ScriptGenerator:
    """JMeter 脚本 AI 生成器 — 职责分离 """
    
    def __init__(self, user_id=None, username=None):
        self.user_id = user_id
        self.username = username
        self.ai_service = AIService.create()
        self.logger = logging.getLogger('script_generator')
    
    # ── 1. 输入校验 ──
    @staticmethod
    def validate_input(requirement):
        """校验输入合法性"""
        if not requirement or not requirement.strip():
            raise ValueError('请提供测试需求描述')
        truncated = requirement[:_MAX_REQUIREMENT_LENGTH]
        return truncated
    
    @staticmethod
    def detect_interface_count(requirement_text):
        from urllib.parse import urlparse
        
        requirement_text = requirement_text[:_MAX_REQUIREMENT_LENGTH]
        endpoints = set()
        
        url_pattern = re.compile(r'https?://[^\s,;，；\"\)]{1,2048}')
        for m in url_pattern.finditer(requirement_text):
            endpoints.add(m.group(0))
        
        method_path = re.compile(
            r'\b(GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS)\s+(/[\w.\-?&=/%#]{1,512})',
            re.IGNORECASE
        )
        for m in method_path.finditer(requirement_text):
            endpoints.add(m.group(2))
        
        for line in requirement_text.split('\n'):
            line_stripped = line.strip()
            if not line_stripped or len(line_stripped) > 2048:
                continue
            text = re.sub(r'https?://[^/\s]+', '', line_stripped)
            text = re.sub(r'\b[\w.\-]+:\d+', '', text)
            for token in re.split(r'[\s,;，；]+', text):
                token = token.strip()
                if not token or token.startswith('//') or ' ' in token:
                    continue
                m = re.search(r'(/[\w.\-?&=/%#]{2,512})', token)
                if not m:
                    continue
                p = m.group(1).rstrip(',;，；/')
                if p.count('/') >= 2:
                    endpoints.add(p)
        
        normalized = set()
        for ep in endpoints:
            if re.match(r'https?://', ep):
                path = urlparse(ep).path
                if not path or path == '/':
                    continue
            else:
                path = ep
            norm = re.sub(r'/\d+$', '', path).rstrip('/')
            normalized.add(norm)
        
        normalized = {p for p in normalized if p and p != '/'}
        count = len(normalized)
        return count if count > 0 else (1 if endpoints else 0)
    
    # ── 2. Prompt 构建 ──
    def build_prompt(self, requirement, prompt_template_id=None):
        """构建生成 prompt（单接口/多接口自动选择）"""
        interface_count = self.detect_interface_count(requirement)
        if interface_count < 1:
            raise ValueError('生成脚本需求不足，请补充接口信息')
        
        if interface_count == 1:
            template = SINGLE_API_TEMPLATE
        else:
            template = self._get_multi_api_template()
        
        # 对已弃用的 prompt_template_id 做平滑处理
        if prompt_template_id:
            template = self._load_template_from_db(int(prompt_template_id), template)
        
        prompt = template.replace('{requirement}', requirement)
        return prompt, interface_count
    
    def _get_multi_api_template(self):
        """多接口模板（简化引用，完整模板太长故标记提取）"""
        # 保持与原始 _detect_interface_count > 1 时的模板一致
        # 完整模板存在 SCRIPT_TEMPLATES dict 便于维护
        from api.script_templates import MULTI_API_TEMPLATE
        return MULTI_API_TEMPLATE
    
    def _load_template_from_db(self, template_id, fallback):
        """从 DB PromptTemplate 加载自定义模板"""
        try:
            from models import PromptTemplate
            pt = db.session.get(PromptTemplate, template_id)
            if pt and pt.content:
                return pt.content
        except Exception as e:
            self.logger.warning(f"Load template from DB failed: {e}")
        return fallback
    
    # ── 3. AI 生成 + XML 清洗 ──
    def generate_xml(self, prompt):
        """调用 AI 生成 XML 并清洗"""
        xml_content = self.ai_service.generate_text(prompt)
        if not xml_content:
            raise ValueError("AI 返回为空")
        return xml_content
    
    @staticmethod
    def clean_xml(raw_xml):
        """清洗 AI 返回的 XML 内容"""
        if not raw_xml:
            return raw_xml
        # 移除 markdown 标记
        content = re.sub(r'```(?:xml)?\s*\n?', '', raw_xml)
        content = re.sub(r'\n?```\s*$', '', content)
        content = content.strip()
        # 移除前导空白
        content = re.sub(r'^\s+', '', content)
        # 确保以 XML 声明开头
        if not content.startswith('<?xml'):
            m = re.search(r'<\?xml.*', content)
            if m:
                content = content[m.start():]
        # 提取第一个完整 JMX
        m = re.search(r'<jmeterTestPlan.*?</jmeterTestPlan>', content, re.DOTALL | re.IGNORECASE)
        if m:
            content = m.group(0)
        return content
    
    # ── 4. JMeter 验证（带 Token 预算和重试上限）──
    def validate_and_fix(self, xml_content, prompt, jmeter_bin):
        """
        JMeter 验证 + 重试修正（最多3次，Token预算控制）
        Returns: (verified_xml, success, error_message)
        """
        # 检测是否为多块 XML
        xml_blocks = re.findall(r'<jmeterTestPlan.*?</jmeterTestPlan>', xml_content, re.DOTALL | re.IGNORECASE)
        if len(xml_blocks) > 1:
            return self._validate_multi_blocks(xml_blocks, jmeter_bin)
        else:
            return self._validate_single_block(xml_content, prompt, jmeter_bin)
    
    def _validate_single_block(self, xml_content, prompt, jmeter_bin):
        """单块验证 + 重试修正（Token预算控制）"""
        verified_ok = False
        verified_error = None
        estimated_tokens = 0
        
        for attempt in range(MAX_RETRY_COUNT):
            # Token 预算检查
            estimated_tokens += len(xml_content) // 2 if attempt > 0 else 0
            if estimated_tokens > MAX_RETRY_TOKEN_BUDGET:
                self.logger.warning(f"Retry token budget exceeded ({estimated_tokens} > {MAX_RETRY_TOKEN_BUDGET})")
                break
            
            tmp_path = None
            try:
                tmp_fd, tmp_path = tempfile.mkstemp(suffix='.jmx')
                with os.fdopen(tmp_fd, 'w', encoding='utf-8') as f:
                    f.write(xml_content)
                verify = subprocess.run(
                    [jmeter_bin, '-n', '-t', tmp_path],
                    capture_output=True, text=True, timeout=VALIDATION_TIMEOUT
                )
                if verify.returncode == 0:
                    verified_ok = True
                    break
                error_msg = (verify.stderr or '') + (verify.stdout or '')
                lines = [l for l in error_msg.split('\n')
                        if any(k in l for k in ('Error', 'Exception', 'Cause', 'NullPointer'))]
                verified_error = '\n'.join(lines[-8:]) if lines else error_msg[-500:]
            except subprocess.TimeoutExpired:
                verified_error = 'JMeter 验证超时'
                break
            except Exception as ve:
                verified_error = str(ve)[-500:]
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    try:
                        os.unlink(tmp_path)
                    except OSError:
                        pass
            
            if attempt < MAX_RETRY_COUNT - 1:
                fix_prompt = f"{prompt}\n\n---\n以上脚本生成后 JMeter 验证报错如下，请修正后重新输出完整的 JMX 脚本：\n{verified_error}"
                xml_content = self.ai_service.generate_text(fix_prompt)
                xml_content = self.clean_xml(xml_content)
            else:
                self.logger.warning(f"JMeter 验证失败(已达最大重试次数): {verified_error}")
        
        return [(xml_content, verified_ok, verified_error)]
    
    def _validate_multi_blocks(self, blocks, jmeter_bin):
        """多块验证（只验证不重试修正）"""
        results = []
        for block in blocks:
            cleaned = self.clean_xml(block)
            verified_ok = False
            error_msg = None
            tmp_path = None
            try:
                tmp_fd, tmp_path = tempfile.mkstemp(suffix='.jmx')
                with os.fdopen(tmp_fd, 'w', encoding='utf-8') as f:
                    f.write(cleaned)
                verify = subprocess.run(
                    [jmeter_bin, '-n', '-t', tmp_path],
                    capture_output=True, text=True, timeout=VALIDATION_TIMEOUT
                )
                if verify.returncode == 0:
                    verified_ok = True
                else:
                    err = verify.stderr or verify.stdout
                    err_lines = [l for l in err.split('\n') if 'Error' in l or 'Exception' in l]
                    error_msg = '\n'.join(err_lines[-8:]) if err_lines else err[-500:]
            except subprocess.TimeoutExpired:
                error_msg = 'JMeter 验证超时'
            except Exception as ve:
                error_msg = str(ve)[-200:]
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    try:
                        os.unlink(tmp_path)
                    except OSError:
                        pass
            results.append((cleaned, verified_ok, error_msg))
        return results
    
    # ── 5. 文件持久化（WAL 模式）──
    def save_scripts(self, verified_blocks, script_name, description, requirement,
                     elapsed_ms, model_name):
        """事务性保存：临时文件 → DB commit → atomic rename"""
        script_dir = Config.SCRIPT_DIR
        os.makedirs(script_dir, exist_ok=True)
        
        results = []
        pending_renames = []
        
        for idx, (block_xml, verified_ok, brief_error) in enumerate(verified_blocks):
            block_script_id = str(uuid.uuid4())
            block_name = f"{script_name}_{block_script_id}.jmx" if idx == 0 \
                else f"{script_name}_part{idx+1}_{block_script_id}.jmx"
            block_path = os.path.join(script_dir, block_name)
            
            # WAL: 先写临时文件
            tmp_fd, tmp_path = tempfile.mkstemp(dir=script_dir, suffix='.jmx.tmp')
            with os.fdopen(tmp_fd, 'w', encoding='utf-8') as f:
                f.write(block_xml)
            block_size = os.path.getsize(tmp_path)
            
            # 写 DB
            history_record = ScriptGenerationHistory(
                script_id=block_script_id,
                name=block_name,
                requirement=requirement[:255] if requirement else '',
                model_used=model_name,
                file_size=block_size,
                generation_time=elapsed_ms,
                status='success' if verified_ok else 'failed',
                error_message=brief_error if not verified_ok else None
            )
            db.session.add(history_record)
            
            jmeter_record = JmeterScript(
                script_id=block_script_id,
                name=block_name,
                description=description,
                file_path=block_path,
                file_size=block_size,
                model_used=model_name,
                generation_time=elapsed_ms,
                created_by=self.user_id
            )
            db.session.add(jmeter_record)
            
            results.append({
                'script_id': block_script_id,
                'name': script_name if idx == 0 else f"{script_name} (Part {idx+1})",
                'path': block_path,
                'content': block_xml,
                'generation_time': elapsed_ms,
                'created_at': datetime.now().isoformat(),
                'verified': verified_ok,
                'error': brief_error
            })
            pending_renames.append((tmp_path, block_path))
        
        db.session.flush()
        db.session.commit()
        
        # commit 成功后 rename
        for tmp_path, block_path in pending_renames:
            try:
                os.replace(tmp_path, block_path)
            except OSError:
                shutil.copy2(tmp_path, block_path)
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
        
        return results
    
    # ── 6. 日志审计 ──
    def write_ai_log(self, script_id, prompt, xml_content, template_name, script_name, status='success'):
        """写入 AiResponseLog"""
        try:
            model = self.ai_service.get_config_from_db().get('model', 'unknown')
            log_entry = AiResponseLog(
                platform='jmeter',
                req_type='generate',
                req_id=script_id,
                req_prompt=prompt,
                resp_content=xml_content.encode('utf-8') if xml_content else None,
                model=model,
                created_by=self.username,
                template_name=template_name,
                script_name=script_name,
                status=status
            )
            db.session.add(log_entry)
            db.session.flush()
            return log_entry
        except Exception as e:
            self.logger.error(f"AiResponseLog write failed: {e}")
            db.session.rollback()
            return None
    
    def finalize_ai_log(self, log_entry, success):
        """更新终态"""
        if log_entry:
            log_entry.status = 'success' if success else 'failed'
            db.session.commit()
    
    # ── 7. 自动优化 Prompt 模板 ──
    def auto_optimize_prompt(self, template_id, error_msg):
        """根据验证错误自动优化 Prompt 模板（最多保留10条建议）"""
        try:
            from models import PromptTemplate
            pt = db.session.get(PromptTemplate, int(template_id))
            if not pt:
                return
            improve_prompt = f"原始 Prompt 模板：\n{pt.content}\n\n以上模板生成的 JMeter 脚本验证失败，错误信息：\n{error_msg}\n\n请分析错误原因，给出1-2条改进模板的简短建议，每条一句话。"
            suggestion = self.ai_service.generate_text(improve_prompt)
            if not suggestion or len(suggestion) <= 10:
                return
            existing = []
            if pt.fixes:
                try:
                    existing = json.loads(pt.fixes)
                except Exception:
                    existing = []
            lines = [l.strip().lstrip('-* ') for l in suggestion.strip().split('\n')
                    if l.strip() and len(l.strip()) > 5]
            new_fixes = existing + [l for l in lines if l not in existing]
            pt.fixes = json.dumps(new_fixes[-10:], ensure_ascii=False)
            db.session.add(pt)
            db.session.commit()
            self.logger.info(f"Prompt 模板 {template_id} 优化完成，当前 {len(new_fixes)} 条建议")
        except Exception as e:
            self.logger.warning(f"Prompt 模板优化失败: {e}")
