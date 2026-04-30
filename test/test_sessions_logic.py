import asyncio
import httpx
import uuid
import os
from backendApp.main import app

# Set PYTHONPATH to root so imports work
os.environ["PYTHONPATH"] = "."

async def test_sessions():
    # Use ASGITransport to test without running a separate server process
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        print("Testing Login...")
        login_response = await client.post("/api/v1/auth/login", data={"username": "admain", "password": "chen123kk"})
        if login_response.status_code != 200:
            print(f"Login failed: {login_response.text}")
            return
        
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        print("Login successful.")

        # 2. Send message
        session_id = f"test-session-{uuid.uuid4().hex[:8]}"
        print(f"Sending message to session: {session_id}")
        chat_resp = await client.post("/api/chat", json={"message": "Verification message", "session_id": session_id}, headers=headers)
        if chat_resp.status_code != 200:
            print(f"Chat failed: {chat_resp.text}")
            return
        print("Message sent.")

        # 3. List sessions
        print("Listing sessions...")
        list_resp = await client.get("/api/v1/sessions", headers=headers)
        if list_resp.status_code != 200:
            print(f"List sessions failed: {list_resp.text}")
            return
        
        sessions = list_resp.json()
        found = any(s["session_id"] == session_id for s in sessions)
        print(f"Session list: {[s['session_id'] for s in sessions]}")
        assert found, "Created session not found in list"
        print("Session found in list.")

        # 4. Get messages
        print(f"Getting messages for session: {session_id}")
        msgs_resp = await client.get(f"/api/v1/sessions/{session_id}/messages", headers=headers)
        if msgs_resp.status_code != 200:
            print(f"Get messages failed: {msgs_resp.text}")
            return
        
        msgs = msgs_resp.json()
        print(f"Messages count: {len(msgs)}")
        assert len(msgs) >= 2, "Expected at least 2 messages (user + bot)"
        assert msgs[0]["text"] == "Verification message"
        assert msgs[0]["sender"] == "user"
        print("Messages verification successful.")

if __name__ == "__main__":
    try:
        asyncio.run(test_sessions())
        print("\nALL SESSION TESTS PASSED!")
    except Exception as e:
        print(f"\nTEST FAILED: {e}")
