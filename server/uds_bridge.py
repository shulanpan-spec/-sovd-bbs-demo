"""
SOVD → UDS Bridge
Translates SOVD REST calls into equivalent UDS service codes and prints them.
In a real HPC this layer would send the UDS frames over DoIP/CAN.
"""

from __future__ import annotations

import logging

logger = logging.getLogger("uds_bridge")
logging.basicConfig(format="[UDS Bridge] %(message)s", level=logging.INFO)

# ---------------------------------------------------------------------------
# DID mapping  (SOVD data name → UDS DID)
# ---------------------------------------------------------------------------
_DATA_DID: dict[str, int] = {
    "supply-voltage": 0xF401,
    "alarm-status":   0xF402,
    "alarm-volume":   0xF403,
}

# ---------------------------------------------------------------------------
# Routine ID mapping  (SOVD operation name → UDS Routine ID)
# ---------------------------------------------------------------------------
_ROUTINE_ID: dict[str, int] = {
    "trigger-alarm": 0x0201,
    "self-test":     0x0202,
}

# ---------------------------------------------------------------------------
# Mode → UDS DiagnosticSessionControl subfunction
# ---------------------------------------------------------------------------
_MODE_SESSION: dict[str, int] = {
    "Normal": 0x01,   # defaultSession
    "Alarm":  0x03,   # extendedDiagnosticSession
    "Sleep":  0x02,   # programmingSession (placeholder)
}


def _hex(value: int, width: int = 2) -> str:
    return f"0x{value:0{width}X}"


# ---------------------------------------------------------------------------
# Public translation functions
# ---------------------------------------------------------------------------

def read_data(name: str) -> bytes:
    """ReadDataByIdentifier (0x22)"""
    did = _DATA_DID.get(name, 0xFFFF)
    frame = bytes([0x22, did >> 8, did & 0xFF])
    logger.info(
        "ReadDataByIdentifier  SID=%s  DID=%s  (%s)  → %s",
        _hex(0x22), _hex(did, 4), name, frame.hex(" ").upper(),
    )
    return frame


def write_data(name: str, value) -> bytes:
    """WriteDataByIdentifier (0x2E)"""
    did = _DATA_DID.get(name, 0xFFFF)
    frame = bytes([0x2E, did >> 8, did & 0xFF, int(value) & 0xFF])
    logger.info(
        "WriteDataByIdentifier SID=%s  DID=%s  (%s)  value=%s  → %s",
        _hex(0x2E), _hex(did, 4), name, value, frame.hex(" ").upper(),
    )
    return frame


def read_dtc(status_mask: int = 0xFF) -> bytes:
    """ReadDTCInformation (0x19) subfunction 0x02 — reportDTCByStatusMask"""
    frame = bytes([0x19, 0x02, status_mask])
    logger.info(
        "ReadDTCInformation    SID=%s  sub=0x02  statusMask=%s  → %s",
        _hex(0x19), _hex(status_mask), frame.hex(" ").upper(),
    )
    return frame


def clear_dtc() -> bytes:
    """ClearDiagnosticInformation (0x14) groupOfDTC=0xFFFFFF (all)"""
    frame = bytes([0x14, 0xFF, 0xFF, 0xFF])
    logger.info(
        "ClearDiagnosticInfo   SID=%s  groupOfDTC=0xFFFFFF  → %s",
        _hex(0x14), frame.hex(" ").upper(),
    )
    return frame


def start_routine(name: str) -> bytes:
    """RoutineControl (0x31) subfunction 0x01 — startRoutine"""
    rid = _ROUTINE_ID.get(name, 0xFF00)
    frame = bytes([0x31, 0x01, rid >> 8, rid & 0xFF])
    logger.info(
        "RoutineControl        SID=%s  sub=0x01 (start)  RID=%s  (%s)  → %s",
        _hex(0x31), _hex(rid, 4), name, frame.hex(" ").upper(),
    )
    return frame


def request_routine_results(name: str) -> bytes:
    """RoutineControl (0x31) subfunction 0x03 — requestRoutineResults"""
    rid = _ROUTINE_ID.get(name, 0xFF00)
    frame = bytes([0x31, 0x03, rid >> 8, rid & 0xFF])
    logger.info(
        "RoutineControl        SID=%s  sub=0x03 (results) RID=%s  (%s)  → %s",
        _hex(0x31), _hex(rid, 4), name, frame.hex(" ").upper(),
    )
    return frame


def switch_session(mode: str) -> bytes:
    """DiagnosticSessionControl (0x10)"""
    sub = _MODE_SESSION.get(mode, 0x01)
    frame = bytes([0x10, sub])
    logger.info(
        "DiagnosticSessionCtrl SID=%s  sub=%s  (%s)  → %s",
        _hex(0x10), _hex(sub), mode, frame.hex(" ").upper(),
    )
    return frame
