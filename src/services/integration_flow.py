"""
Serviço de Processamento de Integração SPED

Orquestra o fluxo completo de processamento:
1. Upload do arquivo
2. Polling de status
3. Consulta de resultados
4. Confirmação
"""

import time
import logging
from typing import Callable, Any, Dict, List, Optional
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

logger = logging.getLogger(__name__)


class ProcessStatus(str, Enum):
    """Status de processamento."""

    CRIADO = "criado"
    EM_ANDAMENTO = "em_andamento"
    CONCLUIDO = "concluido"
    FALHA = "falha"
    FALHA_CONTROLADA = "falha_controlada"


@dataclass
class ProcessResult:
    """Resultado do processamento."""

    processo_id: int
    status: ProcessStatus
    data_hora_criacao: str
    data_hora_inicio: Optional[str] = None
    data_hora_fim: Optional[str] = None
    quantidade_resultado: int = 0
    diagnostico: Dict = field(default_factory=dict)
    razao_social: Optional[str] = None
    cnpj: Optional[str] = None
    uf: Optional[str] = None
    mes_ref: Optional[str] = None
    duracao_ms: int = 0
    tempo_espera_ms: int = 0
    retries: int = 0


@dataclass
class IntegrationFlowConfig:
    """Configuração do fluxo de integração."""

    poll_interval_seconds: int = 5
    poll_timeout_seconds: int = 300
    max_polls: int = 60
    exponential_backoff: bool = True
    max_backoff_seconds: int = 30
    include_diagnostics: bool = True


class PollingHandler:
    """
    Handler para polling de status de processo.

    Implementa:
    - Intervalo fixo ou exponencial
    - Timeout configurável
    - Contagem de tentativas
    - early return em status terminal

    Usage:
        polling = PollingHandler(config=IntegrationFlowConfig())
        result = polling.wait_for_completion(
            process_id=12345,
            get_status=lambda pid: api.get_process_status(pid)
        )
    """

    def __init__(self, config: Optional[IntegrationFlowConfig] = None):
        self.config = config or IntegrationFlowConfig()

    def wait_for_completion(
        self, process_id: int, get_status: Callable[[int], Dict]
    ) -> ProcessResult:
        """
        Espera até o processo completar ou timeout.

        Args:
            process_id: ID do processo
            get_status: Função que retorna status do processo

        Returns:
            ProcessResult com dados do processo
        """
        logger.info(f"Starting polling for process {process_id}")

        start_time = time.time()
        poll_count = 0
        current_interval = self.config.poll_interval_seconds

        while poll_count < self.config.max_polls:
            poll_count += 1

            try:
                status_data = get_status(process_id)
                status_code = status_data.get("status", 0)

                if self._is_terminal_status(status_code):
                    elapsed_ms = int((time.time() - start_time) * 1000)
                    logger.info(
                        f"Process {process_id} reached terminal status {status_code} "
                        f"after {poll_count} polls ({elapsed_ms}ms)"
                    )
                    return self._build_result(status_data, elapsed_ms, poll_count)

                elapsed_seconds = time.time() - start_time
                if elapsed_seconds >= self.config.poll_timeout_seconds:
                    logger.warning(f"Polling timeout for process {process_id}")
                    raise PollingTimeoutError(
                        f"Process {process_id} did not complete within "
                        f"{self.config.poll_timeout_seconds}s"
                    )

                logger.debug(
                    f"Process {process_id} status: {status_code}, "
                    f"poll {poll_count}/{self.config.max_polls}"
                )

                if self.config.exponential_backoff:
                    wait_time = min(current_interval, self.config.max_backoff_seconds)
                    current_interval *= 1.5
                else:
                    wait_time = self.config.poll_interval_seconds

                time.sleep(wait_time)

            except Exception as e:
                logger.error(f"Error polling process {process_id}: {e}")
                raise

        raise PollingTimeoutError(
            f"Process {process_id} did not complete after {poll_count} polls"
        )

    def _is_terminal_status(self, status_code: int) -> bool:
        """Verifica se status é terminal."""
        return status_code == 201 or status_code >= 400

    def _build_result(
        self, status_data: Dict, elapsed_ms: int, polls: int
    ) -> ProcessResult:
        """Constrói ProcessResult a partir dos dados da API."""
        status = status_data.get("status", 0)

        if status == 201:
            process_status = ProcessStatus.CONCLUIDO
        elif status >= 400:
            process_status = ProcessStatus.FALHA
        elif status >= 100:
            process_status = ProcessStatus.EM_ANDAMENTO
        else:
            process_status = ProcessStatus.CRIADO

        return ProcessResult(
            processo_id=status_data.get("id", 0),
            status=process_status,
            data_hora_criacao=status_data.get("dataHoraCriacao", ""),
            data_hora_inicio=status_data.get("dataHoraInicio"),
            data_hora_fim=status_data.get("dataHoraFim"),
            quantidade_resultado=status_data.get("quantidadeResultado", 0),
            diagnostico=status_data.get("diagnostico", {}),
            razao_social=status_data.get("razaoSocial"),
            cnpj=status_data.get("cnpj"),
            uf=status_data.get("uf"),
            mes_ref=status_data.get("mesRef"),
            duracao_ms=elapsed_ms,
            tempo_espera_ms=elapsed_ms,
            retries=polls - 1,
        )


