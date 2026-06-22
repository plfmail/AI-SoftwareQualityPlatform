#!/usr/bin/env python3
"""
V3 三层架构数据库迁移工具
支持两种模式：
  --dry-run  只打印 SQL，不执行
  --apply    执行迁移（db.create_all + ALTER TABLE）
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
        # Step 1: 建新表
        print("[1/2] Creating new tables...")
        if dry_run:
            print("  [DRY] Would run db.create_all()")
        else:
            db.create_all()
            print("  Done.")

        # Step 2: ALTER TABLE 已有表
        print("[2/2] ALTER TABLE for existing tables...")
        alters = [
            # jmeter_scripts
            "ALTER TABLE jmeter_scripts ADD COLUMN project_id BIGINT DEFAULT NULL COMMENT '所属项目'",
            "ALTER TABLE jmeter_scripts ADD COLUMN environment_id BIGINT DEFAULT NULL COMMENT '默认执行环境'",
            # test_tasks
            "ALTER TABLE test_tasks MODIFY COLUMN script_id VARCHAR(64) NULL COMMENT '单脚本ID'",
            "ALTER TABLE test_tasks ADD COLUMN suite_id BIGINT DEFAULT NULL COMMENT '套件'",
            "ALTER TABLE test_tasks ADD COLUMN environment_id BIGINT DEFAULT NULL COMMENT '执行环境'",
        ]
        for sql in alters:
            try:
                if dry_run:
                    print(f"  [DRY] {sql}")
                else:
                    db.session.execute(db.text(sql))
                    print(f"  OK: {sql[:60]}...")
            except Exception as e:
                err = str(e)
                if 'Duplicate column' in err or 'already exists' in err.lower():
                    print(f"  SKIP (already exists): {sql[:60]}...")
                elif 'ALREADY_EXISTS' in err.upper():
                    print(f"  SKIP (already exists): {sql[:60]}...")
                else:
                    print(f"  WARN: {sql[:60]}... → {err}")

        if not dry_run:
            db.session.commit()
            print("\nMigration complete.")

if __name__ == '__main__':
    dry = '--dry-run' in sys.argv
    run_migration(dry_run=dry)
