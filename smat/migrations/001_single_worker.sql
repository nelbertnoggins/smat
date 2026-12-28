CREATE TABLE IF NOT EXISTS runs (
    run_id CHAR(32) PRIMARY KEY,
    goal TEXT NOT NULL,
    revision VARCHAR(64) NOT NULL,
    runtime VARCHAR(128) NOT NULL,
    provider VARCHAR(32) NOT NULL,
    model VARCHAR(64) NOT NULL,
    prompt_limit INT NOT NULL,
    output_limit INT NOT NULL,
    state VARCHAR(20) NOT NULL,
    created_ms BIGINT NOT NULL,
    deadline_ms BIGINT NOT NULL,
    max_calls INT NOT NULL,
    model_calls INT NOT NULL DEFAULT 0,
    stop_reason VARCHAR(32),
    answer TEXT,
    CHECK (deadline_ms > created_ms AND max_calls > 0 AND model_calls <= max_calls)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS members (
    run_id CHAR(32) NOT NULL,
    member_id CHAR(32) NOT NULL,
    state VARCHAR(20) NOT NULL,
    lease_epoch BIGINT NOT NULL DEFAULT 0,
    lease_hash BINARY(32) UNIQUE,
    expires_ms BIGINT,
    container_id VARCHAR(128),
    session_id VARCHAR(128),
    PRIMARY KEY (run_id, member_id),
    FOREIGN KEY (run_id) REFERENCES runs(run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS notes (
    seq BIGINT AUTO_INCREMENT PRIMARY KEY,
    run_id CHAR(32) NOT NULL,
    note_id CHAR(32) NOT NULL,
    author CHAR(32) NOT NULL,
    owner CHAR(32),
    type VARCHAR(24) NOT NULL,
    content TEXT NOT NULL,
    detail TEXT,
    version INT NOT NULL,
    state VARCHAR(16) NOT NULL,
    UNIQUE (run_id, note_id),
    INDEX current_notes (run_id, state, seq),
    FOREIGN KEY (run_id, author) REFERENCES members(run_id, member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS revisions (
    run_id CHAR(32) NOT NULL,
    note_id CHAR(32) NOT NULL,
    version INT NOT NULL,
    editor CHAR(32),
    cause VARCHAR(24) NOT NULL,
    at_ms BIGINT NOT NULL,
    content TEXT NOT NULL,
    detail TEXT,
    PRIMARY KEY (run_id, note_id, version),
    FOREIGN KEY (run_id, note_id) REFERENCES notes(run_id, note_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS receipts (
    run_id CHAR(32) NOT NULL,
    member_id CHAR(32) NOT NULL,
    request_id CHAR(32) NOT NULL,
    operation VARCHAR(24) NOT NULL,
    args_hash BINARY(32) NOT NULL,
    response JSON NOT NULL,
    PRIMARY KEY (run_id, member_id, request_id),
    FOREIGN KEY (run_id, member_id) REFERENCES members(run_id, member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS events (
    seq BIGINT AUTO_INCREMENT PRIMARY KEY,
    run_id CHAR(32) NOT NULL,
    member_id CHAR(32),
    at_ms BIGINT NOT NULL,
    action VARCHAR(32) NOT NULL,
    outcome VARCHAR(32) NOT NULL,
    request_id CHAR(32),
    INDEX timeline (run_id, seq),
    FOREIGN KEY (run_id) REFERENCES runs(run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
