CREATE TABLE IF NOT EXISTS run_sources (
    run_id CHAR(32) PRIMARY KEY,
    access_mode VARCHAR(16) NOT NULL,
    snapshots JSON NOT NULL,
    FOREIGN KEY (run_id) REFERENCES task_runs(run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS github_actions (
    run_id CHAR(32) NOT NULL,
    operation VARCHAR(16) NOT NULL,
    approval CHAR(64) NOT NULL,
    state VARCHAR(16) NOT NULL,
    url VARCHAR(512),
    PRIMARY KEY (run_id,operation),
    FOREIGN KEY (run_id) REFERENCES task_runs(run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