class PollingTimeoutError(Exception):
    """Exceção quando polling excede timeout."""

    pass


class IntegrationFlowService:
    """
    Serviço que orchestrates o fluxo completo de integração.

    Fluxo:
    1. Upload arquivo → processoId
    2. Polling status →wait for completion
    3. Consulta resultados sintéticos
    4. Consulta resultados analíticos (opcional)
    5. Confirmação (callback/email/webhook)

    Usage:
        flow = IntegrationFlowService(config)
        result = await flow.execute_full_flow(
            file_content=sped_content,
            on_complete=send_notification
        )
    """

    def __init__(self, config: Optional[IntegrationFlowConfig] = None):
        self.config = config or IntegrationFlowConfig()
        self.polling_handler = PollingHandler(config)

    def execute_full_flow(
        self,
        upload_func: Callable,
        get_status_func: Callable[[int], Dict],
        get_result_func: Callable[[int], List[Dict]],
        get_analitico_func: Optional[Callable[[int, int], Dict]] = None,
        on_complete_callback: Optional[Callable] = None,
        **upload_kwargs,
    ) -> Dict:
        """
        Executa fluxo completo de processamento SPED.

        Args:
            upload_func: Função para upload do arquivo
            get_status_func: Função para consultar status
            get_result_func: Função para consultar resultados
            get_analitico_func: Função opcional para resultados analíticos
            on_complete_callback: Callback quando processamento completa
            **upload_kwargs: Argumentos para função de upload

        Returns:
            Dict com resultado completo do fluxo
        """
        flow_start = time.time()
        flow_id = f"flow_{int(flow_start)}"

        logger.info(f"[{flow_id}] Starting full integration flow")

        # Step 1: Upload
        upload_start = time.time()
        try:
            upload_response = upload_func(**upload_kwargs)
            upload_duration = int((time.time() - upload_start) * 1000)

            if not upload_response.get("processos"):
                raise FlowError("Upload response missing 'processos'")

            processo = upload_response["processos"][0]
            processo_id = processo["id"]

            logger.info(
                f"[{flow_id}] Upload completed: processoId={processo_id}, "
                f"duration={upload_duration}ms"
            )

        except Exception as e:
            logger.error(f"[{flow_id}] Upload failed: {e}")
            raise FlowError(f"Upload failed: {e}")

        # Step 2: Polling
        try:
            process_result = self.polling_handler.wait_for_completion(
                process_id=processo_id, get_status=get_status_func
            )

            logger.info(
                f"[{flow_id}] Polling completed: status={process_result.status}, "
                f"duration={process_result.duracao_ms}ms"
            )

        except PollingTimeoutError as e:
            logger.error(f"[{flow_id}] Polling timeout: {e}")
            raise FlowError(f"Polling timeout: {e}")

        except Exception as e:
            logger.error(f"[{flow_id}] Polling error: {e}")
            raise FlowError(f"Polling error: {e}")

        # Step 3: Consulta Resultados Sintéticos
        try:
            sinteticos = get_result_func(processo_id)
            logger.info(f"[{flow_id}] Retrieved {len(sinteticos)} synthetic results")
        except Exception as e:
            logger.error(f"[{flow_id}] Error fetching results: {e}")
            raise FlowError(f"Error fetching results: {e}")

        # Step 4: Consulta Resultados Analíticos (opcional)
        analiticos = []
        if get_analitico_func and process_result.quantidade_resultado > 0:
            try:
                for resultado in sinteticos:
                    auditoria_id = resultado.get("auditoriaId")
                    if auditoria_id:
                        analitico = get_analitico_func(processo_id, auditoria_id)
                        analiticos.append(analitico)

                logger.info(
                    f"[{flow_id}] Retrieved {len(analiticos)} analytical results"
                )
            except Exception as e:
                logger.warning(f"[{flow_id}] Error fetching analytical results: {e}")

        # Step 5: Callback de conclusão
        if on_complete_callback:
            try:
                on_complete_callback(process_result, sinteticos, analiticos)
                logger.info(f"[{flow_id}] Completion callback executed")
            except Exception as e:
                logger.warning(f"[{flow_id}] Callback error (non-fatal): {e}")

        flow_duration = int((time.time() - flow_start) * 1000)

        # Resultado final
        return {
            "flow_id": flow_id,
            "processo_id": processo_id,
            "status": process_result.status.value,
            "upload_duration_ms": upload_duration,
            "processing_duration_ms": process_result.duracao_ms,
            "total_duration_ms": flow_duration,
            "poll_count": process_result.retries + 1,
            "quantidade_resultado": process_result.quantidade_resultado,
            "diagnostico": process_result.diagnostico,
            "resultados_sinteticos": sinteticos,
            "resultados_analiticos": analiticos,
            "timestamp": datetime.utcnow().isoformat(),
        }

    def execute_simple_flow(
        self,
        upload_func: Callable,
        get_status_func: Callable[[int], Dict],
        **upload_kwargs,
    ) -> ProcessResult:
        """
        Executa fluxo simplificado (upload + polling).

        Retorna quando processo completa ou timeout.
        """
        # Upload
        upload_response = upload_func(**upload_kwargs)
        processo = upload_response["processos"][0]
        processo_id = processo["id"]

        # Polling
        return self.polling_handler.wait_for_completion(
            process_id=processo_id, get_status=get_status_func
        )


