"""
Testes Unitários - Contratos de Integração

Valida os contratos de integração quanto a:
- Estrutura
- Versionamento
- Validação de headers
- Retry decisions
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from src.contracts.integration_contracts import (
    IntegrationContract,
    INTEGRATION_CONTRACTS,
    get_contract,
    validate_integration,
    EndpointContract,
    AuthContract,
    SLAContract,
    ExceptionHandlingContract,
    QualityMetricsContract,
    VersioningContract,
    Protocol,
    AuthType,
    RetryStrategy,
)


class TestIntegrationContracts:
    """Testes para contratos de integração."""

    def test_all_contracts_defined(self):
        """Todos os contratos devem estar definidos."""
        assert "INT-001" in INTEGRATION_CONTRACTS
        assert "INT-002" in INTEGRATION_CONTRACTS
        assert "INT-003" in INTEGRATION_CONTRACTS
        assert "INT-004" in INTEGRATION_CONTRACTS
        assert "INT-005" in INTEGRATION_CONTRACTS
        assert "INT-006" in INTEGRATION_CONTRACTS

    def test_get_contract_returns_correct_contract(self):
        """get_contract deve retornar contrato correto."""
        contract = get_contract("INT-001")

        assert contract is not None
        assert contract.integration_id == "INT-001"
        assert contract.name == "Web Application → Upload API"

    def test_contract_has_version_signature(self):
        """Contrato deve ter assinatura de versão."""
        contract = get_contract("INT-001")

        assert contract.version_info is not None
        assert contract.version_info.api_version == "v1"
        assert contract.version_info.contract_version == "1.0.0"

    def test_contract_versioning_signature(self):
        """Versioning deve gerar assinatura."""
        contract = get_contract("INT-001")

        signature = contract.get_version_signature()

        assert signature is not None
        assert len(signature) > 0

    def test_upload_api_endpoints(self):
        """INT-001 deve ter endpoints corretos."""
        contract = get_contract("INT-001")

        assert len(contract.endpoints) == 2

        endpoint_paths = [e.path for e in contract.endpoints]
        assert "/api/v1/upload" in endpoint_paths
        assert "/api/v1/upload/base64" in endpoint_paths

    def test_result_api_endpoints(self):
        """INT-002 deve ter endpoints de resultado."""
        contract = get_contract("INT-002")

        assert len(contract.endpoints) == 2

        endpoint_paths = [e.path for e in contract.endpoints]
        assert "/api/v1/resultado/processo" in endpoint_paths[0]

    def test_protocol_is_https(self):
        """APIs devem usar HTTPS."""
        for contract_id in ["INT-001", "INT-002", "INT-003"]:
            contract = get_contract(contract_id)
            assert contract.protocol == Protocol.HTTPS

    def test_grpc_for_internal(self):
        """Comunicação interna deve usar gRPC."""
        contract = get_contract("INT-004")
        assert contract.protocol == Protocol.GRPC


class TestAuthContracts:
    """Testes para contratos de autenticação."""

    def test_upload_api_requires_api_key(self):
        """INT-001 deve requerer API key."""
        contract = get_contract("INT-001")

        assert contract.auth is not None
        assert contract.auth.auth_type == AuthType.API_KEY
        assert "app-key" in contract.auth.required_headers
        assert "account-key" in contract.auth.required_headers

    def test_validate_headers_success(self):
        """Validação de headers deve funcionar."""
        contract = get_contract("INT-001")

        headers = {"app-key": "test-key", "account-key": "test-account"}

        assert contract.auth.validate_headers(headers) is True

    def test_validate_headers_failure(self):
        """Validação deve falhar com headers faltando."""
        contract = get_contract("INT-001")

        headers = {"app-key": "test-key"}

        assert contract.auth.validate_headers(headers) is False


class TestSLAContracts:
    """Testes para SLAs."""

    def test_upload_api_timeout(self):
        """INT-001 deve ter timeout de 60s."""
        contract = get_contract("INT-001")

        assert contract.sla.timeout_seconds == 60
        assert contract.sla.timeout_ms == 60000

    def test_core_api_timeout(self):
        """INT-003 deve ter timeout de 30s."""
        contract = get_contract("INT-003")

        assert contract.sla.timeout_seconds == 30
        assert contract.sla.max_response_time_ms == 5000

    def test_availability_target(self):
        """Todas as APIs devem ter 99.5% de disponibilidade."""
        for contract_id in ["INT-001", "INT-002", "INT-003"]:
            contract = get_contract(contract_id)
            assert contract.sla.availability_target == "99.5%"

    def test_retry_configured(self):
        """Retry deve estar configurado."""
        contract = get_contract("INT-001")

        assert contract.sla.max_retries == 3
        assert contract.sla.retry_strategy == RetryStrategy.EXPONENTIAL


class TestExceptionHandling:
    """Testes para tratamento de exceções."""

    def test_retryable_errors_defined(self):
        """Erros retentáveis devem estar definidos."""
        contract = get_contract("INT-001")

        assert 500 in contract.exception_handling.retryable_errors
        assert 502 in contract.exception_handling.retryable_errors
        assert 503 in contract.exception_handling.retryable_errors

    def test_non_retryable_errors(self):
        """Erros não retentáveis devem estar definidos."""
        contract = get_contract("INT-001")

        assert 400 in contract.exception_handling.non_retryable_errors
        assert 401 in contract.exception_handling.non_retryable_errors
        assert 403 in contract.exception_handling.non_retryable_errors

    def test_should_retry(self):
        """should_retry deve funcionar."""
        contract = get_contract("INT-001")

        assert contract.should_retry(500) is True
        assert contract.should_retry(503) is True
        assert contract.should_retry(400) is False
        assert contract.should_retry(200) is False

    def test_circuit_breaker_error(self):
        """Erros que disparam circuit breaker."""
        contract = get_contract("INT-002")

        assert contract.is_circuit_breaker_error(500) is True
        assert contract.is_circuit_breaker_error(502) is True
        assert contract.is_circuit_breaker_error(503) is True


class TestQualityMetrics:
    """Testes para métricas de qualidade."""

    def test_latency_thresholds(self):
        """Thresholds de latência devem estar configurados."""
        contract = get_contract("INT-001")

        assert contract.quality_metrics.latency_p95_threshold_ms == 8000
        assert contract.quality_metrics.latency_p99_threshold_ms == 15000

    def test_error_rate_threshold(self):
        """Taxa de erro deve estar configurada."""
        contract = get_contract("INT-001")

        assert contract.quality_metrics.error_rate_threshold_percent == 0.5

    def test_check_latency(self):
        """Verificação de latência."""
        contract = get_contract("INT-001")

        assert contract.quality_metrics.check_latency(5000) is True
        assert contract.quality_metrics.check_latency(15000) is False

    def test_check_error_rate(self):
        """Verificação de taxa de erro."""
        contract = get_contract("INT-001")

        assert contract.quality_metrics.check_error_rate(0.3) is True
        assert contract.quality_metrics.check_error_rate(1.0) is False


class TestValidateIntegration:
    """Testes para função validate_integration."""

    def test_validate_successful_request(self):
        """Requisição bem-sucedida deve ser válida."""
        result = validate_integration("INT-001", status_code=200, latency_ms=3000)

        assert result["valid"] is True
        assert result["should_retry"] is False
        assert result["should_circuit_break"] is False

    def test_validate_retry_needed(self):
        """Erro 503 deve acionar retry."""
        result = validate_integration("INT-001", status_code=503, latency_ms=3000)

        assert result["valid"] is True
        assert result["should_retry"] is True
        assert result["should_circuit_break"] is True

    def test_validate_non_retryable_error(self):
        """Erro 400 não deve acionar retry."""
        result = validate_integration("INT-001", status_code=400, latency_ms=3000)

        assert result["valid"] is False
        assert result["should_retry"] is False

    def test_validate_timeout(self):
        """Timeout deve ser retornado no resultado."""
        result = validate_integration("INT-001", status_code=200, latency_ms=3000)

        assert "sla_timeout_ms" in result
        assert result["sla_timeout_ms"] == 60000

    def test_validate_contract_version(self):
        """Versão do contrato deve estar no resultado."""
        result = validate_integration("INT-001", status_code=200, latency_ms=3000)

        assert "contract_version" in result


class TestEndpointContracts:
    """Testes para contratos de endpoint."""

    def test_endpoint_version_signature(self):
        """Endpoint deve gerar assinatura."""
        endpoint = EndpointContract(
            path="/api/v1/upload", method="POST", response_schema={"type": "object"}
        )

        signature = endpoint.get_version_signature()

        assert signature is not None
        assert len(signature) > 0

    def test_endpoint_timeout(self):
        """Endpoint deve ter timeout configurado."""
        endpoint = EndpointContract(
            path="/api/v1/upload", method="POST", timeout_ms=60000
        )

        assert endpoint.timeout_ms == 60000


class TestVersioning:
    """Testes para versionamento."""

    def test_full_version(self):
        """get_full_version deve retornar versão completa."""
        contract = get_contract("INT-001")

        full_version = contract.version_info.get_full_version()

        assert full_version == "v1-1.0.0"

    def test_signature_generation(self):
        """get_signature deve gerar assinatura."""
        contract = get_contract("INT-001")

        signature = contract.version_info.get_signature()

        assert signature is not None
        assert len(signature) > 0
