"""
SOVD Client — diagnostic tool script
Simulates the role of a tester tool (e.g. CANoe, DiagRA) communicating
with the BBS SOVD Server over HTTP/REST.
"""

from __future__ import annotations

import time

import httpx


class SOVDClient:
    def __init__(self, base_url: str = "http://localhost:8740"):
        self._base = base_url.rstrip("/") + "/sovd/v1/components/bbs"
        self._http = httpx.Client(timeout=10)

    # ------------------------------------------------------------------
    # Data
    # ------------------------------------------------------------------

    def get_data(self, name: str) -> dict:
        r = self._http.get(f"{self._base}/data/{name}")
        r.raise_for_status()
        return r.json()

    def set_data(self, name: str, value) -> dict:
        r = self._http.put(f"{self._base}/data/{name}", json={"value": value})
        r.raise_for_status()
        return r.json()

    # ------------------------------------------------------------------
    # Faults
    # ------------------------------------------------------------------

    def get_faults(self, status: str | None = None) -> dict:
        params = {"status": status} if status else {}
        r = self._http.get(f"{self._base}/faults", params=params)
        r.raise_for_status()
        return r.json()

    def clear_faults(self) -> dict:
        r = self._http.delete(f"{self._base}/faults")
        r.raise_for_status()
        return r.json()

    # ------------------------------------------------------------------
    # Operations
    # ------------------------------------------------------------------

    def trigger_operation(self, name: str) -> dict:
        r = self._http.post(f"{self._base}/operations/{name}")
        r.raise_for_status()
        return r.json()

    def poll_operation_status(self, op_id: str, timeout: float = 10.0) -> dict:
        deadline = time.time() + timeout
        while time.time() < deadline:
            r = self._http.get(f"{self._base}/operations/{op_id}/status")
            r.raise_for_status()
            data = r.json()
            if data["status"] != "running":
                return data
            time.sleep(0.5)
        raise TimeoutError(f"Operation {op_id} did not complete within {timeout}s")

    # ------------------------------------------------------------------
    # Modes
    # ------------------------------------------------------------------

    def get_mode(self) -> dict:
        r = self._http.get(f"{self._base}/modes")
        r.raise_for_status()
        return r.json()

    def set_mode(self, mode: str) -> dict:
        r = self._http.post(f"{self._base}/modes/activate", json={"mode": mode})
        r.raise_for_status()
        return r.json()

    def close(self):
        self._http.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


# ---------------------------------------------------------------------------
# Example diagnostic sequence
# ---------------------------------------------------------------------------

def run_diagnostic_sequence(server_url: str = "http://localhost:8740"):
    print("=" * 55)
    print("BBS SOVD Diagnostic Session")
    print("=" * 55)

    with SOVDClient(server_url) as client:
        # 1. Read live data
        v = client.get_data("supply-voltage")
        print(f"[Data]  Supply voltage : {v['value']} {v['unit']}")

        vol = client.get_data("alarm-volume")
        print(f"[Data]  Alarm volume   : {vol['value']} / 10")

        # 2. Read active faults
        faults = client.get_faults(status="active")
        print(f"[Fault] Active DTCs    : {faults['count']}")
        for f in faults["faults"]:
            print(f"         {f['dtc']}  {f['description']}")

        # 3. Trigger self-test (async)
        print("[Op]    Starting self-test ...")
        op = client.trigger_operation("self-test")
        result = client.poll_operation_status(op["operationId"])
        print(f"[Op]    Self-test result: {result['status']}")

        # 4. Clear faults
        cleared = client.clear_faults()
        print(f"[Fault] Cleared {cleared['cleared']} DTC(s)")

        # 5. Switch mode
        mode = client.set_mode("Sleep")
        print(f"[Mode]  Mode switched to: {mode['mode']}")

    print("=" * 55)
    print("Session complete.")


if __name__ == "__main__":
    run_diagnostic_sequence()
