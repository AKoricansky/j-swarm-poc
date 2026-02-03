from psycopg_pool import AsyncConnectionPool
from cachetools import TTLCache
import hashlib
import orjson

from langgraph.graph.state import CompiledStateGraph
from langgraph_swarm import create_swarm, create_handoff_tool
from langchain.agents import create_agent

import sys                                                                                  
sys.path.insert(0, '/app')  # For Docker
from tools import TOOL_REGISTRY

class SwarmConfigStore:
    def __init__(self, pool: AsyncConnectionPool, cache_enabled: bool = True, cache_max_items: int = 10000, cache_ttl_seconds: float = 60.0):
        self.pool = pool
        self._cache_enabled = cache_enabled
        self._cache = TTLCache(
            maxsize=cache_max_items,
            ttl=cache_ttl_seconds,
        )

    async def get_config(self, user_id: str) -> dict:
        # Check cache first
        if self._cache_enabled and user_id in self._cache:
            return self._cache[user_id]
        
        # Fallback to DB -- DEMO PURPOSES ONLY NEEDS SANITATION
        async with self.pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT config FROM swarm_configs WHERE user_id = %s", (user_id,))
                row = await cur.fetchone()
                config = row[0] if row else {}

        # Store in cache
        if self._cache_enabled:
            self._cache[user_id] = config
        
        return config

class SwarmFactory:
    def __init__(self, pool: AsyncConnectionPool, cache_enabled: bool = True, cache_max_items: int = 1000, cache_ttl_seconds: float = 60.0, llm=None, checkpointer=None):
        self.pool = pool
        self.cache_enabled = cache_enabled
        self.llm = llm
        self.checkpointer = checkpointer
        self._cache = TTLCache(
            maxsize=cache_max_items,
            ttl=cache_ttl_seconds,
        )

    def _cf_hash(self, config) -> str:
        config_str = orjson.dumps(config, option=orjson.OPT_SORT_KEYS)
        return hashlib.sha256(config_str).hexdigest()
    
    async def _create_tools(self, tool_names: list) -> list:
        tools = []
        for name in tool_names:
            if name in TOOL_REGISTRY:
                tools.append(TOOL_REGISTRY[name])
        return tools

    async def _build_swarm_from_config(self, config) -> CompiledStateGraph:
        agents = []
        handoffs = config.get("handoffs", [])
        agents_config = config.get("agents", [])

        for agent_cfg in agents_config:
            name = agent_cfg.get("name", "agent")

            handoff_tools = [
                create_handoff_tool(agent_name=target, description=f"Transfer to {target}")
                for target in handoffs.get(name, [])
            ]

            agent_tool_names = agent_cfg.get("tools", [])
            agent_tools = await self._create_tools(agent_tool_names)

            agent = create_agent(
                name=name,
                model=self.llm,
                tools=handoff_tools + agent_tools,
                system_prompt=agent_cfg.get("system_prompt", ""),
            )
            agents.append(agent)

        swarm = create_swarm(agents, default_active_agent=config.get("default_active_agent", "agent"))
        return swarm.compile(checkpointer=self.checkpointer)

    async def build(self, config) -> CompiledStateGraph:
        # Check cache first
        cache_key = self._cf_hash(config)
        if self.cache_enabled and cache_key in self._cache:
            return self._cache[cache_key]
        
        swarm = await self._build_swarm_from_config(config)

        # Store in cache
        if self.cache_enabled:
            self._cache[cache_key] = swarm

        return swarm
