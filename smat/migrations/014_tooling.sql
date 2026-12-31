CREATE TABLE IF NOT EXISTS run_tooling (
    run_id CHAR(32) PRIMARY KEY,
    grants_json JSON NOT NULL,
    FOREIGN KEY (run_id) REFERENCES workbenches(run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT INTO run_tooling(run_id,grants_json)
SELECT w.run_id, JSON_OBJECT() FROM workbenches w
LEFT JOIN run_tooling t USING(run_id) WHERE t.run_id IS NULL;

CREATE TABLE IF NOT EXISTS tool_requests (
    run_id CHAR(32) NOT NULL,
    job_id CHAR(32) NOT NULL,
    operation VARCHAR(16) NOT NULL,
    parameters JSON NOT NULL,
    reserved_bytes INT UNSIGNED NOT NULL,
    PRIMARY KEY (run_id,job_id),
    FOREIGN KEY (run_id,job_id) REFERENCES command_jobs(run_id,job_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
