"""
Padrões de Resiliência para Integrações ASIS TaxTech

Módulos implementando:
- Circuit Breaker (CLOSED, OPEN, HALF_OPEN)
- Retry com backoff exponencial
- Fallback com cache
- Timeout configurável
"""

import time
import threading
from enum import Enum
from typing import Callable, Any, Dict, Optional, List
from dataclasses import dataclass, field
import logging

logger = logging.getLogger(__name__)


class CircuitState(str, Enum):
    """Estados do Circuit Breaker."""

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half-open"


class RetryStrategyType(str, Enum):
    """Tipos de estratégia de retry."""

    NONE = "none"
    FIXED = "fixed"
    EXPONENTIAL = "exponential"
    FIBONACCI = "fibonacci"


@dataclass
class CircuitBreakerConfig:
    """Configuração do Circuit Breaker."""

    failure_threshold: int = 5
    success_threshold: int = 2
    timeout_seconds: int = 30
    half_open_max_calls: int = 3
    excluded_status_codes: List[int] = field(default_factory=lambda: [400, 401, 403])


@dataclass
class RetryConfig:
    """Configuração de Retry."""

    max_retries: int = 3
    strategy: RetryStrategyType = RetryStrategyType.EXPONENTIAL
    base_delay_ms: int = 1000
    max_delay_ms: int = 10000
    jitter: bool = True


class CircuitBreaker:
    """
    Implementação de Circuit Breaker com estados CLOSED, OPEN e HALF_OPEN.

    Estados:
    - CLOSED: Funcionando normalmente, requisições passam
    - OPEN: Falhas excederam threshold, requisições bloqueadas
    - HALF_OPEN: Após timeout, Permite testar recuperação

    Usage:
        cb = CircuitBreaker()
        try:
            result = cb.call(my_function, arg1, arg2)
        except CircuitOpenError:
            # Circuit está aberto, fallback
    """

    def __init__(
        self, name: str = "default", config: Optional[CircuitBreakerConfig] = None
    ):
        self.name = name
        self.config = config or CircuitBreakerConfig()
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time = 0
        self._lock = threading.Lock()
        self._half_open_calls = 0

        self._state_change_listeners: List[
            Callable[[CircuitState, CircuitState], None]
        ] = []

    @property
    def state(self) -> CircuitState:
        """Retorna estado atual do circuit."""
        with self._lock:
            if self._state == CircuitState.OPEN:
                if time.time() - self._last_failure_time >= self.config.timeout_seconds:
                    self._transition_to(CircuitState.HALF_OPEN)
            return self._state

    def _transition_to(self, new_state: CircuitState):
        """Transiciona para novo estado."""
        old_state = self._state
        self._state = new_state

        if old_state != new_state:
            logger.info(
                f"Circuit '{self.name}': {old_state.value} -> {new_state.value}"
            )

            for listener in self._state_change_listeners:
                try:
                    listener(old_state, new_state)
                except Exception as e:
                    logger.error(f"State listener error: {e}")

            if new_state == CircuitState.CLOSED:
                self._failure_count = 0
                self._success_count = 0
            elif new_state == CircuitState.HALF_OPEN:
                self._half_open_calls = 0

    def record_success(self):
        """Registra sucesso."""
        with self._lock:
            if self._state == CircuitState.HALF_OPEN:
                self._success_count += 1
                if self._success_count >= self.config.success_threshold:
                    self._transition_to(CircuitState.CLOSED)
            elif self._state == CircuitState.CLOSED:
                self._failure_count = max(0, self._failure_count - 1)

    def record_failure(self, status_code: Optional[int] = None):
        """Registra falha."""
        if status_code and status_code in self.config.excluded_status_codes:
            return

        with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.time()

            if self._state == CircuitState.HALF_OPEN:
                self._transition_to(CircuitState.OPEN)
            elif self._state == CircuitState.CLOSED:
                if self._failure_count >= self.config.failure_threshold:
                    self._transition_to(CircuitState.OPEN)

    def call(self, func: Callable, *args, **kwargs) -> Any:
        """
        Executa função com proteção do circuit breaker.

        Raises:
            CircuitOpenError: Se circuit está aberto
            Exception: Se função falhar
        """
        if self.state == CircuitState.OPEN:
            raise CircuitOpenError(f"Circuit '{self.name}' is OPEN")

        if self.state == CircuitState.HALF_OPEN:
            with self._lock:
                if self._half_open_calls >= self.config.half_open_max_calls:
                    raise CircuitOpenError(
                        f"Circuit '{self.name}' is HALF_OPEN - max calls reached"
                    )
                self._half_open_calls += 1

        try:
            result = func(*args, **kwargs)
            self.record_success()
            return result
        except Exception as e:
            self.record_failure()
            raise

    def add_state_listener(
        self, listener: Callable[[CircuitState, CircuitState], None]
    ):
        """Adiciona listener para mudanças de estado."""
        self._state_change_listeners.append(listener)

    def reset(self):
        """Reseta o circuit breaker."""
        with self._lock:
            self._state = CircuitState.CLOSED
            self._failure_count = 0
            self._success_count = 0
            self._half_open_calls = 0

    def get_stats(self) -> Dict:
        """Retorna estatísticas do circuit."""
        with self._lock:
            return {
                "name": self.name,
                "state": self.state.value,
                "failure_count": self._failure_count,
                "success_count": self._success_count,
                "last_failure_time": self._last_failure_time,
            }


