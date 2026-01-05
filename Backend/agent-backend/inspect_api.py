import httpx
import asyncio
import json

async def run():
    base_url = 'http://host.docker.internal:8081'
    # 1. Login
    token = None
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{base_url}/api/auth/login", json={'email': 'admin@taskflow.com', 'password': 'admin123'})
            if resp.status_code == 200:
                token = resp.json().get('token')
                print("Login successful. Token obtained.")
            else:
                print(f"Login failed: {resp.text}")
                return
    except Exception as e:
        print(f"Login error: {e}")
        return

    # 2. Fetch OpenAPI/Swagger
    paths_to_try = ["/openapi.json", "/v3/api-docs", "/swagger/v1/swagger.json", "/api-docs"]
    found_schema = False
    
    headers = {"Authorization": f"Bearer {token}"}
    
    async with httpx.AsyncClient() as client:
        for path in paths_to_try:
            print(f"Trying to fetch schema at {path}...")
            try:
                resp = await client.get(f"{base_url}{path}", headers=headers)
                if resp.status_code == 200:
                    try:
                        schema = resp.json()
                        print(f"SUCCESS: Found schema at {path}")
                        print("--- Available Paths ---")
                        for p in schema.get('paths', {}).keys():
                            print(p)
                        found_schema = True
                        break
                    except:
                        print(f"Failed to parse JSON at {path}")
                else:
                    print(f"Failed {path}: {resp.status_code}")
            except Exception as e:
                print(f"Error fetching {path}: {e}")
    
    if not found_schema:
        print("Could not find OpenAPI definition.")

if __name__ == "__main__":
    asyncio.run(run())
