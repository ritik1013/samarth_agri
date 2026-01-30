from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
import os
from dotenv import load_dotenv
from app.db.session import connect_to_db, disconnect_from_db, get_db
from app.services.auth import verify_password, create_access_token, decode_access_token
from app.schemas.models import Token, LoginRequest, ZoneValues, ClientBreakup

load_dotenv()

app = FastAPI(title="Samarth Agri Field Sales App")

# Auth
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

async def get_current_user(token: str = Depends(oauth2_scheme), conn = Depends(get_db)):
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")
    username = payload.get("sub")
    if not username:
        raise HTTPException(status_code=401, detail="Invalid token payload")
    
    user = await conn.fetchrow("SELECT * FROM users WHERE username = $1", username)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user

@app.on_event("startup")
async def startup_event():
    await connect_to_db()

@app.on_event("shutdown")
async def shutdown_event():
    await disconnect_from_db()

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def read_root():
    return {"message": "Welcome to Samarth Agri API"}

@app.get("/hc")
async def health_check(conn = Depends(get_db)):
    row = await conn.fetchrow("SELECT NOW()")
    return {"status": "ok", "db_time": str(row[0])}

# UI Routes
@app.get("/admin")
async def read_admin():
    return FileResponse("static/admin/index.html")

@app.get("/sales")
async def read_sales():
    return FileResponse("static/sales/index.html")

# --- AUTH API ---
@app.post("/auth/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends(), conn = Depends(get_db)):
    # 1. Fetch user
    user = await conn.fetchrow("SELECT * FROM users WHERE username = $1 AND active = true", form_data.username)
    if not user:
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    
    # 2. Verify password
    if not verify_password(form_data.password, user["password"]):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    
    # 3. Create Token
    access_token = create_access_token(data={"sub": user["username"], "role": user["role"], "id": str(user["id"])})
    
    return {
        "access_token": access_token, 
        "token_type": "bearer",
        "role": user["role"],
        "username": user["username"]
    }

@app.get("/auth/me")
async def read_users_me(current_user = Depends(get_current_user)):
    return {
        "id": str(current_user["id"]),
        "username": current_user["username"],
        "role": current_user["role"]
    }

# --- SALESPERSON API (REAL) ---

@app.get("/api/v1/zones")
async def get_my_zones(current_user = Depends(get_current_user), conn = Depends(get_db)):
    # Fetch zones assigned to this user via relationships
    # Also count clients in each zone for this user
    query = """
        SELECT 
            z.id, 
            z.zone_name,
            COUNT(scz.client_id) as client_count
        FROM salesperson_client_zone scz
        JOIN zones z ON scz.zone_id = z.id
        WHERE scz.user_id = $1
        GROUP BY z.id, z.zone_name
    """
    rows = await conn.fetch(query, current_user["id"])
    return [
        {"id": str(r["id"]), "name": r["zone_name"], "client_count": r["client_count"]} 
        for r in rows
    ]

@app.get("/api/v1/clients/{zone_id}")
async def get_my_clients(zone_id: str, current_user = Depends(get_current_user), conn = Depends(get_db)):
    # Fetch clients for this user in this zone + outstanding info
    query = """
        SELECT 
            c.id, 
            c.client_name, 
            COALESCE(os.total_due, 0) as total_due
        FROM salesperson_client_zone scz
        JOIN clients c ON scz.client_id = c.id
        LEFT JOIN outstanding_snapshot os ON c.id = os.client_id
        WHERE scz.user_id = $1 AND scz.zone_id = $2
        ORDER BY total_due DESC
    """
    rows = await conn.fetch(query, current_user["id"], zone_id)
    
    results = []
    for r in rows:
        due = float(r["total_due"])
        status = "low"
        if due > 200000: status = "high"
        elif due > 50000: status = "mid"
        
        results.append({
            "id": str(r["id"]),
            "name": r["client_name"],
            "balance": due,
            "status": status
        })
    return results

@app.get("/api/v1/client/{client_id}/detail")
async def get_client_detail(client_id: str, current_user = Depends(get_current_user), conn = Depends(get_db)):
    # Fetch detailed aging
    query = """
        SELECT c.client_name, os.*
        FROM clients c
        LEFT JOIN outstanding_snapshot os ON c.id = os.client_id
        WHERE c.id = $1
    """
    row = await conn.fetchrow(query, client_id)
    if not row:
        raise HTTPException(status_code=404, detail="Client not found")
        
    return {
        "name": row["client_name"],
        "total": float(row["total_due"] or 0),
        "d0": float(row["d0_30"] or 0),
        "d30": float(row["d31_60"] or 0),
        "d60": float(row["d61_90"] or 0),
        "d90": float(row["d91_120"] or 0),
        "d120": float(row["d121_150"] or 0),
        "d150": float(row["d151_plus"] or 0)
    }

# --- ADMIN API (REAL) ---
# Simple CRUD for Salesperson Assignment in UI
@app.get("/api/v1/admin/dashboard-stats")
async def get_admin_stats(current_user = Depends(get_current_user), conn = Depends(get_db)):
    if current_user["role"] != "ADMIN":
         raise HTTPException(status_code=403, detail="Not authorized")
         
    total_clients = await conn.fetchval("SELECT COUNT(*) FROM clients")
    total_sales = await conn.fetchval("SELECT COUNT(*) FROM users WHERE role = 'SALESPERSON'")
    total_outstanding = await conn.fetchval("SELECT SUM(total_due) FROM outstanding_snapshot")
    
    return {
        "clients": total_clients,
        "salespersons": total_sales,
        "outstanding": float(total_outstanding or 0)
    }

@app.get("/api/v1/admin/salespersons")
async def admin_get_salespersons(current_user = Depends(get_current_user), conn = Depends(get_db)):
    if current_user["role"] != "ADMIN": raise HTTPException(status_code=403, detail="Not authorized")
    rows = await conn.fetch("SELECT id, username, active FROM users WHERE role = 'SALESPERSON'")
    return [{"id": str(r["id"]), "username": r["username"], "active": r["active"]} for r in rows]

@app.get("/api/v1/admin/clients")
async def admin_get_clients(current_user = Depends(get_current_user), conn = Depends(get_db)):
    if current_user["role"] != "ADMIN": raise HTTPException(status_code=403, detail="Not authorized")
    rows = await conn.fetch("SELECT id, client_name, client_code FROM clients LIMIT 50")
    return [{"id": str(r["id"]), "name": r["client_name"], "code": r["client_code"]} for r in rows]

@app.get("/api/v1/admin/zones")
async def admin_get_zones(current_user = Depends(get_current_user), conn = Depends(get_db)):
    if current_user["role"] != "ADMIN": raise HTTPException(status_code=403, detail="Not authorized")
    rows = await conn.fetch("SELECT id, zone_name FROM zones")
    return [{"id": str(r["id"]), "name": r["zone_name"]} for r in rows]

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=True)
