#!/usr/bin/env python3
"""Start all services for the multi-agent streaming system.

This script starts:
1. Cards MCP Server (SSE transport)
2. Transactions MCP Server (SSE transport)
3. Cards A2A Agent Server
4. Transaction A2A Agent Server
5. Orchestrator A2A Agent Server
6. Main FastAPI API Server

Usage:
    python scripts/start_all.py
"""

import asyncio
import multiprocessing
import os
import signal
import sys
import time

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def start_api_server():
    """Start the main FastAPI server."""
    import uvicorn
    from app.config import settings

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.api_port,
        reload=False,
        workers=1,
        log_level="info",
    )


def start_cards_a2a():
    """Start the Cards A2A server."""
    import uvicorn
    from app.a2a_servers import start_cards_a2a_server
    from app.config import settings

    app = start_cards_a2a_server()
    uvicorn.run(app, host="0.0.0.0", port=settings.cards_agent_port)


def start_transaction_a2a():
    """Start the Transaction A2A server."""
    import uvicorn
    from app.a2a_servers import start_transaction_a2a_server
    from app.config import settings

    app = start_transaction_a2a_server()
    uvicorn.run(app, host="0.0.0.0", port=settings.transaction_agent_port)


def start_orchestrator_a2a():
    """Start the Orchestrator A2A server."""
    import uvicorn
    from app.a2a_servers import start_orchestrator_a2a_server
    from app.config import settings

    app = start_orchestrator_a2a_server()
    uvicorn.run(app, host="0.0.0.0", port=settings.orchestrator_agent_port)


def main():
    processes = []
    starters = [
        ("API Server (port 8000)", start_api_server),
        ("Cards A2A (port 8001)", start_cards_a2a),
        ("Transaction A2A (port 8002)", start_transaction_a2a),
        ("Orchestrator A2A (port 8003)", start_orchestrator_a2a),
    ]

    print("=" * 60)
    print("  Multi-Agent Streaming System - Starting All Services")
    print("=" * 60)

    for name, func in starters:
        print(f"  Starting {name}...")
        p = multiprocessing.Process(target=func, name=name, daemon=True)
        p.start()
        processes.append(p)
        time.sleep(1)

    print("=" * 60)
    print("  All services started!")
    print("  API:          http://localhost:8000")
    print("  Cards A2A:    http://localhost:8001")
    print("  Txn A2A:      http://localhost:8002")
    print("  Orch A2A:     http://localhost:8003")
    print("  Swagger UI:   http://localhost:8000/docs")
    print("=" * 60)
    print("  Press Ctrl+C to stop all services")

    def signal_handler(sig, frame):
        print("\nShutting down all services...")
        for p in processes:
            p.terminate()
        for p in processes:
            p.join(timeout=5)
        print("All services stopped.")
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Wait for all processes
    try:
        for p in processes:
            p.join()
    except KeyboardInterrupt:
        signal_handler(None, None)


if __name__ == "__main__":
    main()
