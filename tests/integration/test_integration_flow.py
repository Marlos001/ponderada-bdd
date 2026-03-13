"""
Testes de Integração - Fluxo de Integração SPED

Testa o fluxo completo de integração:
1. Upload → Polling → Resultados → Validação
"""

import pytest
import time
from unittest.mock import MagicMock, patch, Mock
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from src.services.integration_flow import (
    IntegrationFlowService,
    IntegrationFlowConfig,
    PollingHandler,
    ProcessResult,
    ProcessStatus,
    IntegrationFlowValidator,
    PollingTimeoutError,
    FlowError,
)


class TestIntegrationFlowService:
    """Testes para IntegrationFlowService."""

    @pytest.fixture
    def mock_responses(self):
        """Fixtures para respostas mockadas."""
        return {
            "upload_success": {
                "processos": [
                    {
                        "id": 12345,
                        "nome": "SPED_001.txt",
                        "dataHoraCriacao": "13-03-2026 10:00:00",
                        "arquivoId": 999,
                    }
                ]
            },
            "status_processing": {
                "id": 12345,
                "status": 150,
                "dataHoraCriacao": "13-03-2026 10:00:00",
                "dataHoraInicio": "13-03-2026 10:00:01",
            },
            "status_completed": {
                "id": 12345,
                "status": 201,
                "dataHoraCriacao": "13-03-2026 10:00:00",
                "dataHoraInicio": "13-03-2026 10:00:01",
                "dataHoraFim": "13-03-2026 10:00:30",
                "quantidadeResultado": 5,
                "diagnostico": {
                    "erro": 2,
                    "advertencia": 1,
                    "relatorio": 1,
                    "beneficio": 1,
                },
            },
            "resultados": [
                {"diagnostico": "R", "codigo": 1001, "auditoriaId": 1},
                {"diagnostico": "R", "codigo": 1002, "auditoriaId": 2},
                {"diagnostico": "Y", "codigo": 2001, "auditoriaId": 3},
                {"diagnostico": "W", "codigo": 3001, "auditoriaId": 4},
                {"diagnostico": "G", "codigo": 4001, "auditoriaId": 5},
            ],
            "analitico": {
                "cabecalho": ["REG", "CNPJ"],
                "dados": [["0001", "12345678901234"]],
            },
        }

    def test_full_flow_execution(self, mock_responses):
        """Fluxo completo deve executar corretamente."""
        flow = IntegrationFlowService()

        upload_func = Mock(return_value=mock_responses["upload_success"])
        get_status_func = Mock(return_value=mock_responses["status_completed"])
        get_result_func = Mock(return_value=mock_responses["resultados"])

        result = flow.execute_simple_flow(
            upload_func=upload_func, get_status_func=get_status_func
        )

        assert result.status == ProcessStatus.CONCLUIDO
        assert result.processo_id == 12345
        assert result.quantidade_resultado == 5

        upload_func.assert_called_once()

    def test_polling_with_completion(self, mock_responses):
        """Polling deve completar quando status = 201."""
        handler = PollingHandler()

        call_count = 0

        def get_status(process_id):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                return mock_responses["status_processing"]
            return mock_responses["status_completed"]

        result = handler.wait_for_completion(12345, get_status)

        assert result.status == ProcessStatus.CONCLUIDO
        assert result.retries == 2

    def test_polling_timeout(self, mock_responses):
        """Polling deve lançar timeout após max_polls."""
        handler = PollingHandler(config=IntegrationFlowConfig(max_polls=3))

        def get_status(process_id):
            return mock_responses["status_processing"]

        with pytest.raises(PollingTimeoutError):
            handler.wait_for_completion(12345, get_status)

    def test_exponential_backoff_polling(self, mock_responses):
        """Polling deve usar backoff exponencial."""
        config = IntegrationFlowConfig(
            poll_interval_seconds=1, max_polls=3, exponential_backoff=True
        )

        handler = PollingHandler(config=config)

        call_count = 0

        def get_status(process_id):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                return mock_responses["status_processing"]
            return mock_responses["status_completed"]

        start = time.time()
        result = handler.wait_for_completion(12345, get_status)
        elapsed = time.time() - start

        assert elapsed >= 1.5

    def test_validation_consistency_success(self, mock_responses):
        """Validação de consistência deve passar."""
        process_result = ProcessResult(
            processo_id=12345,
            status=ProcessStatus.CONCLUIDO,
            data_hora_criacao="2026-03-13T10:00:00",
            quantidade_resultado=5,
            diagnostico={"erro": 2, "advertencia": 1, "relatorio": 1, "beneficio": 1},
            duracao_ms=30000,
        )

        resultados = mock_responses["resultados"]

        validation = IntegrationFlowValidator.validate_consistency(
            process_result, resultados
        )

        assert validation["valid"] is True
        assert len(validation["errors"]) == 0

    def test_validation_consistency_failure(self, mock_responses):
        """Validação de consistência deve falhar com dados incorretos."""
        process_result = ProcessResult(
            processo_id=12345,
            status=ProcessStatus.CONCLUIDO,
            data_hora_criacao="2026-03-13T10:00:00",
            quantidade_resultado=10,
            diagnostico={"erro": 5, "advertencia": 5, "relatorio": 0, "beneficio": 0},
            duracao_ms=30000,
        )

        resultados = mock_responses["resultados"]

        validation = IntegrationFlowValidator.validate_consistency(
            process_result, resultados
        )

        assert validation["valid"] is False
        assert len(validation["errors"]) > 0

    def test_validation_sla_within_limit(self, mock_responses):
        """Validação de SLA deve passar dentro do limite."""
        process_result = ProcessResult(
            processo_id=12345,
            status=ProcessStatus.CONCLUIDO,
            data_hora_criacao="2026-03-13T10:00:00",
            duracao_ms=250000,
        )

        validation = IntegrationFlowValidator.validate_sla(
            process_result, sla_timeout_ms=300000
        )

        assert validation["valid"] is True

    def test_validation_sla_exceeded(self, mock_responses):
        """Validação de SLA deve falhar quando excedido."""
        process_result = ProcessResult(
            processo_id=12345,
            status=ProcessStatus.CONCLUIDO,
            data_hora_criacao="2026-03-13T10:00:00",
            duracao_ms=350000,
        )

        validation = IntegrationFlowValidator.validate_sla(
            process_result, sla_timeout_ms=300000
        )

        assert validation["valid"] is False
        assert validation["exceeded_by_ms"] == 50000


