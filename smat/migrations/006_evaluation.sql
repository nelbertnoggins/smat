CREATE TABLE IF NOT EXISTS evaluations (
    run_id CHAR(32) PRIMARY KEY,
    task VARCHAR(32) NOT NULL,
    variant VARCHAR(16) NOT NULL,
    FOREIGN KEY (run_id) REFERENCES runs(run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS submissions (
    run_id CHAR(32) NOT NULL,
    branch CHAR(32) NOT NULL,
    version INT NOT NULL,
    author CHAR(32) NOT NULL,
    source TEXT NOT NULL,
    PRIMARY KEY (run_id,branch,version),
    FOREIGN KEY (run_id,author) REFERENCES members(run_id,member_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
