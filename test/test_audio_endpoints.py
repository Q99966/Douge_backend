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
        
        # 3. Test POST /api/v1/audio/transcribe
        print("Testing POST /api/v1/audio/transcribe...")
        if not os.path.exists("test_audio.wav"):
            import wave
            import struct
            with wave.open("test_audio.wav", 'w') as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(16000)
                for _ in range(16000):
                    f.writeframesraw(struct.pack('<h', 0))
        
        with open("test_audio.wav", "rb") as f:
            files = {"file": ("test_audio.wav", f, "audio/wav")}
            data = {"session_id": "test_session_id"}
            trans_resp = await client.post(
                "/api/v1/audio/transcribe",
                files=files,
                data=data,
                headers=headers
            )
        
        assert trans_resp.status_code == 200
        trans_data = trans_resp.json()
        assert "text" in trans_data
        print(f"Transcription successful, result: '{trans_data['text']}'")

        # 4. Test POST /synthesize preview
        print("Testing POST /api/v1/audio/synthesize for preview...")
        # Since it's StreamingResponse, we read the content
        synth_resp = await client.post(
            "/api/v1/audio/synthesize",
            json={"voice_id": "zhixiao"}, # Changed data= to json=
            headers=headers
        )
        assert synth_resp.status_code == 200
        audio_data = synth_resp.content
        assert len(audio_data) > 0
        print(f"Synthesize successful, received {len(audio_data)} bytes of MP3 data.")

if __name__ == "__main__":
    try:
        asyncio.run(test_audio_endpoints())
        print("\nALL AUDIO ENDPOINT TESTS PASSED!")
    except Exception as e:
        print(f"\nTEST FAILED: {e}")
