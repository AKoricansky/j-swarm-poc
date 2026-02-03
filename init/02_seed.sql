INSERT INTO swarm_configs (user_id, config)
SELECT
    'user' || i,
    '{
        "agents": [
            {
                "name": "assistant",
                "system_prompt": "You are a helpful general assistant. You can help with basic tasks, calculations, and getting the current time. If the user needs web research or weather information, hand off to the appropriate specialist.",
                "tools": ["calculator", "get_current_time", "string_length"]
            },
            {
                "name": "researcher",
                "system_prompt": "You are a research specialist. Use web search to find information for the user. When done with research, hand back to the assistant.",
                "tools": ["web_search"]
            },
            {
                "name": "weather_agent",
                "system_prompt": "You are a weather specialist. Get weather information for cities the user asks about. When done, hand back to the assistant.",
                "tools": ["get_weather"]
            }
        ],
        "default_active_agent": "assistant",
        "handoffs": {
            "assistant": ["researcher", "weather_agent"],
            "researcher": ["assistant"],
            "weather_agent": ["assistant"]
        }
    }'::jsonb
FROM generate_series(0, 9999) AS i
ON CONFLICT (user_id) DO NOTHING;
