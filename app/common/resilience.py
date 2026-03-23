"""Multi-datacenter resilience utilities.

Provides:
- Circuit breaker pattern for fault tolerance
- Datacenter-aware routing with automatic failover
- Health check aggregation
- Retry with exponential backoff
- Connection pool management
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import settings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Circuit Breaker
# ---------------------------------------------------------------------------
class CircuitState(StrEnum):
    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing recovery


@dataclass
class CircuitBreakerConfig:
    failure_threshold: int = 5
    recovery_timeout: float = 30.0  # seconds
    half_open_max_calls: int = 3
    success_threshold: int = 2  # successes needed to close from half-open


class CircuitBreaker:
    """Circuit breaker for protecting against cascading failures."""

    def __init__(self, name: str, config: CircuitBreakerConfig | None = None):
        self.name = name
        self.config = config or CircuitBreakerConfig()
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time: float = 0
        self._half_open_calls = 0
        self._lock = asyncio.Lock()

    @property
    def state(self) -> CircuitState:
        if self._state == CircuitState.OPEN:
            elapsed = time.monotonic() - self._last_failure_time
            if elapsed >= self.config.recovery_timeout:
                return CircuitState.HALF_OPEN
        return self._state

    async def call(self, func: Callable, *args: Any, **kwargs: Any) -> Any:
        """Execute a function through the circuit breaker."""
        async with self._lock:
            current_state = self.state

            if current_state == CircuitState.OPEN:
                raise CircuitBreakerOpenError(
                    f"Circuit breaker '{self.name}' is OPEN. "
                    f"Retry after {self.config.recovery_timeout}s."
                )

            if current_state == CircuitState.HALF_OPEN:
                if self._half_open_calls >= self.config.half_open_max_calls:
                    raise CircuitBreakerOpenError(
                        f"Circuit breaker '{self.name}' is HALF_OPEN, max test calls reached."
                    )
                self._half_open_calls += 1

        try:
            if asyncio.iscoroutinefunction(func):
                result = await func(*args, **kwargs)
            else:
                result = func(*args, **kwargs)
            await self._on_success()
            return result
        except Exception:
            await self._on_failure()
            raise

    async def _on_success(self) -> None:
        async with self._lock:
            current = self.state
            if current == CircuitState.HALF_OPEN:
                self._state = CircuitState.HALF_OPEN  # pin internal state
                self._success_count += 1
                if self._success_count >= self.config.success_threshold:
                    self._state = CircuitState.CLOSED
                    self._failure_count = 0
                    self._success_count = 0
                    self._half_open_calls = 0
                    logger.info("Circuit breaker '%s' CLOSED (recovered)", self.name)
            elif current == CircuitState.CLOSED:
                self._failure_count = 0

    async def _on_failure(self) -> None:
        async with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.monotonic()

            if self._state == CircuitState.HALF_OPEN:
                self._state = CircuitState.OPEN
                self._success_count = 0
                self._half_open_calls = 0
                logger.warning("Circuit breaker '%s' OPEN (half-open test failed)", self.name)
            elif self._failure_count >= self.config.failure_threshold:
                self._state = CircuitState.OPEN
                logger.warning(
                    "Circuit breaker '%s' OPEN (threshold=%d reached)",
                    self.name,
                    self.config.failure_threshold,
                )

    def get_status(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self._failure_count,
            "success_count": self._success_count,
        }


class CircuitBreakerOpenError(Exception):
    pass


# ---------------------------------------------------------------------------
# Datacenter-Aware Routing & Failover
# ---------------------------------------------------------------------------
@dataclass
class DatacenterPeer:
    url: str
    circuit_breaker: CircuitBreaker
    is_healthy: bool = True
    last_health_check: float = 0
    latency_ms: float = 0


class DatacenterRouter:
    """Routes requests across multiple datacenters with failover.

    When the local datacenter fails, automatically routes to healthy peers.
    Implements consistent routing for session affinity and health monitoring.
    """

    def __init__(self) -> None:
        self.local_dc = settings.datacenter_id
        self.peers: list[DatacenterPeer] = []
        self._health_check_interval = 15.0  # seconds
        self._http_client: httpx.AsyncClient | None = None

        # Initialize peer datacenter connections
        for peer_url in settings.datacenter_peer_list:
            self.peers.append(
                DatacenterPeer(
                    url=peer_url,
                    circuit_breaker=CircuitBreaker(
                        name=f"dc-{peer_url}",
                        config=CircuitBreakerConfig(
                            failure_threshold=3,
                            recovery_timeout=30.0,
                        ),
                    ),
                )
            )

    async def start(self) -> None:
        """Start the datacenter router with health check loop."""
        self._http_client = httpx.AsyncClient(timeout=10.0)
        if self.peers:
            asyncio.create_task(self._health_check_loop())
            logger.info(
                "Datacenter router started: local=%s, peers=%d",
                self.local_dc,
                len(self.peers),
            )

    async def stop(self) -> None:
        """Stop the datacenter router."""
        if self._http_client:
            await self._http_client.aclose()

    async def forward_request(
        self,
        path: str,
        method: str = "POST",
        data: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any] | None:
        """Forward a request to a healthy peer datacenter.

        Tries peers in order, skipping those with open circuit breakers.
        Returns None if no peer is available.
        """
        if not self._http_client:
            return None

        for peer in self._get_sorted_peers():
            if not peer.is_healthy:
                continue

            try:
                result = await peer.circuit_breaker.call(
                    self._send_request, peer.url, path, method, data, headers
                )
                return result
            except (CircuitBreakerOpenError, httpx.HTTPError) as e:
                logger.warning(
                    "Peer %s failed: %s. Trying next peer...",
                    peer.url,
                    str(e),
                )
                continue

        logger.error("All peer datacenters are unavailable")
        return None

    async def _send_request(
        self,
        base_url: str,
        path: str,
        method: str,
        data: dict[str, Any] | None,
        headers: dict[str, str] | None,
    ) -> dict[str, Any]:
        """Send an HTTP request to a peer datacenter."""
        url = f"{base_url.rstrip('/')}/{path.lstrip('/')}"
        start = time.monotonic()

        response = await self._http_client.request(
            method=method,
            url=url,
            json=data,
            headers=headers or {},
        )
        response.raise_for_status()

        latency = (time.monotonic() - start) * 1000
        logger.debug("Peer request to %s completed in %.1fms", url, latency)
        return response.json()

    def _get_sorted_peers(self) -> list[DatacenterPeer]:
        """Sort peers by health and latency for optimal routing."""
        return sorted(
            self.peers,
            key=lambda p: (not p.is_healthy, p.latency_ms),
        )

    async def _health_check_loop(self) -> None:
        """Periodically check health of peer datacenters."""
        while True:
            await asyncio.sleep(self._health_check_interval)
            for peer in self.peers:
                await self._check_peer_health(peer)

    async def _check_peer_health(self, peer: DatacenterPeer) -> None:
        """Check health of a single peer datacenter."""
        if not self._http_client:
            return
        try:
            start = time.monotonic()
            resp = await self._http_client.get(
                f"{peer.url.rstrip('/')}/health",
                timeout=5.0,
            )
            latency = (time.monotonic() - start) * 1000
            peer.is_healthy = resp.status_code == 200
            peer.latency_ms = latency
            peer.last_health_check = time.monotonic()
        except Exception:
            peer.is_healthy = False
            peer.last_health_check = time.monotonic()

    def get_status(self) -> dict[str, Any]:
        """Get the status of all datacenter peers."""
        return {
            "local_datacenter": self.local_dc,
            "peers": [
                {
                    "url": p.url,
                    "is_healthy": p.is_healthy,
                    "latency_ms": round(p.latency_ms, 1),
                    "circuit_breaker": p.circuit_breaker.get_status(),
                }
                for p in self.peers
            ],
        }


# ---------------------------------------------------------------------------
# Retry Utilities
# ---------------------------------------------------------------------------
def with_retry(
    max_attempts: int = 3,
    min_wait: float = 1.0,
    max_wait: float = 10.0,
):
    """Decorator for adding retry logic with exponential backoff."""
    return retry(
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential(multiplier=min_wait, max=max_wait),
        retry=retry_if_exception_type((httpx.HTTPError, ConnectionError, TimeoutError)),
        reraise=True,
    )


# ---------------------------------------------------------------------------
# Health Check Aggregator
# ---------------------------------------------------------------------------
@dataclass
class HealthStatus:
    service: str
    healthy: bool
    latency_ms: float = 0
    details: dict[str, Any] = field(default_factory=dict)


class HealthChecker:
    """Aggregates health checks across all system components."""

    def __init__(self) -> None:
        self._checks: dict[str, Callable] = {}

    def register(self, name: str, check_fn: Callable) -> None:
        """Register a health check function."""
        self._checks[name] = check_fn

    async def check_all(self) -> dict[str, Any]:
        """Run all health checks and return aggregated status."""
        results: list[HealthStatus] = []
        overall_healthy = True

        for name, check_fn in self._checks.items():
            start = time.monotonic()
            try:
                healthy = await check_fn()
                latency = (time.monotonic() - start) * 1000
                results.append(HealthStatus(
                    service=name,
                    healthy=healthy,
                    latency_ms=round(latency, 1),
                ))
                if not healthy:
                    overall_healthy = False
            except Exception as e:
                latency = (time.monotonic() - start) * 1000
                results.append(HealthStatus(
                    service=name,
                    healthy=False,
                    latency_ms=round(latency, 1),
                    details={"error": str(e)},
                ))
                overall_healthy = False

        return {
            "status": "healthy" if overall_healthy else "degraded",
            "datacenter": settings.datacenter_id,
            "checks": [
                {
                    "service": r.service,
                    "healthy": r.healthy,
                    "latency_ms": r.latency_ms,
                    **r.details,
                }
                for r in results
            ],
        }
