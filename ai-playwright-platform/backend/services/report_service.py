
import os
from datetime import datetime
from config import Config

class ReportService:
    """报告生成服务"""

    def generate_html_report(self, html_table, ai_report, output_path, test_name="Playwright Test Report"):
        """
        生成 HTML 性能测试报告

        参数:
            html_table (str): HTML 表格数据
            ai_report (str): AI 分析报告
            output_path (str): 输出文件路径
            test_name (str): 测试名称
        """
        html_template = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{test_name} - Playwright AI 测试报告</title>
    <style>
        :root {{
            --primary-color: #1890ff;
            --success-color: #52c41a;
            --warning-color: #faad14;
            --error-color: #f5222d;
            --bg-color: #f0f2f5;
            --card-bg: #ffffff;
            --text-primary: #262626;
            --text-secondary: #595959;
            --border-color: #d9d9d9;
        }}

        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}

        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Hiragino Sans GB',
                'Microsoft YaHei', 'Helvetica Neue', Helvetica, Arial, sans-serif;
            background-color: var(--bg-color);
            color: var(--text-primary);
            line-height: 1.6;
        }}

        .container {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 24px;
        }}

        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 40px 24px;
            border-radius: 12px;
            margin-bottom: 24px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.1);
        }}

        .header h1 {{
            font-size: 28px;
            margin-bottom: 8px;
        }}

        .header .meta {{
            opacity: 0.9;
            font-size: 14px;
        }}

        .card {{
            background: var(--card-bg);
            border-radius: 8px;
            padding: 24px;
            margin-bottom: 24px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.06);
            border: 1px solid var(--border-color);
        }}

        .card-title {{
            font-size: 18px;
            font-weight: 600;
            margin-bottom: 16px;
            padding-bottom: 12px;
            border-bottom: 2px solid var(--primary-color);
            display: flex;
            align-items: center;
            gap: 8px;
        }}

        .card-title::before {{
            content: '';
            width: 4px;
            height: 20px;
            background: var(--primary-color);
            border-radius: 2px;
        }}

        .metrics-table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 16px;
        }}

        .metrics-table th {{
            background: #fafafa;
            padding: 12px;
            text-align: left;
            font-weight: 600;
            border-bottom: 2px solid var(--border-color);
            color: var(--text-primary);
        }}

        .metrics-table td {{
            padding: 12px;
            border-bottom: 1px solid #f0f0f0;
        }}

        .metrics-table tr:hover {{
            background: #f5f5f5;
        }}

        .metrics-table .name-cell {{
            font-weight: 500;
            color: var(--primary-color);
        }}

        .ai-report {{
            background: #f6ffed;
            border: 1px solid #b7eb8f;
            border-radius: 8px;
            padding: 20px;
            line-height: 1.8;
        }}

        .ai-report h3 {{
            color: #389e0d;
            margin-bottom: 12px;
        }}

        .ai-report ul {{
            margin-left: 20px;
            margin-bottom: 12px;
        }}

        .ai-report li {{
            margin-bottom: 6px;
        }}

        .status-badge {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: 500;
        }}

        .status-success {{
            background: #f6ffed;
            color: #52c41a;
            border: 1px solid #b7eb8f;
        }}

        .status-warning {{
            background: #fffbe6;
            color: #faad14;
            border: 1px solid #ffe58f;
        }}

        .status-error {{
            background: #fff2f0;
            color: #f5222d;
            border: 1px solid #ffccc7;
        }}

        .summary-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 16px;
            margin-bottom: 24px;
        }}

        .summary-item {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            border-radius: 8px;
            text-align: center;
        }}

        .summary-item .value {{
            font-size: 32px;
            font-weight: 700;
            margin-bottom: 4px;
        }}

        .summary-item .label {{
            font-size: 14px;
            opacity: 0.9;
        }}

        .footer {{
            text-align: center;
            padding: 24px;
            color: var(--text-secondary);
            font-size: 12px;
        }}

        @media print {{
            .container {{
                padding: 0;
            }}
            .card {{
                break-inside: avoid;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🚀 {test_name}</h1>
            <div class="meta">
                <span>生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</span> | 
                <span>工具: Playwright AI Test Platform</span> |
                <span class="status-badge status-success">测试完成</span>
            </div>
        </div>

        <div class="card">
            <div class="card-title">📊 性能指标概览</div>
            {html_table}
        </div>

        <div class="card">
            <div class="card-title">🤖 AI 智能分析报告</div>
            <div class="ai-report">
                {ai_report.replace(chr(10), '<br>').replace('  ', '&nbsp;&nbsp;')}
            </div>
        </div>

        <div class="footer">
            <p>Generated by Playwright AI Test Platform | Powered by OpenAI</p>
            <p>© 2026 All Rights Reserved</p>
        </div>
    </div>
</body>
</html>"""

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_template)

        return output_path
