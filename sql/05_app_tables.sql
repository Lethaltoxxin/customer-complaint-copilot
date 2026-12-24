-- APP TABLES: what the pipeline, the AI, and the people add on top of the complaints.
-- "IF NOT EXISTS": these are never dropped by the loader, so human decisions are never lost.
-- They keep complaint_id without a foreign key, because the loader rebuilds the star.
CREATE TABLE IF NOT EXISTS pipeline_run (
    run_id        INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    run_date      DATE         NOT NULL,             -- the day of complaints being processed
    status        ENUM('running', 'success', 'failed') NOT NULL,
    rows_read     INT UNSIGNED NOT NULL DEFAULT 0,
    rows_loaded   INT UNSIGNED NOT NULL DEFAULT 0,
    rows_rejected INT UNSIGNED NOT NULL DEFAULT 0,
    started_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at   DATETIME     NULL,
    error_text    VARCHAR(1000) NULL,
    INDEX (run_date)
);

CREATE TABLE IF NOT EXISTS quality_result (
    result_id  INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    run_id     INT UNSIGNED NOT NULL,
    check_name VARCHAR(100) NOT NULL,
    severity   ENUM('stop', 'warn') NOT NULL,
    passed     BOOLEAN      NOT NULL,
    detail     VARCHAR(500) NOT NULL,
    INDEX (run_id)
);

CREATE TABLE IF NOT EXISTS rejected_row (
    reject_id    INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    run_id       INT UNSIGNED NOT NULL,
    complaint_id VARCHAR(30)  NOT NULL,
    reason       VARCHAR(200) NOT NULL,
    INDEX (run_id)
);

CREATE TABLE IF NOT EXISTS ai_label (
    complaint_id   INT UNSIGNED NOT NULL,
    provider       VARCHAR(20)  NOT NULL,            -- baseline, ollama or claude
    prompt_version VARCHAR(20)  NOT NULL,
    model          VARCHAR(80)  NOT NULL,
    topic          VARCHAR(40)  NOT NULL,
    urgency        ENUM('low', 'medium', 'high') NOT NULL,
    confidence     DECIMAL(4, 3) NOT NULL,
    reason         VARCHAR(300) NOT NULL DEFAULT '',
    created_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (complaint_id, provider, prompt_version),
    INDEX (topic), INDEX (urgency)
);

CREATE TABLE IF NOT EXISTS human_label (
    complaint_id INT UNSIGNED NOT NULL,
    labeled_by   VARCHAR(50)  NOT NULL,
    topic        VARCHAR(40)  NOT NULL,
    urgency      ENUM('low', 'medium', 'high') NOT NULL,
    labeled_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (complaint_id, labeled_by)
);

CREATE TABLE IF NOT EXISTS spike_alert (
    alert_id     INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    alert_date   DATE         NOT NULL,
    topic        VARCHAR(40)  NOT NULL,
    observed     INT UNSIGNED NOT NULL,
    expected     DECIMAL(10, 2) NOT NULL,
    z_score      DECIMAL(8, 2)  NOT NULL,
    copied_share DECIMAL(5, 4)  NOT NULL,            -- high share = maybe a template letter, not a real spike
    created_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (alert_date, topic)
);

CREATE TABLE IF NOT EXISTS reply_draft (
    draft_id       INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    complaint_id   INT UNSIGNED NOT NULL,
    draft_text     TEXT         NOT NULL,
    policy_ids     JSON         NOT NULL,            -- which made-up policies the draft is based on
    provider       VARCHAR(20)  NOT NULL,
    model          VARCHAR(80)  NOT NULL,
    prompt_version VARCHAR(20)  NOT NULL,
    safety_flags   JSON         NOT NULL,            -- for example ["possible_prompt_injection"]
    status         ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
    final_text     TEXT         NULL,                -- what the human approved, after any edits
    reviewed_by    VARCHAR(50)  NULL,
    reviewed_at    DATETIME     NULL,
    review_note    VARCHAR(500) NULL,
    created_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX (complaint_id), INDEX (status)
);

CREATE TABLE IF NOT EXISTS app_user (
    user_id       INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    username      VARCHAR(50)  NOT NULL UNIQUE,
    password_hash VARCHAR(300) NOT NULL,             -- never the password itself
    role          ENUM('agent', 'manager') NOT NULL,
    is_active     BOOLEAN      NOT NULL DEFAULT TRUE,
    failed_logins TINYINT UNSIGNED NOT NULL DEFAULT 0,
    locked_until  DATETIME     NULL,
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_log (
    audit_id     INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    happened_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    username     VARCHAR(50)  NOT NULL,
    action       VARCHAR(50)  NOT NULL,
    complaint_id INT UNSIGNED NULL,
    draft_id     INT UNSIGNED NULL,
    detail       VARCHAR(500) NOT NULL DEFAULT '',
    INDEX (happened_at)
);

CREATE TABLE IF NOT EXISTS ai_call (
    call_id       INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    called_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    purpose       VARCHAR(30)  NOT NULL,             -- label or reply
    provider      VARCHAR(20)  NOT NULL,
    model         VARCHAR(80)  NOT NULL,
    input_tokens  INT UNSIGNED NOT NULL DEFAULT 0,
    output_tokens INT UNSIGNED NOT NULL DEFAULT 0,
    cost_inr      DECIMAL(12, 6) NOT NULL DEFAULT 0,
    latency_ms    INT UNSIGNED NOT NULL DEFAULT 0,
    ok            BOOLEAN      NOT NULL,
    error_text    VARCHAR(500) NULL,
    INDEX (called_at)
);

CREATE TABLE IF NOT EXISTS app_error (
    error_id    INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    happened_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    place       VARCHAR(100) NOT NULL,
    error_type  VARCHAR(100) NOT NULL,
    detail      VARCHAR(1000) NOT NULL,
    INDEX (happened_at)
);
