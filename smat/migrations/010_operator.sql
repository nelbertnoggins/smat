CREATE TABLE IF NOT EXISTS operator_briefs (
    run_id CHAR(32) PRIMARY KEY,
    scope TEXT NOT NULL,
    constraints_text TEXT NOT NULL,
    approval VARCHAR(16) NOT NULL,
    FOREIGN KEY (run_id) REFERENCES task_runs(run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS operator_reports (
    run_id CHAR(32) NOT NULL,
    report_id CHAR(32) NOT NULL,
    member_id CHAR(32) NOT NULL,
    category VARCHAR(16) NOT NULL,
    content TEXT NOT NULL,
    answer_event CHAR(32),
    PRIMARY KEY (run_id,report_id),
    FOREIGN KEY (run_id,member_id) REFERENCES members(run_id,member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
