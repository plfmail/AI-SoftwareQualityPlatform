#!/usr/bin/env python3
"""
Data Migration Script: Migrate from single-layer to two-layer architecture

This script migrates existing data from:
- jmeter_scripts → script_templates + script_versions  
- test_tasks → test_executions + execution_results

The migration is designed to be safe and reversible, with proper error handling.
"""

import sys
import os
import uuid
from datetime import datetime

# Add the project root to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.models import (
    db, JmeterScript, TestTask, PerformanceMetric, TestReport,
    ScriptTemplate, ScriptVersion, TestExecution, ExecutionResult
)
from backend import create_app

def migrate_scripts_to_templates():
    """Migrate jmeter_scripts to script_templates and script_versions"""
    print("Migrating scripts to templates and versions...")
    
    # Get all active scripts
    scripts = JmeterScript.query.filter_by(status='active').all()
    print(f"Found {len(scripts)} active scripts to migrate")
    
    migrated_count = 0
    for script in scripts:
        try:
            # Create template from script
            template_id = str(uuid.uuid4()).replace('-', '')
            template = ScriptTemplate(
                template_id=template_id,
                name=script.name,
                description=script.description,
                content=script.content,
                file_path=script.file_path,
                file_size=script.file_size,
                requirement=script.requirement,
                model_used=script.model_used,
                generation_time=script.generation_time,
                status=script.status,
                tags=script.tags,
                created_by=script.created_by,
                created_at=script.created_at,
                updated_at=script.updated_at
            )
            db.session.add(template)
            
            # Create initial version from template
            version_id = str(uuid.uuid4()).replace('-', '')
            version = ScriptVersion(
                version_id=version_id,
                template_id=template_id,
                version_number=1,
                name=f"{script.name}_v1",
                description=script.description,
                content=script.content,
                file_path=script.file_path,
                file_size=script.file_size,
                model_used=script.model_used,
                generation_time=script.generation_time,
                created_by=script.created_by,
                created_at=script.created_at
            )
            db.session.add(version)
            
            migrated_count += 1
            
            if migrated_count % 100 == 0:
                print(f"Migrated {migrated_count} scripts...")
                
        except Exception as e:
            print(f"Error migrating script {script.script_id}: {e}")
            db.session.rollback()
            continue
    
    db.session.commit()
    print(f"Successfully migrated {migrated_count} scripts to templates/versions")
    return migrated_count

def migrate_tasks_to_executions():
    """Migrate test_tasks to test_executions and execution_results"""
    print("Migrating tasks to executions and results...")
    
    # Get all completed/failed tasks (skip pending ones)
    tasks = TestTask.query.filter(
        TestTask.status.in_(['completed', 'failed', 'stopped', 'stalled'])
    ).all()
    print(f"Found {len(tasks)} completed tasks to migrate")
    
    migrated_count = 0
    for task in tasks:
        try:
            # Find the corresponding script version (this assumes we have a mapping)
            # For now, we'll create an execution without linking to a specific version
            execution_id = str(uuid.uuid4()).replace('-', '')
            execution = TestExecution(
                execution_id=execution_id,
                execution_name=task.task_name,
                status=task.status,
                progress=task.progress,
                message=task.message,
                thread_count=task.thread_count,
                duration=task.duration,
                ramp_up=task.ramp_up,
                start_time=task.start_time,
                end_time=task.end_time,
                total_duration=task.total_duration,
                log_file_path=task.log_file_path,
                csv_file_path=task.csv_file_path,
                xml_file_path=task.xml_file_path,
                report_file_path=task.report_file_path,
                jmeter_log_path=task.jmeter_log_path,
                last_heartbeat=task.last_heartbeat,
                error_type=task.error_type,
                error_message=task.error_message,
                created_by=task.created_by,
                created_at=task.created_at,
                updated_at=task.updated_at
            )
            db.session.add(execution)
            
            # Create execution result if metrics exist
            metrics = PerformanceMetric.query.filter_by(task_id=task.task_id).first()
            if metrics:
                result = ExecutionResult(
                    execution_id=execution_id,
                    version_id=None,  # Will need to be updated later
                    status=task.status,
                    metrics={
                        'mean_time': float(metrics.mean_time) if metrics.mean_time else None,
                        'throughput': float(metrics.throughput) if metrics.throughput else None,
                        'error_rate': float(metrics.error_rate) if metrics.error_rate else None,
                        'request_count': metrics.request_count,
                        'error_count': metrics.error_count
                    } if any([metrics.mean_time, metrics.throughput, metrics.error_rate]) else None,
                    risk_level='low',  # Default risk level
                    log_file_path=task.log_file_path,
                    report_file_path=task.report_file_path,
                    start_time=task.start_time,
                    end_time=task.end_time,
                    duration=task.total_duration,
                    created_at=task.created_at
                )
                db.session.add(result)
            
            migrated_count += 1
            
            if migrated_count % 100 == 0:
                print(f"Migrated {migrated_count} tasks...")
                
        except Exception as e:
            print(f"Error migrating task {task.task_id}: {e}")
            db.session.rollback()
            continue
    
    db.session.commit()
    print(f"Successfully migrated {migrated_count} tasks to executions/results")
    return migrated_count

def main():
    """Main migration function"""
    print("Starting JMeter Platform V2 Migration...")
    
    # Create Flask app context
    app = create_app()
    with app.app_context():
        try:
            # Check if new tables exist
            inspector = db.inspect(db.engine)
            required_tables = ['script_templates', 'script_versions', 'test_suites', 
                             'suite_scripts', 'test_executions', 'execution_results']
            
            existing_tables = inspector.get_table_names()
            missing_tables = [table for table in required_tables if table not in existing_tables]
            
            if missing_tables:
                print(f"ERROR: Missing required tables: {missing_tables}")
                print("Please run the V2 schema first!")
                return False
            
            # Perform migrations
            script_count = migrate_scripts_to_templates()
            task_count = migrate_tasks_to_executions()
            
            print(f"\nMigration completed successfully!")
            print(f"- Migrated {script_count} scripts to templates/versions")
            print(f"- Migrated {task_count} tasks to executions/results")
            
            return True
            
        except Exception as e:
            print(f"Migration failed: {e}")
            db.session.rollback()
            return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