class TestProcessStatus:
    """Testes para ProcessStatus."""

    def test_status_mapping(self):
        """Mapeamento de status deve funcionar."""
        assert ProcessStatus(201) == ProcessStatus.CONCLUIDO

        status = ProcessStatus(150)
        assert status == ProcessStatus.EM_ANDAMENTO


class TestProcessResult:
    """Testes para ProcessResult."""

    def test_process_result_creation(self):
        """ProcessResult deve ser criado corretamente."""
        result = ProcessResult(
            processo_id=12345,
            status=ProcessStatus.CONCLUIDO,
            data_hora_criacao="2026-03-13T10:00:00",
            quantidade_resultado=5,
            duracao_ms=30000,
        )

        assert result.processo_id == 12345
        assert result.status == ProcessStatus.CONCLUIDO
        assert result.quantidade_resultado == 5


class TestIntegrationFlowConfig:
    """Testes para IntegrationFlowConfig."""

    def test_default_config(self):
        """Configuração padrão deve ter valores corretos."""
        config = IntegrationFlowConfig()

        assert config.poll_interval_seconds == 5
        assert config.poll_timeout_seconds == 300
        assert config.max_polls == 60
        assert config.exponential_backoff is True

    def test_custom_config(self):
        """Configuração customizada deve funcionar."""
        config = IntegrationFlowConfig(
            poll_interval_seconds=10, poll_timeout_seconds=600, max_polls=30
        )

        assert config.poll_interval_seconds == 10
        assert config.poll_timeout_seconds == 600
        assert config.max_polls == 30
