-- Migration: 为 test_tasks 表添加 run_counter 字段
-- 说明: 替代从文件名反解析计数器的脆弱方案，计数器作为 DB 字段持久化
-- 日期: 2026-06-20

ALTER TABLE test_tasks ADD COLUMN run_counter INT DEFAULT 0 COMMENT '当日运行序号（同名任务自增，替代文件名解析）';

-- 为现有数据回填计数器（从文件名反解析，兼容历史数据）
-- 仅对当日有报告文件路径的记录执行
UPDATE test_tasks t
JOIN (
    SELECT id, task_name,
        CAST(
            SUBSTRING_INDEX(
                SUBSTRING_INDEX(REPLACE(SUBSTRING_INDEX(report_file_path, '/', -1), '.html', ''), '_', -2),
                '_', 1
            ) AS UNSIGNED
        ) AS parsed_counter
    FROM test_tasks
    WHERE report_file_path IS NOT NULL
        AND report_file_path LIKE '%report.html'
) AS parsed ON t.id = parsed.id
SET t.run_counter = parsed.parsed_counter
WHERE t.run_counter = 0 AND parsed.parsed_counter > 0;

-- 索引：加速当日同名任务最大计数器查询
CREATE INDEX idx_test_tasks_name_date ON test_tasks(task_name, start_time);