class CircuitOpenError(Exception):
    """Exceção lançada quando circuit breaker está aberto."""

    pass


class RetryHandler:
    """
    Implementa Retry com múltiplas estratégias.

    Estratégias:
    - FIXED: Intervalo fixo entre tentativas
    - EXPONENTIAL: Delay dobra a cada tentativa (1s, 2s, 4s, 8s...)
    - FIBONACCI: Delay segue sequência de Fibonacci

    Usage:
        retry = RetryHandler(config=RetryConfig(max_retries=3, strategy=RetryStrategyType.EXPONENTIAL))
        result = retry.execute(my_function, arg1, arg2)
    """

    def __init__(self, config: Optional[RetryConfig] = None):
        self.config = config or RetryConfig()

    def _calculate_delay(self, attempt: int) -> float:
        """Calcula delay baseado na estratégia."""
        if self.config.strategy == RetryStrategyType.NONE:
            return 0

        if self.config.strategy == RetryStrategyType.FIXED:
            base = self.config.base_delay_ms

        elif self.config.strategy == RetryStrategyType.EXPONENTIAL:
            base = self.config.base_delay_ms * (2**attempt)

        elif self.config.strategy == RetryStrategyType.FIBONACCI:
            fib = [1, 1, 2, 3, 5, 8, 13, 21]
            base = self.config.base_delay_ms * fib[min(attempt, len(fib) - 1)]

        else:
            base = self.config.base_delay_ms

        delay = min(base, self.config.max_delay_ms)

        if self.config.jitter:
            import random

            jitter = delay * 0.1
            delay += random.uniform(-jitter, jitter)

        return delay / 1000

    def execute(
        self,
        func: Callable,
        *args,
        retryable_exceptions: tuple = (Exception,),
        **kwargs,
    ) -> Any:
        """
        Executa função com retry.

        Args:
            func: Função a executar
            *args: Argumentos posicionais
            retryable_exceptions: Exceções que acionam retry
            **kwargs: Argumentos nomeados

        Returns:
            Resultado da função

        Raises:
            Exception: Se todas as tentativas falharem
        """
        last_exception = None

        for attempt in range(self.config.max_retries + 1):
            try:
                result = func(*args, **kwargs)

                if attempt > 0:
                    logger.info(f"Retry succeeded on attempt {attempt + 1}")

                return result

            except retryable_exceptions as e:
                last_exception = e

                if attempt < self.config.max_retries:
                    delay = self._calculate_delay(attempt)
                    logger.warning(
                        f"Attempt {attempt + 1} failed: {e}. "
                        f"Retrying in {delay:.2f}s (attempt {attempt + 2}/{self.config.max_retries + 1})"
                    )
                    time.sleep(delay)
                else:
                    logger.error(f"All {self.config.max_retries + 1} attempts failed")

        raise last_exception