class FlowError(Exception):
    """Exceção geral do fluxo de integração."""

    pass


class IntegrationFlowValidator:
    """
    Validador de qualidade do fluxo de integração.

    Verifica:
    - Consistência entre status e resultados
    - Integridade dos diagnósticos
    - Tempos dentro do SLA
    """

    @staticmethod
    def validate_consistency(
        process_result: ProcessResult, resultados: List[Dict]
    ) -> Dict:
        """
        Valida consistência entre processo e resultados.

        Returns:
            Dict com validation_result e errors
        """
        errors = []

        if process_result.status != ProcessStatus.CONCLUIDO:
            return {"valid": True, "errors": []}

        # Valida quantidade
        if len(resultados) != process_result.quantidade_resultado:
            errors.append(
                f"Quantidade inconsistente: esperado {process_result.quantidade_resultado}, "
                f"obtido {len(resultados)}"
            )

        # Valida diagnósticos
        diag_count = {"R": 0, "Y": 0, "W": 0, "G": 0}

        for r in resultados:
            diagnostico = r.get("diagnostico", "")
            if diagnostico in diag_count:
                diag_count[diagnostico] += 1

        expected_diag = process_result.diagnostico
        for key, expected in expected_diag.items():
            code_map = {
                "erro": "R",
                "advertencia": "Y",
                "relatorio": "W",
                "beneficio": "G",
            }
            code = code_map.get(key)
            if code and diag_count.get(code, 0) != expected:
                errors.append(
                    f"Diagnóstico {key} inconsistente: esperado {expected}, "
                    f"obtido {diag_count.get(code, 0)}"
                )

        return {"valid": len(errors) == 0, "errors": errors}

    @staticmethod
    def validate_sla(
        process_result: ProcessResult, sla_timeout_ms: int = 300000
    ) -> Dict:
        """Valida se está dentro do SLA."""
        within_sla = process_result.duracao_ms <= sla_timeout_ms

        return {
            "valid": within_sla,
            "duration_ms": process_result.duracao_ms,
            "sla_ms": sla_timeout_ms,
            "exceeded_by_ms": max(0, process_result.duracao_ms - sla_timeout_ms),
        }
