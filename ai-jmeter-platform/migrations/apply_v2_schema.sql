-- Apply V2 Schema Migration
-- This script should be run after the existing schema is in place

-- Use the existing database
USE jmeter_ai_platform;

-- Create the new tables from schema_v2.sql
-- (This assumes schema_v2.sql has been reviewed and approved)

-- Source the V2 schema file
SOURCE ./database/schema_v2.sql;

-- Verify that all new tables exist
SHOW TABLES LIKE 'script_templates';
SHOW TABLES LIKE 'script_versions';
SHOW TABLES LIKE 'test_suites';
SHOW TABLES LIKE 'suite_scripts';
SHOW TABLES LIKE 'test_executions';
SHOW TABLES LIKE 'execution_results';

-- Update existing test_tasks table to include 'stalled' status
-- (This should already be done in schema.sql, but included here for completeness)
ALTER TABLE test_tasks 
MODIFY COLUMN status VARCHAR(20) DEFAULT 'pending' COMMENT '状态: pending/validating/running/analyzing/reporting/completed/failed/stopped/stalled';

-- Create indexes for better performance on new tables
CREATE INDEX idx_script_templates_created_by ON script_templates(created_by);
CREATE INDEX idx_script_versions_template_id ON script_versions(template_id);
CREATE INDEX idx_test_suites_created_by ON test_suites(created_by);
CREATE INDEX idx_test_executions_status ON test_executions(status);
CREATE INDEX idx_execution_results_status ON execution_results(status);

-- Add foreign key constraints (optional, can be added after data migration)
-- ALTER TABLE script_versions ADD CONSTRAINT fk_script_versions_template 
--     FOREIGN KEY (template_id) REFERENCES script_templates(template_id) ON DELETE CASCADE;
-- ALTER TABLE suite_scripts ADD CONSTRAINT fk_suite_scripts_suite 
--     FOREIGN KEY (suite_id) REFERENCES test_suites(suite_id) ON DELETE CASCADE;
-- ALTER TABLE suite_scripts ADD CONSTRAINT fk_suite_scripts_version 
--     FOREIGN KEY (version_id) REFERENCES script_versions(version_id) ON DELETE CASCADE;
-- ALTER TABLE test_executions ADD CONSTRAINT fk_test_executions_suite 
--     FOREIGN KEY (suite_id) REFERENCES test_suites(suite_id) ON DELETE SET NULL;
-- ALTER TABLE test_executions ADD CONSTRAINT fk_test_executions_version 
--     FOREIGN KEY (version_id) REFERENCES script_versions(version_id) ON DELETE SET NULL;
-- ALTER TABLE execution_results ADD CONSTRAINT fk_execution_results_execution 
--     FOREIGN KEY (execution_id) REFERENCES test_executions(execution_id) ON DELETE CASCADE;
-- ALTER TABLE execution_results ADD CONSTRAINT fk_execution_results_version 
--     FOREIGN KEY (version_id) REFERENCES script_versions(version_id) ON DELETE SET NULL;

SELECT 'V2 Schema applied successfully!' as message;
