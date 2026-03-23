"""Tests for resilience utilities."""

import asyncio

import pytest

from app.common.resilience import (
    CircuitBreaker,
    CircuitBreakerConfig,
    CircuitBreakerOpenError,
    CircuitState,
    HealthChecker,
)


class TestCircuitBreaker:
    @pytest.fixture
    def breaker(self):
        return CircuitBreaker(
            name="test",
            config=CircuitBreakerConfig(
                failure_threshold=3,
                recovery_timeout=1.0,
                success_threshold=2,
            ),
        )

    @pytest.mark.asyncio
    async def test_initial_state_closed(self, breaker):
        assert breaker.state == CircuitState.CLOSED

    @pytest.mark.asyncio
    async def test_successful_call(self, breaker):
        async def success():
            return "ok"

        result = await breaker.call(success)
        assert result == "ok"
        assert breaker.state == CircuitState.CLOSED

    @pytest.mark.asyncio
    async def test_opens_after_threshold(self, breaker):
        async def failing():
            raise ValueError("fail")

        for _ in range(3):
            with pytest.raises(ValueError):
                await breaker.call(failing)

        assert breaker.state == CircuitState.OPEN

    @pytest.mark.asyncio
    async def test_rejects_when_open(self, breaker):
        async def failing():
            raise ValueError("fail")

        for _ in range(3):
            with pytest.raises(ValueError):
                await breaker.call(failing)

        with pytest.raises(CircuitBreakerOpenError):
            await breaker.call(failing)

    @pytest.mark.asyncio
    async def test_half_open_after_timeout(self, breaker):
        async def failing():
            raise ValueError("fail")

        for _ in range(3):
            with pytest.raises(ValueError):
                await breaker.call(failing)

        assert breaker.state == CircuitState.OPEN

        # Wait for recovery timeout
        await asyncio.sleep(1.1)
        assert breaker.state == CircuitState.HALF_OPEN

    @pytest.mark.asyncio
    async def test_closes_after_success_in_half_open(self, breaker):
        async def failing():
            raise ValueError("fail")

        async def success():
            return "ok"

        for _ in range(3):
            with pytest.raises(ValueError):
                await breaker.call(failing)

        await asyncio.sleep(1.1)

        # Two successes should close the circuit
        await breaker.call(success)
        await breaker.call(success)
        assert breaker.state == CircuitState.CLOSED

    def test_get_status(self, breaker):
        status = breaker.get_status()
        assert status["name"] == "test"
        assert status["state"] == "closed"
        assert "failure_count" in status


class TestHealthChecker:
    @pytest.mark.asyncio
    async def test_all_healthy(self):
        checker = HealthChecker()

        async def healthy():
            return True

        checker.register("service1", healthy)
        checker.register("service2", healthy)

        result = await checker.check_all()
        assert result["status"] == "healthy"
        assert len(result["checks"]) == 2

    @pytest.mark.asyncio
    async def test_degraded_when_one_fails(self):
        checker = HealthChecker()

        async def healthy():
            return True

        async def unhealthy():
            return False

        checker.register("service1", healthy)
        checker.register("service2", unhealthy)

        result = await checker.check_all()
        assert result["status"] == "degraded"

    @pytest.mark.asyncio
    async def test_exception_in_check(self):
        checker = HealthChecker()

        async def broken():
            raise ConnectionError("connection refused")

        checker.register("broken_service", broken)

        result = await checker.check_all()
        assert result["status"] == "degraded"
        assert result["checks"][0]["healthy"] is False
