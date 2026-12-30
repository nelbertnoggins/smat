CREATE TABLE IF NOT EXISTS workbenches (
    run_id CHAR(32) PRIMARY KEY,
    layout VARCHAR(16) NOT NULL,
    runner VARCHAR(72),
    network VARCHAR(16) NOT NULL,
    integrated_tree VARCHAR(64) NOT NULL,
    FOREIGN KEY (run_id) REFERENCES task_runs(run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS drafts (
    run_id CHAR(32) NOT NULL,
    space VARCHAR(32) NOT NULL,
    head VARCHAR(64) NOT NULL,
    base_tree VARCHAR(64) NOT NULL,
    tree_id VARCHAR(64) NOT NULL,
    PRIMARY KEY (run_id,space),
    FOREIGN KEY (run_id) REFERENCES workbenches(run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS command_jobs (
    seq BIGINT AUTO_INCREMENT PRIMARY KEY,
    run_id CHAR(32) NOT NULL,
    job_id CHAR(32) NOT NULL,
    owner_id CHAR(32) NOT NULL,
    space VARCHAR(32) NOT NULL,
    head VARCHAR(64) NOT NULL,
    tree_id VARCHAR(64) NOT NULL,
    command TEXT NOT NULL,
    cwd VARCHAR(256) NOT NULL,
    seconds INT NOT NULL,
    capture BOOLEAN NOT NULL,
    state VARCHAR(16) NOT NULL,
    result JSON,
    UNIQUE (run_id,job_id),
    FOREIGN KEY (run_id,owner_id) REFERENCES members(run_id,member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
