# SOVD Demo — BBS ECU

**English** | [中文](#chinese)

A working implementation of **ASAM SOVD (Service-Oriented Vehicle Diagnostics)**
applied to a Battery-Backed Sounder (BBS) ECU connected via LIN bus.

The project demonstrates how a modern vehicle HPC exposes ECU diagnostics
as a REST API — replacing the binary UDS/DoIP protocol with HTTP + JSON.

---

## Project structure

```
sovd/
├── server/
│   └── bbs_sovd_server.py   # FastAPI SOVD Server (all six capability domains)
├── client/
│   └── sovd_client.py       # Python diagnostic client + example session
├── tests/
│   └── test_sovd.py         # pytest integration tests
├── docs/
│   └── overview.md          # SOVD standard overview & architecture
├── requirements.txt
└── .gitignore
```

## Tech stack

| Layer | Choice |
|---|---|
| Server framework | FastAPI + Uvicorn |
| Data validation | Pydantic v2 |
| HTTP client | httpx |
| Tests | pytest |
| API docs | Swagger UI (built-in at `/docs`) |

## Quickstart

```bash
pip install -r requirements.txt

# Start the server
uvicorn server.bbs_sovd_server:app --port 8740 --reload

# Open Swagger UI
# http://localhost:8740/docs

# Run the diagnostic client
python client/sovd_client.py

# Run tests (server must be running)
pytest tests/
```

## SOVD capability domains

| Domain | Endpoints | Description |
|---|---|---|
| Discovery | `GET /sovd/v1` | Resource tree and self-description |
| Data | `GET/PUT .../data/{name}` | Read/write live signals (voltage, volume) |
| Faults | `GET/DELETE .../faults` | Read and clear DTCs, filter by status |
| Operations | `POST .../operations/{name}` | Sync and async routines (self-test, alarm) |
| Modes | `GET/POST .../modes` | Switch ECU operating mode |

## Example: full diagnostic session

```python
from client.sovd_client import SOVDClient

with SOVDClient("http://localhost:8740") as c:
    print(c.get_data("supply-voltage"))          # {'value': 12.4, 'unit': 'V'}
    print(c.get_faults(status="active"))         # active DTCs
    op = c.trigger_operation("self-test")
    c.poll_operation_status(op["operationId"])   # wait for completion
    c.clear_faults()
    c.set_mode("Sleep")
```

## Background

SOVD is defined by **ASAM SOVD v1.0 (2022)**.  
It targets the vehicle HPC / central-compute architecture where UDS over CAN
becomes a bottleneck. Classic ECUs remain UDS-based and are exposed through an
internal SOVD ↔ UDS bridge — the external interface is always pure REST.

See [docs/overview.md](docs/overview.md) for a detailed comparison of SOVD vs UDS.

---

<a name="chinese"></a>

## 中文说明

本项目是 **ASAM SOVD（面向服务的车辆诊断）** 标准的完整演示实现，
以 BBS（Battery-Backed Sounder）LIN 节点为目标 ECU。

### 项目背景

传统 UDS（ISO 14229）基于 CAN 总线和物理 ECU 地址，难以适应 HPC / 中央计算域新架构。
SOVD 将诊断接口改造为 **HTTP REST + JSON**，任何 HTTP 客户端（包括云端）均可直接调用。

### 快速启动

```bash
pip install -r requirements.txt

# 启动 SOVD Server
uvicorn server.bbs_sovd_server:app --port 8740 --reload

# 浏览器打开 Swagger UI（可交互调试所有接口）
# http://localhost:8740/docs

# 运行诊断客户端示例
python client/sovd_client.py

# 运行集成测试（需 Server 已启动）
pytest tests/
```

### 已实现的 SOVD 能力域

| 能力域 | 说明 |
|---|---|
| Discovery | 资源树自描述，客户端动态发现所有诊断资源 |
| Data | 读写实时数据（供电电压、报警音量等） |
| Faults | 读取 / 按状态过滤 / 清除 DTC |
| Operations | 触发例程，支持同步（trigger-alarm）和异步轮询（self-test） |
| Modes | 切换 ECU 运行模式（Normal / Alarm / Sleep） |

### 技术栈

`Python 3.11` · `FastAPI` · `Pydantic v2` · `httpx` · `pytest`

### 与真实车辆架构的对应关系

```
[诊断工具 / 云端后台]
        ↓  HTTP REST
[SOVD Server — 运行在 HPC 上]
        ↓  SOVD ↔ UDS 桥接
[经典 ECU（LIN / CAN 节点）]
```

经典 ECU 无需改动，SOVD Server 在内部完成协议翻译。
