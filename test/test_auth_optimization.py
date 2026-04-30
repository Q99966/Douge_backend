import asyncio
import httpx
import os
from backendApp.main import app

# Set PYTHONPATH to root so imports work
os.environ["PYTHONPATH"] = "."

async def test_auth_optimization():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Test Login optimization
        print("Testing Login with optimized response...")
        login_response = await client.post(
            "/api/v1/auth/login", 
            data={"username": "admain", "password": "chen123kk"}
        )
        
        assert login_response.status_code == 200, f"Login failed: {login_response.text}"
        login_data = login_response.json()
        
        print(f"Login Response: {login_data}")
        assert "access_token" in login_data
        assert "username" in login_data
        assert login_data["username"] == "admain"
        print("Login optimization verified: username returned.")

        # 2. Test /me endpoint
        print("\nTesting /me endpoint...")
        token = login_data["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        me_response = await client.get("/api/v1/auth/me", headers=headers)
        assert me_response.status_code == 200, f"Me endpoint failed: {me_response.text}"
        
        me_data = me_response.json()
        print(f"Me Response: {me_data}")
        assert me_data["username"] == "admain"
        assert "id" in me_data
        assert "created_at" in me_data
        print("Me endpoint verified: contains id, username, and created_at.")

if __name__ == "__main__":
    try:
        asyncio.run(test_auth_optimization())
        print("\nALL AUTH OPTIMIZATION TESTS PASSED!")
    except Exception as e:
        print(f"\nTEST FAILED: {e}")
