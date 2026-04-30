import asyncio
import httpx
import os
from backendApp.main import app

# Set PYTHONPATH to root so imports work
os.environ["PYTHONPATH"] = "."

async def test_audio_endpoints():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Login
        print("Logging in...")
        login_response = await client.post(
            "/api/v1/auth/login", 
            data={"username": "admain", "password": "chen123kk"}
        )
        assert login_response.status_code == 200
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # 2. Test PATCH /me
        print("Testing PATCH /me to update voice_id...")
        patch_response = await client.patch(
            "/api/v1/auth/me",
            json={"voice_id": "zhixiao"},
            headers=headers
        )
        assert patch_response.status_code == 200
        me_data = patch_response.json()
        assert me_data["voice_id"] == "zhixiao"
        print("PATCH /me successful, voice_id updated to 'zhixiao'.")
        
        # 3. Test POST /synthesize preview
        print("Testing POST /api/v1/audio/synthesize for preview...")
        # Since it's StreamingResponse, we read the content
        synth_resp = await client.post(
            "/api/v1/audio/synthesize",
            data={"voice_id": "zhixiao"},
            headers=headers
        )
        assert synth_resp.status_code == 200
        audio_data = synth_resp.content
        assert len(audio_data) > 0
        print(f"Synthesize successful, received {len(audio_data)} bytes of PCM data.")

if __name__ == "__main__":
    try:
        asyncio.run(test_audio_endpoints())
        print("\nALL AUDIO ENDPOINT TESTS PASSED!")
    except Exception as e:
        print(f"\nTEST FAILED: {e}")
