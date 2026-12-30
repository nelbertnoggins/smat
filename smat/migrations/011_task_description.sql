-- Keep existing publication decisions. MySQL DDL auto-commits, so guard retries.
SET @remove_fields = IF(
    EXISTS (SELECT 1 FROM information_schema.columns
            WHERE table_schema=DATABASE() AND table_name='operator_briefs' AND column_name='scope'),
    'ALTER TABLE operator_briefs DROP COLUMN scope, DROP COLUMN constraints_text',
    'SELECT 1'
);
PREPARE remove_fields FROM @remove_fields;
EXECUTE remove_fields;
DEALLOCATE PREPARE remove_fields;
