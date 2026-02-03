CREATE TABLE IF NOT EXISTS swarm_configs (
    user_id VARCHAR(255) PRIMARY KEY,
    config JSONB NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_swarm_configs_user_id ON swarm_configs(user_id);
