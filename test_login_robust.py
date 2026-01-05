import httpx
import asyncio
import os
import time

async def run():
    base_url = os.getenv("TASKFLOW_API_URL")
    if not base_url:
        print("Error: TASKFLOW_API_URL not set")
        return

    # Ensure no double /api if present (though my manual fix should be correct)
    # base_url is now .../api
    # Login endpoint is .../api/auth/login
    
    # taskflow_client.py uses: f"{self.base_url}/auth/login"
    # If base_url is ".../api", then url is ".../api/auth/login".
    
    url = f"{base_url}/auth/login"
    email = os.getenv("TASKFLOW_ADMIN_EMAIL")
    pwd = os.getenv("TASKFLOW_ADMIN_PASS")
    
    print(f"Target URL: {url}")
    print(f"Creds: {email} / {'*' * len(pwd) if pwd else 'NONE'}")
    
    for i in range(3):
        print(f"\nAttempt {i+1}...")
        try:
            async with httpx.AsyncClient(timeout=10.0, trust_env=False) as client:
                resp = await client.post(url, json={'email': email, 'password': pwd})
                print(f"Status: {resp.status_code}")
                if resp.status_code == 200:
                    print("Success! Token received.")
                else:
                    print(f"Failed: {resp.text[:200]}")
        except Exception as e:
            print(f"Exception: {e}")
        
        time.sleep(1)

if __name__ == "__main__":
    asyncio.run(run())
