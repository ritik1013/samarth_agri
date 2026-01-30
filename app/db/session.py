import asyncpg
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

# Create connection pool once
_db_pool = None

async def connect_to_db():
    global _db_pool
    if not DATABASE_URL:
        raise ValueError("DATABASE_URL not found in environment.")

    # In case there are multiple '@' in the password, we parse it ourselves
    # URL format: postgresql://user:password@host:port/database
    try:
        import re
        # Pattern to match: postgresql://[user]:[password]@[host]:[port]/[database]
        # We use non-greedy matching for user/pass and greedy for the rest to handle extra '@' in password
        match = re.match(r"postgresql://([^:]+):(.*)@([^:/]+):(\d+)/(.*)", DATABASE_URL)
        if match:
            user, password, host, port, database = match.groups()
            _db_pool = await asyncpg.create_pool(
                user=user,
                password=password,
                host=host,
                port=int(port),
                database=database,
                statement_cache_size=0
            )
        else:
            # Fallback to direct URL if regex fails
            _db_pool = await asyncpg.create_pool(
                DATABASE_URL,
                statement_cache_size=0
            )
    except Exception as e:
        print(f"❌ Error parsing DATABASE_URL: {e}. Falling back to default.")
        _db_pool = await asyncpg.create_pool(
            DATABASE_URL,
            statement_cache_size=0 
        )
    print("✅ Connected to database.")

async def disconnect_from_db():
    global _db_pool
    if _db_pool:
        await _db_pool.close()
        _db_pool = None
        print("🛑 Disconnected from database.")

# Dependency for FastAPI routes
async def get_db():
    global _db_pool
    if _db_pool is None:
        raise RuntimeError(
            "Database pool is not initialized. Call connect_to_db() on startup."
        )
    async with _db_pool.acquire() as connection:
        yield connection

async def acquire_connection():
    global _db_pool
    if _db_pool is None:
        raise RuntimeError("DB pool not initialized")
    return await _db_pool.acquire()

async def release_connection(conn):
    global _db_pool
    if _db_pool:
        await _db_pool.release(conn)
