ALTER TABLE runs
    MODIFY max_calls INT NULL,
    MODIFY model_calls INT NULL DEFAULT 0,
    MODIFY prompt_limit INT NULL,
    MODIFY output_limit INT NULL;
