from collections import defaultdict
from fastapi import WebSocket

class ConnectionManager:
    def __init__(self): self.connections: dict[str, set[WebSocket]] = defaultdict(set)
    async def connect(self, machine_id: str, websocket: WebSocket):
        await websocket.accept(); self.connections[machine_id].add(websocket)
    def disconnect(self, machine_id: str, websocket: WebSocket): self.connections[machine_id].discard(websocket)
    async def broadcast(self, machine_id: str, payload: dict):
        stale = []
        for ws in self.connections[machine_id]:
            try: await ws.send_json(payload)
            except Exception: stale.append(ws)
        for ws in stale: self.disconnect(machine_id, ws)

manager = ConnectionManager()
