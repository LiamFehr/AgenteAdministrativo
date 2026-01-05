import httpx
import asyncio
import json

async def run():
    url = 'http://host.docker.internal:8081/api/auth/login'
    
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json={'email': 'admin@taskflow.com', 'password': 'admin123'})
            if resp.status_code == 200:
                data = resp.json()
                print("Login Success!")
                print("Keys:", list(data.keys()))
                print("Sample:", json.dumps(data)[:300])
            else:
                print(f"Login Failed: {resp.status_code}")
                print(resp.text)
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(run())
