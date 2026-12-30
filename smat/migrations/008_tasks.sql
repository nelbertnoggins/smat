-- A carried note has no local author. Historical attribution stays in its original run.
ALTER TABLE notes MODIFY author CHAR(32) NULL;

CREATE TABLE IF NOT EXISTS task_runs (
    seq BIGINT AUTO_INCREMENT PRIMARY KEY,
    task_id CHAR(32) NOT NULL,
    run_id CHAR(32) UNIQUE NOT NULL,
    previous_run CHAR(32) UNIQUE,
    kind VARCHAR(16) NOT NULL,
    identity_hash CHAR(64) NOT NULL,
    source_revision VARCHAR(64) NOT NULL,
    integrated VARCHAR(64) NOT NULL,
    allow_output BOOLEAN NOT NULL,
    INDEX lineage (task_id,seq),
    FOREIGN KEY (task_id) REFERENCES runs(run_id),
    FOREIGN KEY (run_id) REFERENCES runs(run_id),
    FOREIGN KEY (previous_run) REFERENCES runs(run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS task_branches (
    run_id CHAR(32) NOT NULL,
    member_id CHAR(32) NOT NULL,
    tip VARCHAR(64) NOT NULL,
    PRIMARY KEY (run_id,member_id),
    FOREIGN KEY (run_id,member_id) REFERENCES members(run_id,member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS artifacts (
    task_id CHAR(32) NOT NULL,
    name VARCHAR(96) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    version INT NOT NULL,
    run_id CHAR(32) NOT NULL,
    author CHAR(32) NOT NULL,
    content MEDIUMTEXT NOT NULL,
    sources JSON NOT NULL,
    sha256 CHAR(64) NOT NULL,
    PRIMARY KEY (task_id,name,version),
    INDEX publications (run_id,author),
    FOREIGN KEY (run_id,author) REFERENCES members(run_id,member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS board_readers (
    run_id CHAR(32) NOT NULL,
    note_id CHAR(32) NOT NULL,
    member_id CHAR(32) NOT NULL,
    PRIMARY KEY (run_id,note_id,member_id),
    FOREIGN KEY (run_id,note_id) REFERENCES notes(run_id,note_id),
    FOREIGN KEY (run_id,member_id) REFERENCES members(run_id,member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
