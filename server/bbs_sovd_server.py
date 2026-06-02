"""
SOVD Server — BBS ECU simulation
Implements the six SOVD capability domains: Data, Faults, Operations, Modes.
Protected endpoints require a Bearer token (OAuth 2.0 demo).
All mutating calls are logged via the UDS Bridge.
"""

from __future__ import annotations

import time
import uuid
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from server.uds_bridge import (
    clear_dtc,
    read_data,
    read_dtc,
    request_routine_results,
    start_routine,
    switch_session,
    write_data,
)

app = FastAPI(
    title="BBS SOVD Server",
    version="1.0.0",
    description=(
        "Service-Oriented Vehicle Diagnostics server simulating a "
        "Battery-Backed Sounder (BBS) ECU connected via LIN bus."
    ),
)

# ---------------------------------------------------------------------------
# OAuth 2.0 — demo token store
# In production: validate JWT against an OpenID Connect provider.
# ---------------------------------------------------------------------------

_VALID_TOKENS: set[str] = set()

_bearer = HTTPBearer()


def require_auth(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(_bearer)],
):
    if credentials.credentials not in _VALID_TOKENS:
        raise HTTPException(401, "Invalid or expired token")


Auth = Annotated[None, Depends(require_auth)]


class TokenRequest(BaseModel):
    client_id: str
    client_secret: str


@app.post("/auth/token", summary="Get access token", tags=["Auth"])
def get_token(body: TokenRequest):
    """Demo token endpoint. Any non-empty client_id/secret is accepted."""
    if not body.client_id or not body.client_secret:
        raise HTTPException(400, "client_id and client_secret required")
    token = str(uuid.uuid4())
    _VALID_TOKENS.add(token)
    return {"access_token": token, "token_type": "bearer", "expires_in": 3600}


# ---------------------------------------------------------------------------
# Simulated ECU state (replaces real LIN frames)
# ---------------------------------------------------------------------------

class _State:
    supply_voltage: float = 12.4
    alarm_status: bool = False
    alarm_volume: int = 5
    mode: Literal["Normal", "Alarm", "Sleep"] = "Normal"
    faults: list[dict] = [
        {
            "dtc": "B1001",
            "description": "Supply voltage out of range",
            "status": "active",
            "timestamp": "2026-06-01T08:00:00Z",
        },
        {
            "dtc": "C2050",
            "description": "LIN communication error — transmit failure",
            "status": "pending",
            "timestamp": "2026-06-01T09:15:00Z",
        },
    ]
    operations: dict[str, dict] = {}


STATE = _State()

# ---------------------------------------------------------------------------
# Discovery — resource tree  (public)
# ---------------------------------------------------------------------------

@app.get("/sovd/v1", summary="Resource tree", tags=["Discovery"])
def get_resource_tree():
    return {
        "components": [{"name": "bbs", "href": "/sovd/v1/components/bbs"}],
        "apps": [],
        "system": {"href": "/sovd/v1/system"},
    }


@app.get("/sovd/v1/components/bbs", summary="BBS component capabilities", tags=["Discovery"])
def get_bbs_component():
    return {
        "name": "bbs",
        "description": "Battery-Backed Sounder ECU (LIN node)",
        "capabilities": ["data", "faults", "operations", "modes"],
        "data":       {"href": "/sovd/v1/components/bbs/data"},
        "faults":     {"href": "/sovd/v1/components/bbs/faults"},
        "operations": {"href": "/sovd/v1/components/bbs/operations"},
        "modes":      {"href": "/sovd/v1/components/bbs/modes"},
    }


# ---------------------------------------------------------------------------
# Data  (reads: public  |  writes: protected)
# ---------------------------------------------------------------------------

@app.get("/sovd/v1/components/bbs/data", summary="List data items", tags=["Data"])
def list_data():
    return {
        "items": [
            {"name": "supply-voltage", "href": "/sovd/v1/components/bbs/data/supply-voltage"},
            {"name": "alarm-status",   "href": "/sovd/v1/components/bbs/data/alarm-status"},
            {"name": "alarm-volume",   "href": "/sovd/v1/components/bbs/data/alarm-volume"},
        ]
    }


@app.get("/sovd/v1/components/bbs/data/supply-voltage",
         summary="Read supply voltage", tags=["Data"])
def get_supply_voltage():
    read_data("supply-voltage")
    return {"name": "supply-voltage", "value": STATE.supply_voltage, "unit": "V"}


@app.get("/sovd/v1/components/bbs/data/alarm-status",
         summary="Read alarm status", tags=["Data"])
def get_alarm_status():
    read_data("alarm-status")
    return {"name": "alarm-status", "value": STATE.alarm_status}


