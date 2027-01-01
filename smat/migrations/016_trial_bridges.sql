CREATE TABLE IF NOT EXISTS trial_bridges (
    run_id CHAR(32) PRIMARY KEY,
    bridge CHAR(64) NOT NULL,
    FOREIGN KEY (run_id) REFERENCES workbenches(run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
