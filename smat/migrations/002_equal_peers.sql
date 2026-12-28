CREATE TABLE IF NOT EXISTS team_limits (
    run_id CHAR(32) PRIMARY KEY,
    initial_count INT NOT NULL,
    concurrent_limit INT NOT NULL,
    cumulative_limit INT NOT NULL,
    CHECK (initial_count >= 1 AND initial_count <= concurrent_limit AND concurrent_limit <= cumulative_limit),
    FOREIGN KEY (run_id) REFERENCES runs(run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS admissions (
    seq BIGINT AUTO_INCREMENT PRIMARY KEY,
    run_id CHAR(32) NOT NULL,
    member_id CHAR(32) NOT NULL,
    recruiter CHAR(32),
    operation_id CHAR(32) NOT NULL,
    context_mode VARCHAR(8) NOT NULL,
    outcome VARCHAR(24) NOT NULL DEFAULT 'provisioning',
    UNIQUE (run_id,member_id),
    UNIQUE (run_id,operation_id),
    FOREIGN KEY (run_id,member_id) REFERENCES members(run_id,member_id),
    FOREIGN KEY (run_id,recruiter) REFERENCES members(run_id,member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS inbox (
    seq BIGINT AUTO_INCREMENT PRIMARY KEY,
    run_id CHAR(32) NOT NULL,
    recipient CHAR(32) NOT NULL,
    event_id CHAR(32) NOT NULL,
    sender CHAR(32),
    kind VARCHAR(24) NOT NULL,
    body MEDIUMTEXT NOT NULL,
    batch_id CHAR(36) UNIQUE,
    delivery_epoch BIGINT,
    completed_ms BIGINT,
    UNIQUE (run_id,recipient,event_id),
    INDEX pending (run_id,recipient,completed_ms,seq),
    FOREIGN KEY (run_id,recipient) REFERENCES members(run_id,member_id),
    FOREIGN KEY (run_id,sender) REFERENCES members(run_id,member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS approved_history (
    seq BIGINT AUTO_INCREMENT PRIMARY KEY,
    run_id CHAR(32) NOT NULL,
    member_id CHAR(32) NOT NULL,
    role VARCHAR(16) NOT NULL,
    content MEDIUMTEXT NOT NULL,
    INDEX prefix (run_id,member_id,seq),
    FOREIGN KEY (run_id,member_id) REFERENCES members(run_id,member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
