import hashlib
import asyncio
import asyncpg
import os
from dotenv import load_dotenv
import re

# Use simple SHA256 for stable hashing
def get_password_hash(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

async def seed_database():
    load_dotenv()
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        print("❌ DATABASE_URL missing!")
        return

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
    except Exception as e:
        print(f"❌ Connection Failed: {e}")
        return

    print("✅ Connected to Supabase DB.")

    try:
        # 1. DROP Tables (Clean Slate)
        print("🗑️ Cleaning up old tables...")
        await conn.execute("""
            DROP TABLE IF EXISTS outstanding_snapshot;
            DROP TABLE IF EXISTS salesperson_client_zone;
            DROP TABLE IF EXISTS clients;
            DROP TABLE IF EXISTS zones;
            DROP TABLE IF EXISTS users;
        """)

        # 2. CREATE Tables (Source of Truth Schema)
        print("🏗️ Creating tables...")
        await conn.execute("""
            -- Users
            CREATE TABLE users (
                id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                username text NOT NULL UNIQUE,
                password text NOT NULL,
                role text NOT NULL DEFAULT 'SALESPERSON',
                active boolean NOT NULL DEFAULT true
            );

            -- Zones
            CREATE TABLE zones (
                id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                zone_name text NOT NULL UNIQUE
            );

            -- Clients
            CREATE TABLE clients (
                id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                client_name text NOT NULL,
                mobile text,
                client_code text,
                zone_id uuid NOT NULL REFERENCES zones(id)
            );

            -- Relationship
            CREATE TABLE salesperson_client_zone (
                id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                client_id uuid NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
                zone_id uuid NOT NULL REFERENCES zones(id)
            );

            -- Outstanding Snapshot
            CREATE TABLE outstanding_snapshot (
                id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                client_id uuid NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
                total_due numeric(14,2) NOT NULL DEFAULT 0,
                d0_30 numeric(14,2) NOT NULL DEFAULT 0,
                d31_60 numeric(14,2) NOT NULL DEFAULT 0,
                d61_90 numeric(14,2) NOT NULL DEFAULT 0,
                d91_120 numeric(14,2) NOT NULL DEFAULT 0,
                d121_150 numeric(14,2) NOT NULL DEFAULT 0,
                d151_plus numeric(14,2) NOT NULL DEFAULT 0
            );
        """)

        # 3. INSERT Dummy Data
        print("🌱 Seeding data...")

        # -- Users
        admin_pass = get_password_hash("samarth_agri@00")
        sp_pass = get_password_hash("samarth123") # Updated default pass

        # Use RETURNING id to capture UUIDs for relationships
        admin_id = await conn.fetchval("""
            INSERT INTO users (username, password, role) 
            VALUES ('admin', $1, 'ADMIN') RETURNING id
        """, admin_pass)

        # Salespersons (Verify case matching login attempt)
        sp1_id = await conn.fetchval("INSERT INTO users (username, password, role) VALUES ('Ramesh_SP', $1, 'SALESPERSON') RETURNING id", sp_pass)
        sp2_id = await conn.fetchval("INSERT INTO users (username, password, role) VALUES ('Suresh_SP', $1, 'SALESPERSON') RETURNING id", sp_pass)

        # -- Zones
        z1 = await conn.fetchval("INSERT INTO zones (zone_name) VALUES ('Rewa') RETURNING id")
        z2 = await conn.fetchval("INSERT INTO zones (zone_name) VALUES ('Satna') RETURNING id")
        z3 = await conn.fetchval("INSERT INTO zones (zone_name) VALUES ('Dewas') RETURNING id")
        z4 = await conn.fetchval("INSERT INTO zones (zone_name) VALUES ('Indore') RETURNING id")

        # -- Clients (10 Clients distributed)
        # Rewa Clients (Assigned to Ramesh)
        c1 = await conn.fetchval(f"INSERT INTO clients (client_name, mobile, client_code, zone_id) VALUES ('ABC Traders', '9893012345', 'C001', '{z1}') RETURNING id")
        c2 = await conn.fetchval(f"INSERT INTO clients (client_name, mobile, client_code, zone_id) VALUES ('Jai Kisan Kendra', '7869543210', 'C002', '{z1}') RETURNING id")
        c3 = await conn.fetchval(f"INSERT INTO clients (client_name, mobile, client_code, zone_id) VALUES ('Rewa Agro Tech', '8887776665', 'C003', '{z1}') RETURNING id")

        # Satna Clients (Assigned to Ramesh)
        c4 = await conn.fetchval(f"INSERT INTO clients (client_name, mobile, client_code, zone_id) VALUES ('Satna Seeds', '9998887776', 'C004', '{z2}') RETURNING id")
        c5 = await conn.fetchval(f"INSERT INTO clients (client_name, mobile, client_code, zone_id) VALUES ('Vindhya Krishi', '7776665554', 'C005', '{z2}') RETURNING id")

        # Dewas Clients (Assigned to Suresh)
        c6 = await conn.fetchval(f"INSERT INTO clients (client_name, mobile, client_code, zone_id) VALUES ('Dewas Mandi Agent', '8877665544', 'C006', '{z3}') RETURNING id")
        c7 = await conn.fetchval(f"INSERT INTO clients (client_name, mobile, client_code, zone_id) VALUES ('Malwa Fertilizers', '9988776655', 'C007', '{z3}') RETURNING id")
        c8 = await conn.fetchval(f"INSERT INTO clients (client_name, mobile, client_code, zone_id) VALUES ('Chamunda Traders', '9123456789', 'C008', '{z3}') RETURNING id")

        # Indore Clients (Assigned to Suresh)
        c9 = await conn.fetchval(f"INSERT INTO clients (client_name, mobile, client_code, zone_id) VALUES ('Indore Agri Mart', '8765432109', 'C009', '{z4}') RETURNING id")
        c10 = await conn.fetchval(f"INSERT INTO clients (client_name, mobile, client_code, zone_id) VALUES ('Holkar Seeds', '7654321098', 'C010', '{z4}') RETURNING id")

        # -- Map Salespersons <-> Zones <-> Clients
        # Ramesh -> Rewa & Satna Clients
        for c_id in [c1, c2, c3]:
            await conn.execute(f"INSERT INTO salesperson_client_zone (user_id, client_id, zone_id) VALUES ('{sp1_id}', '{c_id}', '{z1}')")
        for c_id in [c4, c5]:
            await conn.execute(f"INSERT INTO salesperson_client_zone (user_id, client_id, zone_id) VALUES ('{sp1_id}', '{c_id}', '{z2}')")

        # Suresh -> Dewas & Indore Clients
        for c_id in [c6, c7, c8]:
            await conn.execute(f"INSERT INTO salesperson_client_zone (user_id, client_id, zone_id) VALUES ('{sp2_id}', '{c_id}', '{z3}')")
        for c_id in [c9, c10]:
            await conn.execute(f"INSERT INTO salesperson_client_zone (user_id, client_id, zone_id) VALUES ('{sp2_id}', '{c_id}', '{z4}')")

        # -- Outstanding Snapshots (Dummy Money)
        # Client 1: High Due (Old)
        await conn.execute(f"INSERT INTO outstanding_snapshot (client_id, total_due, d151_plus) VALUES ('{c1}', 450000, 400000)")
        # Client 2: Medium Due (Mixed)
        await conn.execute(f"INSERT INTO outstanding_snapshot (client_id, total_due, d0_30, d31_60) VALUES ('{c2}', 50000, 20000, 30000)")
        # Client 3: Low Due
        await conn.execute(f"INSERT INTO outstanding_snapshot (client_id, total_due, d0_30) VALUES ('{c3}', 12000, 12000)")
        # Client 6: High Due
        await conn.execute(f"INSERT INTO outstanding_snapshot (client_id, total_due, d91_120, d121_150) VALUES ('{c6}', 180000, 100000, 80000)")
        
        # Others with random small amounts
        for c_id in [c4, c5, c7, c8, c9, c10]:
            await conn.execute(f"INSERT INTO outstanding_snapshot (client_id, total_due, d0_30) VALUES ('{c_id}', 5000, 5000)")

        print("✅ Database Seeded Successfully!")
        print(f"   - Created Admin: admin / samarth_agri@00")
        print(f"   - Created Sales 1: Ramesh_SP / samarth123")
        print(f"   - Created Sales 2: Suresh_SP / samarth123")

    except Exception as e:
        print(f"❌ Error seeding DB: {e}")
    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(seed_database())
