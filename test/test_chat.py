import unittest
from fastapi.testclient import TestClient
from backendApp.main import app
from datetime import datetime

class TestChatAPI(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_root(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)

    def test_http_chat_schema(self):
        # Updated path to /api/chat
        response = self.client.post("/api/chat", json={
            "message": "test",
            "session_id": "test-session"
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("reply", data)
        self.assertIn("timestamp", data)

    def test_ws_chat_schema(self):
        # Updated path to /ws/chat
        with self.client.websocket_connect("/ws/chat") as websocket:
            websocket.send_text('{"type": "message", "content": "hello", "session_id": "test-ws-session"}')
            data = websocket.receive_json()
            # It should return a chunk
            self.assertEqual(data["type"], "chunk")
            self.assertIn("content", data)
            self.assertIn("is_final", data)

if __name__ == "__main__":
    unittest.main()
