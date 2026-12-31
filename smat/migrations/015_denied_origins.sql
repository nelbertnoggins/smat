CREATE TABLE IF NOT EXISTS denied_origins (
    run_id CHAR(32) NOT NULL,
    member_id CHAR(32) NOT NULL,
    request_id CHAR(32) NOT NULL,
    hostname VARCHAR(253) NOT NULL,
    PRIMARY KEY (run_id,member_id,request_id),
    FOREIGN KEY (run_id,member_id,request_id) REFERENCES receipts(run_id,member_id,request_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
