# SOVD — Technical Overview

## What is SOVD?

**SOVD (Service-Oriented Vehicle Diagnostics)** is an ASAM standard (v1.0, 2022) that
modernises vehicle diagnostics for the HPC / central-compute era.

Traditional UDS (ISO 14229) was designed around CAN bus and physical ECU addresses.
SOVD replaces the binary diagnostic protocol with a **REST / HTTP / JSON** interface,
making diagnostics accessible from any HTTP client — including cloud and mobile.

| Dimension | UDS (ISO 14229) | SOVD (ASAM) |
|---|---|---|
| Transport | CAN / DoIP (binary) | HTTP/REST (JSON) |
| Addressing | Physical ECU address | Logical resource (App, Component) |
| Data description | External ODX required | Self-describing (JSON Schema) |
| Remote access | Diagnostic tool only | Any HTTP client, including cloud |
| Discovery | Static | Dynamic (`GET /sovd/v1`) |
| Security | Seed/key exchange | OAuth 2.0 / TLS |

## Standards referenced

| Layer | Standard |
|---|---|
| Architecture | REST (Fielding 2000) |
| Encoding | JSON (RFC 8259) |
| Transport | HTTP/1.1 (RFC 2616), HTTP/2 (RFC 7540) |
| API description | OpenAPI Specification v3.1.0 |
| Auth | OAuth 2.0 (RFC 6749) / OpenID Connect |

## System architecture

```
[SOVD Client]  ←→  [SOVD Server]  ←→  [Simulated BBS ECU]
  Python / httpx     FastAPI            In-memory LIN state
  (tester role)      (HPC role)         DTC / alarm / mode
```

A real deployment places the SOVD Server on the vehicle's HPC.
Classic ECUs (CAN/LIN nodes) are exposed through a **SOVD ↔ UDS bridge** inside
the server — the external interface stays pure REST.

## Six SOVD capability domains (implemented)

| Domain | Purpose | Example endpoint |
|---|---|---|
| **Discovery** | Resource tree, self-description | `GET /sovd/v1` |
| **Data** | Read/write live signals | `GET .../data/supply-voltage` |
| **Faults** | Read and clear DTCs | `GET .../faults?status=active` |
| **Operations** | Trigger routines (sync + async) | `POST .../operations/self-test` |
| **Modes** | Switch operating mode | `POST .../modes/activate` |
| *(Updates)* | Event subscription (future) | — |
