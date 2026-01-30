import asyncio
import asyncpg
import os
from dotenv import load_dotenv
import re
import hashlib

def get_password_hash(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

async def check_user():
    load_dotenv()
    database_url = os.getenv("DATABASE_URL")
    
    try:
        match = re.match(r"postgresql://([^:]+):(.*)@([^:/]+):(\d+)/(.*)", database_url)
        if match:
            user, password, host, port, database = match.groups()
            conn = await asyncpg.connect(
                user=user, password=password, host=host, port=int(port), database=database,
                statement_cache_size=0
            )
        else:
            conn = await asyncpg.connect(database_url, statement_cache_size=0)
            
        print("✅ DB Connection successful")
        
        # Check Ramesh
        username = "Ramesh_SP"
        input_pass = "samarth123"
        calculated_hash = get_password_hash(input_pass)
        
        row = await conn.fetchrow("SELECT * FROM users WHERE username = $1", username)
        
        if row:
            print(f"👤 Found User: {row['username']}")
            print(f"🔑 Stored Hash:      {row['password']}")
            print(f"🧮 Calculated Hash:  {calculated_hash}")
            print(f"✅ Match?: {row['password'] == calculated_hash}")
        else:
            print(f"❌ User {username} NOT found in DB")

        # Check all users
        print("\n--- All Users ---")
        rows = await conn.fetch("SELECT username, password, role FROM users")
        for r in rows:
            print(f"{r['username']} | {r['role']} | {r['password'][:10]}...")

    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(check_user())
