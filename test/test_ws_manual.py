import asyncio
import websockets
import json

async def test_ws():
    uri = "ws://localhost:8000/ws/chat"
    async with websockets.connect(uri) as websocket:
        msg = {
            "type": "message",
            "content": "你好，我是测试程序。",
            "session_id": "manual-test-session"
        }
        await websocket.send(json.dumps(msg))
        
        print("Sent message, waiting for response...")
        async for message in websocket:
            data = json.loads(message)
            if data["type"] == "chunk":
                print(data["content"], end="", flush=True)
                if data["is_final"]:
                    print("\n[Done]")
                    break

if __name__ == "__main__":
    # Note: You need to have the server running for this to work
    # Run: python -m backendApp.main
    asyncio.run(test_ws())
