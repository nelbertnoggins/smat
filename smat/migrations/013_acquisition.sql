CREATE TABLE IF NOT EXISTS run_acquisition (
    run_id CHAR(32) PRIMARY KEY,
    filters JSON NOT NULL,
    FOREIGN KEY (run_id) REFERENCES workbenches(run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Existing workbenches only had the separate offline/public lookup grant.
INSERT INTO run_acquisition (run_id, filters)
SELECT w.run_id, JSON_OBJECT() FROM workbenches w
LEFT JOIN run_acquisition a ON w.run_id=a.run_id WHERE a.run_id IS NULL;
