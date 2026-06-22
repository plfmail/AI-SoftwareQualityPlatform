"""
JMeter 脚本生成 Prompt 模板 — 从 api/script.py 提取
"""

MULTI_API_TEMPLATE = """请严格按照以下 5 个标准步骤，为我生成一个 JMeter 5.6.3 版本的多接口性能测试计划 XML 脚本。

## 需求描述

{requirement}

## 必须遵循的 5 个标准步骤

### 步骤 1️⃣：创建测试计划 (Test Plan)
- 必须包含：TestPlan.comments、TestPlan.functional_mode、User Defined Variables

### 步骤 2️⃣：配置线程组 (Thread Group)
- 必须配置：num_threads、ramp_time、duration、loops

### 步骤 3️⃣：添加取样器组 (Sampler Group)
- 多个取样器用 Transaction Controller 按业务流程分组
- 每个 HTTP 请求必须配置：protocol、domain、port、method、path、body、headers

### 步骤 3.5️⃣：配置变量提取器（接口间数据传递）
- JSON Post Processor：提取 token/ID 等变量
- 后续 Sampler 使用 ${变量名} 引用

### 步骤 4️⃣：为每个取样器添加断言
- 每个取样器需独立的 Response Assertion

### 步骤 5️⃣：添加监听器
- Summary Report + View Results Tree

## 多接口场景额外要求
1. 使用 Transaction Controller 对相关接口分组
2. 有依赖关系的接口之间必须配置变量提取器
3. 有状态场景必须添加 HTTP Cookie Manager
4. 每个接口的请求头中可使用 HTTP Header Manager 设置 Authorization 等

## 输出要求
1. 只返回 XML 内容，不要包含任何 markdown 代码块标记
2. 确保 XML 格式完全正确，符合 JMeter 5.6.3 规范

## 参考模板（多接口场景示例）
```xml
<?xml version="1.0" encoding="UTF-8"?>
<jmeterTestPlan version="1.2" properties="5.0" jmeter="5.6.3">
  <hashTree>
    <TestPlan guiclass="TestPlanGui" testclass="TestPlan" testname="Multi-API Test" enabled="true">
      <stringProp name="TestPlan.comments">多接口性能测试</stringProp>
      <boolProp name="TestPlan.functional_mode">false</boolProp>
      <elementProp name="TestPlan.user_defined_variables" elementType="Arguments" testname="User Defined Variables" enabled="true">
        <collectionProp name="Arguments.arguments">
          <elementProp name="BASE_URL" elementType="Argument">
            <stringProp name="Argument.name">BASE_URL</stringProp>
            <stringProp name="Argument.value">https://api.example.com</stringProp>
            <stringProp name="Argument.metadata">=</stringProp>
          </elementProp>
        </collectionProp>
      </elementProp>
    </TestPlan>
    <hashTree>
      <ThreadGroup guiclass="ThreadGroupGui" testclass="ThreadGroup" testname="Virtual Users" enabled="true">
        <stringProp name="ThreadGroup.on_sample_error">continue</stringProp>
        <elementProp name="ThreadGroup.main_controller" elementType="LoopController" testname="Loop Controller" enabled="true">
          <boolProp name="LoopController.continue_forever">false</boolProp>
          <stringProp name="LoopController.loops">10</stringProp>
        </elementProp>
        <stringProp name="ThreadGroup.num_threads">50</stringProp>
        <stringProp name="ThreadGroup.ramp_time">30</stringProp>
        <boolProp name="ThreadGroup.scheduler">true</boolProp>
        <stringProp name="ThreadGroup.duration">60</stringProp>
      </ThreadGroup>
      <hashTree>
        <CookieManager guiclass="CookiePanel" testclass="CookieManager" testname="HTTP Cookie Manager" enabled="true">
          <stringProp name="CookieManager.policy">standard</stringProp>
        </CookieManager>
        <hashTree/>
        <TransactionController guiclass="TransactionControllerGui" testclass="TransactionController" testname="Login Flow" enabled="true">
          <boolProp name="TransactionController.includeTimers">false</boolProp>
          <boolProp name="TransactionController.parent">true</boolProp>
        </TransactionController>
        <hashTree>
          <HTTPSamplerProxy guiclass="HttpTestSampleGui" testclass="HTTPSamplerProxy" testname="POST /api/login" enabled="true">
            <boolProp name="HTTPSampler.postBodyRaw">true</boolProp>
            <stringProp name="HTTPSampler.arguments">
              <elementProp name="" elementType="HTTPArgument">
                <stringProp name="Argument.value">{"username":"test","password":"123456"}</stringProp>
              </elementProp>
            </stringProp>
            <stringProp name="HTTPSampler.domain">${{BASE_URL}}</stringProp>
            <stringProp name="HTTPSampler.port">443</stringProp>
            <stringProp name="HTTPSampler.protocol">https</stringProp>
            <stringProp name="HTTPSampler.path">/api/login</stringProp>
            <stringProp name="HTTPSampler.method">POST</stringProp>
            <stringProp name="HTTPSampler.connectTimeout">5000</stringProp>
            <stringProp name="HTTPSampler.responseTimeout">30000</stringProp>
            <elementProp name="HTTPsampler.HeaderManager" elementType="HeaderManager" testname="HTTP Header Manager" enabled="true">
              <collectionProp name="HeaderManager.headers">
                <elementProp name="Content-Type" elementType="Header">
                  <stringProp name="Header.name">Content-Type</stringProp>
                  <stringProp name="Header.value">application/json</stringProp>
                </elementProp>
              </collectionProp>
            </elementProp>
          </HTTPSamplerProxy>
          <hashTree>
            <ResponseAssertion guiclass="ResponseAssertionGui" testclass="ResponseAssertion" testname="Verify Login" enabled="true">
              <collectionProp name="Asserion.test_strings">
                <stringProp name="0">"code":0</stringProp>
              </collectionProp>
              <stringProp name="Assertion.test_field">Assertion.response_data</stringProp>
              <intProp name="Assertion.test_type">2</intProp>
            </ResponseAssertion>
            <hashTree/>
            <JSONPostProcessor guiclass="JSONPostProcessorGui" testclass="JSONPostProcessor" testname="Extract Token" enabled="true">
              <stringProp name="JSONPostProcessor.referenceNames">token</stringProp>
              <stringProp name="JSONPostProcessor.jsonPathExprs">$.data.token</stringProp>
              <stringProp name="JSONPostProcessor.match_numbers">1</stringProp>
            </JSONPostProcessor>
            <hashTree/>
          </hashTree>
        </hashTree>
        <TransactionController guiclass="TransactionControllerGui" testclass="TransactionController" testname="Order Flow" enabled="true">
          <boolProp name="TransactionController.includeTimers">false</boolProp>
          <boolProp name="TransactionController.parent">true</boolProp>
        </TransactionController>
        <hashTree>
          <HTTPSamplerProxy guiclass="HttpTestSampleGui" testclass="HTTPSamplerProxy" testname="POST /api/orders" enabled="true">
            <boolProp name="HTTPSampler.postBodyRaw">true</boolProp>
            <stringProp name="HTTPSampler.arguments">
              <elementProp name="" elementType="HTTPArgument">
                <stringProp name="Argument.value">{"product_id":123,"quantity":1}</stringProp>
              </elementProp>
            </stringProp>
            <stringProp name="HTTPSampler.domain">${{BASE_URL}}</stringProp>
            <stringProp name="HTTPSampler.port">443</stringProp>
            <stringProp name="HTTPSampler.protocol">https</stringProp>
            <stringProp name="HTTPSampler.path">/api/orders</stringProp>
            <stringProp name="HTTPSampler.method">POST</stringProp>
            <stringProp name="HTTPSampler.connectTimeout">5000</stringProp>
            <stringProp name="HTTPSampler.responseTimeout">30000</stringProp>
            <elementProp name="HTTPsampler.HeaderManager" elementType="HeaderManager" testname="HTTP Header Manager" enabled="true">
              <collectionProp name="HeaderManager.headers">
                <elementProp name="Authorization" elementType="Header">
                  <stringProp name="Header.name">Authorization</stringProp>
                  <stringProp name="Header.value">Bearer ${{token}}</stringProp>
                </elementProp>
              </collectionProp>
            </elementProp>
          </HTTPSamplerProxy>
          <hashTree>
            <ResponseAssertion guiclass="ResponseAssertionGui" testclass="ResponseAssertion" testname="Verify Create Order" enabled="true">
              <collectionProp name="Asserion.test_strings">
                <stringProp name="0">"code":0</stringProp>
              </collectionProp>
              <stringProp name="Assertion.test_field">Assertion.response_data</stringProp>
              <intProp name="Assertion.test_type">2</intProp>
            </ResponseAssertion>
            <hashTree/>
          </hashTree>
        </hashTree>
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
              <responseData>false</responseData>
              <samplerData>false</samplerData>
              <xml>false</xml>
              <fieldNames>true</fieldNames>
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
</jmeterTestPlan>
```

请根据需求描述生成完整的多接口 JMX 文件，确保包含所有 5 个步骤的组件及接口间变量传递逻辑。直接输出 XML 内容："""