class FallbackHandler:
    """
    Implementa padrão Fallback com cache.

    Usage:
        fallback = FallbackHandler(ttl_seconds=300)
        result = fallback.execute(
            lambda: api_call(),
            fallback=lambda: cache.get(key),
            key="result_key"
        )
    """

    def __init__(self, ttl_seconds: int = 300):
        self._cache: Dict[str, tuple] = {}
        self._ttl = ttl_seconds

    def get_from_cache(self, key: str) -> Optional[Any]:
        """Retorna valor do cache se disponível e não expirado."""
        if key in self._cache:
            value, timestamp = self._cache[key]
            if time.time() - timestamp < self._ttl:
                logger.info(f"Cache hit for key: {key}")
                return value
            else:
                del self._cache[key]
                logger.info(f"Cache expired for key: {key}")
        return None

    def set_cache(self, key: str, value: Any):
        """Armazena valor no cache."""
        self._cache[key] = (value, time.time())
        logger.info(f"Cached value for key: {key}")

    def execute(
        self,
        func: Callable,
        fallback: Optional[Callable] = None,
        key: Optional[str] = None,
        *args,
        **kwargs,
    ) -> Any:
        """
        Executa função com fallback.

        Args:
            func: Função principal
            fallback: Função fallback (ex: cache)
            key: Chave para cache
            *args, **kwargs: Argumentos
        """
        if key:
            cached = self.get_from_cache(key)
            if cached is not None:
                cached["from_cache"] = True
                return cached

        try:
            result = func(*args, **kwargs)

            if key and result is not None:
                self.set_cache(key, result)

            result["from_cache"] = False
            return result

        except Exception as e:
            logger.warning(f"Primary function failed: {e}")

            if fallback:
                logger.info("Attempting fallback...")
                return fallback()

            raise


class IntegrationClient:
    """
    Cliente de integração completo com resiliência.

    Combina:
    - Circuit Breaker
    - Retry
    - Fallback

    Usage:
        client = IntegrationClient("INT-001", contract=INT_001_UPLOAD_API)
        result = client.call(lambda: upload_file(file))
    """

    def __init__(self, integration_id: str, contract=None):
        self.integration_id = integration_id
        self.contract = contract
        self.circuit_breaker = CircuitBreaker(name=integration_id)
        self.retry_handler = RetryHandler()
        self.fallback_handler = FallbackHandler()

    def call(
        self,
        func: Callable,
        use_retry: bool = True,
        use_circuit_breaker: bool = True,
        *args,
        **kwargs,
    ) -> Any:
        """Executa chamada com todos os padrões de resiliência."""

        def execute_with_retry():
            return self.retry_handler.execute(func, *args, **kwargs)

        if use_circuit_breaker:
            if use_retry:
                return self.circuit_breaker.call(execute_with_retry)
            else:
                return self.circuit_breaker.call(func, *args, **kwargs)
        else:
            if use_retry:
                return self.retry_handler.execute(func, *args, **kwargs)
            else:
                return func(*args, **kwargs)

    def call_with_fallback(
        self,
        func: Callable,
        fallback: Callable,
        cache_key: Optional[str] = None,
        *args,
        **kwargs,
    ) -> Any:
        """Executa com fallback."""
        return self.fallback_handler.execute(
            lambda: self.call(func, *args, **kwargs), fallback=fallback, key=cache_key
        )

    def get_health_status(self) -> Dict:
        """Retorna status de saúde do cliente."""
        return {
            "integration_id": self.integration_id,
            "circuit_breaker": self.circuit_breaker.get_stats(),
        }
