CREATE TABLE IF NOT EXISTS budgets (
    run_id CHAR(32) PRIMARY KEY,
    max_tokens BIGINT NOT NULL,
    max_microusd BIGINT NOT NULL,
    input_rate INT NOT NULL,
    output_rate INT NOT NULL,
    CHECK (max_tokens > 0 AND max_microusd > 0 AND input_rate >= 0 AND output_rate >= 0),
    FOREIGN KEY (run_id) REFERENCES runs(run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS model_attempts (
    run_id CHAR(32) NOT NULL,
    attempt_id CHAR(32) NOT NULL,
    member_id CHAR(32) NOT NULL,
    admitted_ms BIGINT NOT NULL,
    input_bound INT NOT NULL,
    output_bound INT NOT NULL,
    input_tokens INT,
    output_tokens INT,
    state VARCHAR(16) NOT NULL,
    PRIMARY KEY (run_id,attempt_id),
    FOREIGN KEY (run_id,member_id) REFERENCES members(run_id,member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS urgent_notices (
    seq BIGINT PRIMARY KEY,
    run_id CHAR(32) NOT NULL,
    recipient CHAR(32) NOT NULL,
    offered_epoch BIGINT,
    request_id CHAR(32),
    UNIQUE (run_id,recipient,offered_epoch,request_id),
    FOREIGN KEY (seq) REFERENCES inbox(seq),
    FOREIGN KEY (run_id,recipient) REFERENCES members(run_id,member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS fake_sessions (
    run_id CHAR(32) NOT NULL,
    member_id CHAR(32) NOT NULL,
    history MEDIUMTEXT NOT NULL,
    PRIMARY KEY (run_id,member_id),
    FOREIGN KEY (run_id,member_id) REFERENCES members(run_id,member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
