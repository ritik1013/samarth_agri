import hashlib
import asyncio
import asyncpg
import os
from dotenv import load_dotenv
import re

# Simple SHA256 Hashing to avoid environment issues
def get_password_hash(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

async def update_passwords():
    load_dotenv()
    database_url = os.getenv("DATABASE_URL")
    
    try:
        match = re.match(r"postgresql://([^:]+):(.*)@([^:/]+):(\d+)/(.*)", database_url)
        if match:
            user, password, host, port, database = match.groups()
            conn = await asyncpg.connect(
                user=user, password=password, host=host, port=int(port), database=database
            )
        else:
            conn = await asyncpg.connect(database_url)
            
        print("✅ Connected to DB.")

        # New Password
        new_pass_sales = "samarth123"
        hashed_sales = get_password_hash(new_pass_sales)
        
        # Admin Password (keeping it same just re-hashing to be sure)
        admin_pass = "samarth_agri@00"
        hashed_admin = get_password_hash(admin_pass)

        # Update Salespersons
        print(f"🔄 Updating Ramesh_SP and Suresh_SP to password: '{new_pass_sales}'")
        await conn.execute("UPDATE users SET password = $1 WHERE username = 'Ramesh_SP'", hashed_sales)
        await conn.execute("UPDATE users SET password = $1 WHERE username = 'Suresh_SP'", hashed_sales)
        
        # Update Admin
        print(f"🔄 Updating admin to password: '{admin_pass}'")
        await conn.execute("UPDATE users SET password = $1 WHERE username = 'admin'", hashed_admin)
        
        print("✅ Passwords Updated Successfully!")

    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(update_passwords())
