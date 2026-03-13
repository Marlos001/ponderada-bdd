"""
Testes Unitários - Circuit Breaker

Valida o comportamento do Circuit Breaker em diferentes cenários.
"""

import pytest
import time
from unittest.mock import MagicMock, patch

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from src.resilience.circuit_breaker import (
    CircuitBreaker,
    CircuitOpenError,
    CircuitState,
    CircuitBreakerConfig,
    RetryHandler,
    RetryConfig,
    RetryStrategyType,
    FallbackHandler,
)


class TestCircuitBreaker:
    """Testes para Circuit Breaker."""

    def test_initial_state_is_closed(self):
        """Estado inicial deve ser CLOSED."""
        cb = CircuitBreaker(name="test")
        assert cb.state == CircuitState.CLOSED

    def test_record_success_decrements_failure_count(self):
        """Sucesso deve decrementar contagem de falhas."""
        cb = CircuitBreaker(name="test")
        cb._failure_count = 3
        cb.record_success()
        assert cb._failure_count == 2

    def test_record_failure_increments_count(self):
        """Falha deve incrementar contagem."""
        cb = CircuitBreaker(name="test")
        cb.record_failure()
        assert cb._failure_count == 1

    def test_opens_after_threshold(self):
        """Circuit deve abrir após threshold de falhas."""
        config = CircuitBreakerConfig(failure_threshold=3)
        cb = CircuitBreaker(name="test", config=config)

        for _ in range(3):
            cb.record_failure()

        assert cb.state == CircuitState.OPEN

    def test_open_blocks_calls(self):
        """Calls devem ser bloqueadas quando OPEN."""
        config = CircuitBreakerConfig(failure_threshold=1)
        cb = CircuitBreaker(name="test", config=config)
        cb.record_failure()

        def my_func():
            return "success"

        with pytest.raises(CircuitOpenError):
            cb.call(my_func)

    def test_half_open_after_timeout(self):
        """Deve ir para HALF_OPEN após timeout."""
        config = CircuitBreakerConfig(failure_threshold=1, timeout_seconds=0)
        cb = CircuitBreaker(name="test", config=config)
        cb.record_failure()

        assert cb.state == CircuitState.OPEN

        time.sleep(0.1)
        assert cb.state == CircuitState.HALF_OPEN

    def test_success_in_half_open_closes(self):
        """Sucesso em HALF_OPEN deve fechar circuit."""
        config = CircuitBreakerConfig(
            failure_threshold=1, timeout_seconds=0, success_threshold=1
        )
        cb = CircuitBreaker(name="test", config=config)
        cb.record_failure()

        time.sleep(0.1)
        cb.record_success()

        assert cb.state == CircuitState.CLOSED

    def test_excluded_status_codes_not_counted(self):
        """Status codes excluídos não devem contar como falha."""
        config = CircuitBreakerConfig(failure_threshold=1)
        cb = CircuitBreaker(name="test", config=config)

        cb.record_failure(status_code=400)
        cb.record_failure(status_code=401)
        cb.record_failure(status_code=403)

        assert cb._failure_count == 0

    def test_call_executes_function_in_closed_state(self):
        """Função deve executar quando CLOSED."""
        cb = CircuitBreaker(name="test")

        def my_func():
            return "result"

        result = cb.call(my_func)
        assert result == "result"

    def test_get_stats_returns_correct_info(self):
        """get_stats deve retornar informações corretas."""
        config = CircuitBreakerConfig(failure_threshold=2)
        cb = CircuitBreaker(name="test", config=config)
        cb.record_failure()

        stats = cb.get_stats()

        assert stats["name"] == "test"
        assert stats["failure_count"] == 1
        assert stats["state"] == "closed"


class TestRetryHandler:
    """Testes para Retry Handler."""

    def test_succeeds_on_first_try(self):
        """Deve ter sucesso na primeira tentativa."""
        handler = RetryHandler(config=RetryConfig(max_retries=3))

        def success_func():
            return "success"

        result = handler.execute(success_func)
        assert result == "success"

    def test_retries_on_failure(self):
        """Deve fazer retry após falha."""
        config = RetryConfig(max_retries=3, strategy=RetryStrategyType.FIXED)
        handler = RetryHandler(config=config)

        call_count = 0

        def failing_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception("Fail")
            return "success"

        result = handler.execute(failing_func)

        assert result == "success"
        assert call_count == 3

    def test_raises_after_max_retries(self):
        """Deve-raising após máximo de retries."""
        config = RetryConfig(max_retries=2, strategy=RetryStrategyType.NONE)
        handler = RetryHandler(config=config)

        def always_fail():
            raise Exception("Always fails")

        with pytest.raises(Exception):
            handler.execute(always_fail)

    def test_exponential_backoff(self):
        """Backoff exponencial deve dobrar delay."""
        config = RetryConfig(
            max_retries=3,
            strategy=RetryStrategyType.EXPONENTIAL,
            base_delay_ms=1000,
            jitter=False,
        )
        handler = RetryHandler(config=config)

        delays = []
        original_sleep = time.sleep

        def mock_sleep(sec):
            delays.append(sec)

        with patch.object(time, "sleep", mock_sleep):
            try:
                handler.execute(lambda: (_ for _ in ()).throw(Exception()))
            except:
                pass

        assert delays[0] == 1.0
        assert delays[1] == 2.0
        assert delays[2] == 4.0

    def test_retries_only_specified_exceptions(self):
        """Deve fazer retry apenas para exceções específicas."""
        config = RetryConfig(max_retries=3)
        handler = RetryHandler(config=config)

        call_count = 0

        def specific_fail():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("Specific error")
            return "success"

        result = handler.execute(specific_fail, retryable_exceptions=(ValueError,))

        assert result == "success"


class TestFallbackHandler:
    """Testes para Fallback Handler."""

    def test_returns_primary_when_suceeds(self):
        """Deve retornar resultado primário quando bem-sucedido."""
        fallback = FallbackHandler(ttl_seconds=300)

        result = fallback.execute(lambda: "primary_result")

        assert result == "primary_result"
        assert result.get("from_cache") is False

    def test_uses_cache_on_primary_failure(self):
        """Deve usar cache quando primário falha."""
        fallback = FallbackHandler(ttl_seconds=300)

        fallback.set_cache("test_key", "cached_value")

        result = fallback.execute(
            lambda: (_ for _ in ()).throw(Exception("Primary failed")),
            fallback=lambda: fallback.get_from_cache("test_key"),
            key="test_key",
        )

        assert result.get("from_cache") is True

    def test_cache_expiration(self):
        """Cache deve expirar após TTL."""
        fallback = FallbackHandler(ttl_seconds=0)

        fallback.set_cache("test_key", "value")
        time.sleep(0.1)

        result = fallback.get_from_cache("test_key")

        assert result is None


class TestIntegrationClient:
    """Testes para IntegrationClient."""

    def test_client_initialization(self):
        """Cliente deve inicializar corretamente."""
        from src.resilience.circuit_breaker import IntegrationClient

        client = IntegrationClient("INT-001")

        assert client.integration_id == "INT-001"
        assert client.circuit_breaker is not None
        assert client.retry_handler is not None
        assert client.fallback_handler is not None

    def test_get_health_status(self):
        """get_health_status deve retornar status."""
        from src.resilience.circuit_breaker import IntegrationClient

        client = IntegrationClient("INT-001")
        status = client.get_health_status()

        assert "integration_id" in status
        assert "circuit_breaker" in status
