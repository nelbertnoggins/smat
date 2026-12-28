CREATE TABLE IF NOT EXISTS retirements (
    run_id CHAR(32) NOT NULL,
    member_id CHAR(32) NOT NULL,
    request_id CHAR(32) NOT NULL,
    reason TEXT,
    requested_ms BIGINT NOT NULL,
    retired_ms BIGINT,
    PRIMARY KEY (run_id,member_id),
    FOREIGN KEY (run_id,member_id) REFERENCES members(run_id,member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