@app.get("/sovd/v1/components/bbs/data/alarm-volume",
         summary="Read alarm volume", tags=["Data"])
def get_alarm_volume():
    read_data("alarm-volume")
    return {"name": "alarm-volume", "value": STATE.alarm_volume, "unit": "level", "range": "0-10"}


class AlarmVolumeBody(BaseModel):
    value: int


@app.put("/sovd/v1/components/bbs/data/alarm-volume",
         summary="Set alarm volume  [auth required]", tags=["Data"])
def set_alarm_volume(body: AlarmVolumeBody, _: Auth):
    if not (0 <= body.value <= 10):
        raise HTTPException(422, "alarm-volume must be in range 0–10")
    write_data("alarm-volume", body.value)
    STATE.alarm_volume = body.value
    return {"name": "alarm-volume", "value": STATE.alarm_volume}


# ---------------------------------------------------------------------------
# Faults  (reads: public  |  clear: protected)
# ---------------------------------------------------------------------------

@app.get("/sovd/v1/components/bbs/faults",
         summary="Read DTCs", tags=["Faults"])
def get_faults(status: str | None = None):
    status_mask = 0x08 if status == "active" else 0xFF
    read_dtc(status_mask)
    faults = STATE.faults
    if status:
        faults = [f for f in faults if f["status"] == status]
    return {"faults": faults, "count": len(faults)}


@app.delete("/sovd/v1/components/bbs/faults",
            summary="Clear all DTCs  [auth required]", tags=["Faults"])
def clear_faults(_: Auth):
    clear_dtc()
    cleared = len(STATE.faults)
    STATE.faults = []
    return {"cleared": cleared}


# ---------------------------------------------------------------------------
# Operations  (all protected)
# ---------------------------------------------------------------------------

@app.get("/sovd/v1/components/bbs/operations",
         summary="List available operations", tags=["Operations"])
def list_operations():
    return {
        "items": [
            {"name": "trigger-alarm", "href": "/sovd/v1/components/bbs/operations/trigger-alarm"},
            {"name": "self-test",     "href": "/sovd/v1/components/bbs/operations/self-test"},
        ]
    }


def _start_operation(name: str) -> dict:
    op_id = str(uuid.uuid4())
    STATE.operations[op_id] = {
        "id": op_id,
        "name": name,
        "status": "running",
        "started_at": time.time(),
    }
    return STATE.operations[op_id]


@app.post("/sovd/v1/components/bbs/operations/trigger-alarm",
          status_code=202, summary="Trigger alarm output  [auth required]", tags=["Operations"])
def trigger_alarm(_: Auth):
    start_routine("trigger-alarm")
    STATE.alarm_status = True
    op = _start_operation("trigger-alarm")
    op["status"] = "completed"
    return {
        "operationId": op["id"],
        "status": "completed",
        "statusHref": f"/sovd/v1/components/bbs/operations/{op['id']}/status",
    }


@app.post("/sovd/v1/components/bbs/operations/self-test",
          status_code=202, summary="Run self-test (async)  [auth required]", tags=["Operations"])
def self_test(_: Auth):
    start_routine("self-test")
    op = _start_operation("self-test")
    return {
        "operationId": op["id"],
        "status": "running",
        "statusHref": f"/sovd/v1/components/bbs/operations/{op['id']}/status",
    }


@app.get("/sovd/v1/components/bbs/operations/{op_id}/status",
         summary="Poll operation status", tags=["Operations"])
def get_operation_status(op_id: str):
    op = STATE.operations.get(op_id)
    if not op:
        raise HTTPException(404, f"Operation {op_id} not found")
    if op["status"] == "running":
        request_routine_results(op["name"])
        if time.time() - op["started_at"] > 3:
            op["status"] = "completed"
    return op


# ---------------------------------------------------------------------------
# Modes  (protected)
# ---------------------------------------------------------------------------

@app.get("/sovd/v1/components/bbs/modes",
         summary="Read current mode", tags=["Modes"])
def get_modes():
    return {
        "current": STATE.mode,
        "available": ["Normal", "Alarm", "Sleep"],
    }


class ModeBody(BaseModel):
    mode: Literal["Normal", "Alarm", "Sleep"]


@app.post("/sovd/v1/components/bbs/modes/activate",
          summary="Switch operating mode  [auth required]", tags=["Modes"])
def activate_mode(body: ModeBody, _: Auth):
    switch_session(body.mode)
    STATE.mode = body.mode
    if body.mode == "Alarm":
        STATE.alarm_status = True
    elif body.mode == "Normal":
        STATE.alarm_status = False
    return {"mode": STATE.mode, "alarm_status": STATE.alarm_status}
