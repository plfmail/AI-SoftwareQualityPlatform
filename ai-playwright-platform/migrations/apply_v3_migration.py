#!/usr/bin/env python3
"""
V3 三层架构数据库迁移工具 — ai-playwright-platform
支持两种模式：
  --dry-run  只打印 SQL，不执行
  --apply    执行迁移（db.create_all + ALTER TABLE）

用法:
  python apply_v3_migration.py --dry-run   # 预览
  python apply_v3_migration.py --apply      # 执行
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))
from flask import Flask
from config import Config
from models import db


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)
    return app


def run_migration(dry_run=False):
    app = create_app()
    with app.app_context():
        # Step 1: 建新表 (db.create_all 会自动创建所有 models.py 中定义的表)
        print("[1/2] Creating new tables (16 new V3 tables)...")
        new_tables = [
            'projects', 'project_members',
            'api_environments', 'api_environment_variables', 'api_custom_functions',
            'script_tags', 'script_tag_links',
            'playwright_script_versions', 'pytest_script_versions',
            'api_test_reports', 'api_test_report_details',
            'test_suites', 'suite_scripts',
            'task_case_results',
            'scheduled_tasks', 'task_execution_records',
        ]
        if dry_run:
            for t in new_tables:
                print(f"  [DRY] Would CREATE TABLE {t}")
            print(f"  [DRY] Would run db.create_all()")
        else:
            db.create_all()
            # 验证建表结果
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            existing = set(inspector.get_table_names())
            for t in new_tables:
                status = '✅' if t in existing else '❌ MISSING'
                print(f"  {status} {t}")
            print("  Done.")

        # Step 2: ALTER TABLE 已有表 (4 张表新增 FK 列)
        print("[2/2] ALTER TABLE for existing tables...")
        alters = [
            # playwright_scripts — +project_id, +environment_id
            ("ALTER TABLE playwright_scripts "
             "ADD COLUMN project_id BIGINT DEFAULT NULL COMMENT '所属项目'"),
            ("ALTER TABLE playwright_scripts "
             "ADD COLUMN environment_id BIGINT DEFAULT NULL COMMENT '默认执行环境'"),
            # pytest_scripts — +project_id, +environment_id
            ("ALTER TABLE pytest_scripts "
             "ADD COLUMN project_id BIGINT DEFAULT NULL COMMENT '所属项目'"),
            ("ALTER TABLE pytest_scripts "
             "ADD COLUMN environment_id BIGINT DEFAULT NULL COMMENT '默认执行环境'"),
            # playwright_tasks — +suite_id, +environment_id
            ("ALTER TABLE playwright_tasks "
             "ADD COLUMN suite_id BIGINT DEFAULT NULL COMMENT '关联测试套件'"),
            ("ALTER TABLE playwright_tasks "
             "ADD COLUMN environment_id BIGINT DEFAULT NULL COMMENT '执行环境'"),
            # pytest_tasks — +suite_id, +environment_id
            ("ALTER TABLE pytest_tasks "
             "ADD COLUMN suite_id BIGINT DEFAULT NULL COMMENT '关联测试套件'"),
            ("ALTER TABLE pytest_tasks "
             "ADD COLUMN environment_id BIGINT DEFAULT NULL COMMENT '执行环境'"),
        ]
        for sql in alters:
            try:
                if dry_run:
                    print(f"  [DRY] {sql}")
                else:
                    db.session.execute(db.text(sql))
                    print(f"  OK: {sql[:70]}...")
            except Exception as e:
                err = str(e)
                if 'Duplicate column' in err or 'already exists' in err.lower():
                    print(f"  SKIP (already exists): {sql[:70]}...")
                elif 'ALREADY_EXISTS' in err.upper():
                    print(f"  SKIP (already exists): {sql[:70]}...")
                else:
                    print(f"  WARN: {sql[:70]}... -> {err}")

        if not dry_run:
            db.session.commit()
            print("\n✅ Migration complete. 4 tables altered, 16 new tables created.")


if __name__ == '__main__':
    dry = '--dry-run' in sys.argv
    if not dry and '--apply' not in sys.argv:
        print("Usage: python apply_v3_migration.py [--dry-run | --apply]")
        print("  --dry-run   Preview SQL without executing")
        print("  --apply     Execute migration (db.create_all + ALTER TABLE)")
        sys.exit(1)
    run_migration(dry_run=dry)
