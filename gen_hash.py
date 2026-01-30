import hashlib

def generate_hashed_entry(password):
    # This is a simple hash generator for your reference
    # In production, use the app's hashing mechanism
    from passlib.context import CryptContext
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    return pwd_context.hash(password)

if __name__ == "__main__":
    sales_pass = "sales123"
    print(f"Password: {sales_pass}")
    print(f"Hash: {generate_hashed_entry(sales_pass)}")
