#!/usr/bin/env python3
import sys
import os

# 添加项目路径
sys.path.append('/opt/jmeter-ai-platform/backend')

from models import SystemConfig, db
from app import app

def update_config():
    with app.app_context():
        # 更新模型配置
        model_config = SystemConfig.query.filter_by(config_key='openai_model').first()
        if model_config:
            model_config.config_value = 'qwen-plus'
            print(f"更新模型配置: {model_config.config_key} = {model_config.config_value}")
        else:
            # 如果不存在，创建新的配置
            model_config = SystemConfig(
                config_key='openai_model',
                config_value='qwen-plus',
                config_type='string',
                config_desc='AI模型名称',
                config_category='ai'
            )
            db.session.add(model_config)
            print(f"创建模型配置: {model_config.config_key} = {model_config.config_value}")
        
        # 更新API密钥
        api_key_config = SystemConfig.query.filter_by(config_key='openai_api_key').first()
        if api_key_config:
            api_key_config.config_value = 'your-openai-api-key-here'
            print(f"更新API密钥: {api_key_config.config_key} = {api_key_config.config_value}")
        
        # 更新基础URL
        base_url_config = SystemConfig.query.filter_by(config_key='openai_base_url').first()
        if base_url_config:
            base_url_config.config_value = 'https://dashscope.aliyuncs.com/compatible-mode/v1'
            print(f"更新基础URL: {base_url_config.config_key} = {base_url_config.config_value}")
        
        # 提交更改
        db.session.commit()
        print("数据库配置更新完成")

if __name__ == "__main__":
    update_config()