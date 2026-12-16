from fastapi import APIRouter
from app.api.v1 import devices, events, health, incidents, machines, research, simulation, stream, telemetry

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(incidents.router)
api_router.include_router(events.router)
api_router.include_router(machines.router)
api_router.include_router(devices.router)
api_router.include_router(telemetry.router)
api_router.include_router(research.router)
api_router.include_router(simulation.router)
api_router.include_router(stream.router)
