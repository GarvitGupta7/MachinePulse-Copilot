from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from app.streaming.manager import manager
router = APIRouter(tags=["streaming"])

@router.websocket("/ws/telemetry/{machine_id}")
async def telemetry_socket(websocket: WebSocket, machine_id: str):
    await manager.connect(machine_id, websocket)
    try:
        while True: await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(machine_id, websocket)
