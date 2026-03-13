"""
Contratos de Integração ASIS TaxTech - Ponderada BDD

Este módulo define os contratos formais para cada integração do sistema,
incluindo controle de qualidade com tempos, protocolos, versões e tratamento
de exceções.

Cada contrato contém:
- Identificador único e versão
- Informações de source e target
- Protocolos e autenticação
- SLA com timeouts e metas de disponibilidade
- Estratégia de validação
- Tratamento de exceções
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional
from enum import Enum
import hashlib
import json


class IntegrationType(str, Enum):
    """Tipo de integração: interna ou externa."""

    INTERNAL = "internal"
    EXTERNAL = "external"


class ComponentType(str, Enum):
    """Tipo de componente na arquitetura."""

    WEB_APP = "web_application"
    API = "api"
    STORAGE = "cloud_storage"
    DATABASE = "cloud_sql"
    QUEUE = "message_queue"
    NOTIFICATION = "notification_service"


class Protocol(str, Enum):
    """Protocolos de comunicação suportados."""

    HTTPS = "https"
    HTTP = "http"
    GRPC = "grpc"
    WEBSOCKET = "websocket"


class AuthType(str, Enum):
    """Tipos de autenticação suportados."""

    API_KEY = "api-key"
    OAUTH2 = "oauth2"
    JWT = "jwt"
    NONE = "none"


class ExceptionHandlingStrategy(str, Enum):
    """Estratégia de tratamento de exceções."""

    RETRY = "retry"
    CIRCUIT_BREAKER = "circuit_breaker"
    FALLBACK = "fallback"
    NONE = "none"


class RetryStrategy(str, Enum):
    """Estratégia de retry."""

    NONE = "none"
    FIXED = "fixed"
    EXPONENTIAL = "exponential"
    FIBONACCI = "fibonacci"


@dataclass
class ComponentInfo:
    """Informações sobre um componente da arquitetura."""

    name: str
    component_type: ComponentType
    technology: str
    version: str = "1.0.0"
    endpoint: Optional[str] = None
    port: Optional[int] = None


@dataclass
class EndpointContract:
    """Contrato de um endpoint específico da integração."""

    path: str
    method: str
    content_type: Optional[str] = None
    request_schema: Optional[Dict] = None
    response_schema: Optional[Dict] = None
    description: str = ""
    timeout_ms: int = 30000
    rate_limit_rpm: Optional[int] = None

    def get_version_signature(self) -> str:
        """Gera assinatura de versão do endpoint."""
        content = f"{self.path}:{self.method}:{json.dumps(self.request_schema or {}, sort_keys=True)}:{json.dumps(self.response_schema or {}, sort_keys=True)}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]


@dataclass
class AuthContract:
    """Contrato de autenticação da integração."""

    auth_type: AuthType
    headers: List[str] = field(default_factory=list)
    required_headers: List[str] = field(default_factory=list)
    description: str = ""

    def validate_headers(self, headers: Dict) -> bool:
        """Valida se os headers obrigatórios estão presentes."""
        if not self.required_headers:
            return True
        return all(h in headers for h in self.required_headers)


@dataclass
class SLAContract:
    """Contrato de SLA da integração."""

    timeout_seconds: int = 60
    timeout_ms: int = 60000
    availability_target: str = "99.5%"
    max_response_time_ms: int = 10000
    max_retries: int = 3
    retry_strategy: RetryStrategy = RetryStrategy.EXPONENTIAL
    circuit_breaker_threshold: int = 5
    circuit_breaker_timeout: int = 30


@dataclass
class ExceptionHandlingContract:
    """Contrato de tratamento de exceções."""

    strategy: ExceptionHandlingStrategy
    retryable_errors: List[int] = field(
        default_factory=lambda: [408, 429, 500, 502, 503, 504]
    )
    non_retryable_errors: List[int] = field(
        default_factory=lambda: [400, 401, 403, 404]
    )
    max_retries: int = 3
    backoff_base_ms: int = 1000
    backoff_max_ms: int = 10000
    fallback_enabled: bool = True
    fallback_cache_ttl_seconds: int = 300


@dataclass
class QualityMetricsContract:
    """Contrato de métricas de qualidade."""

    latency_p95_threshold_ms: int = 5000
    latency_p99_threshold_ms: int = 10000
    error_rate_threshold_percent: float = 0.5
    availability_threshold_percent: float = 99.5
    consistency_check_enabled: bool = True

    def check_latency(self, latency_ms: int) -> bool:
        """Verifica se latência está dentro do threshold."""
        return latency_ms <= self.latency_p95_threshold_ms

    def check_error_rate(self, error_rate: float) -> bool:
        """Verifica se taxa de erros está dentro do threshold."""
        return error_rate <= self.error_rate_threshold_percent


@dataclass
class VersioningContract:
    """Contrato de versionamento da integração."""

    api_version: str = "v1"
    contract_version: str = "1.0.0"
    breaking_changes_allowed: bool = False
    deprecation_notice_days: int = 90

    def get_full_version(self) -> str:
        """Retorna versão completa (API + Contract)."""
        return f"{self.api_version}-{self.contract_version}"

    def get_signature(self) -> str:
        """Gera assinatura única do contrato."""
        content = f"{self.api_version}:{self.contract_version}:{self.breaking_changes_allowed}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]


@dataclass
class IntegrationContract:
    """
    Contrato completo de uma integração do sistema.

    Cada integração é identificada por um integration_id único (ex: "INT-001")
    e possui uma version_signature que deve ser atualizada sempre que houver
    mudanças no contrato (endpoints, schemas, autenticação, etc.).

    Inclui:
    - Controle de qualidade (tempos, protocolos, versões)
    - Tratamento de exceções
    - Métricas de qualidade
    """

    name: str
    integration_id: str
    integration_type: IntegrationType
    source: ComponentInfo
    target: ComponentInfo
    protocol: Protocol
    version_info: VersioningContract
    endpoints: List[EndpointContract] = field(default_factory=list)
    auth: Optional[AuthContract] = None
    sla: SLAContract = field(default_factory=SLAContract)
    exception_handling: ExceptionHandlingContract = field(
        default_factory=ExceptionHandlingContract
    )
    quality_metrics: QualityMetricsContract = field(
        default_factory=QualityMetricsContract
    )
    description: str = ""
    dependencies: List[str] = field(default_factory=list)

    def get_version_signature(self) -> str:
        """Gera assinatura de versão da integração."""
        endpoints_sig = "".join(e.get_version_signature() for e in self.endpoints)
        content = (
            f"{self.integration_id}:{self.version_info.get_signature()}:{endpoints_sig}"
        )
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    def should_retry(self, status_code: int) -> bool:
        """Determina se o status code deve acionar retry."""
        return status_code in self.exception_handling.retryable_errors

    def is_retryable_error(self, status_code: int) -> bool:
        """Verifica se o erro é retentável."""
        return status_code in self.exception_handling.retryable_errors

    def is_circuit_breaker_error(self, status_code: int) -> bool:
        """Verifica se o erro deve acionar circuit breaker."""
        return status_code in [500, 502, 503, 504]


# =============================================================================
# DEFINIÇÃO DOS CONTRATOS DE INTEGRAÇÃO
# =============================================================================

# INT-001: Web Application → Upload API
UPLOAD_API_SOURCE = ComponentInfo(
    name="Web Application",
    component_type=ComponentType.WEB_APP,
    technology="React/Next.js",
    version="2.0.0",
    endpoint="https://app.asistaxtech.com.br",
)

UPLOAD_API_TARGET = ComponentInfo(
    name="Upload API",
    component_type=ComponentType.API,
    technology="Python/FastAPI",
    version="1.0.0",
    endpoint="https://upload.stg.asistaxtech.com.br",
    port=8001,
)

INT_001_UPLOAD_API = IntegrationContract(
    name="Web Application → Upload API",
    integration_id="INT-001",
    integration_type=IntegrationType.INTERNAL,
    source=UPLOAD_API_SOURCE,
    target=UPLOAD_API_TARGET,
    protocol=Protocol.HTTPS,
    version_info=VersioningContract(api_version="v1", contract_version="1.0.0"),
    endpoints=[
        EndpointContract(
            path="/api/v1/upload",
            method="POST",
            content_type="multipart/form-data",
            request_schema={
                "type": "object",
                "properties": {"file": {"type": "string", "format": "binary"}},
            },
            response_schema={
                "type": "object",
                "properties": {
                    "processos": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "integer"},
                                "nome": {"type": "string"},
                                "dataHoraCriacao": {"type": "string"},
                                "arquivoId": {"type": "integer"},
                            },
                        },
                    }
                },
            },
            description="Upload de arquivo SPED via multipart/form-data",
            timeout_ms=60000,
            rate_limit_rpm=100,
        ),
        EndpointContract(
            path="/api/v1/upload/base64",
            method="POST",
            content_type="application/json",
            request_schema={
                "type": "object",
                "required": ["conteudo"],
                "properties": {"conteudo": {"type": "string"}},
            },
            description="Upload de arquivo SPED via base64",
            timeout_ms=30000,
        ),
    ],
    auth=AuthContract(
        auth_type=AuthType.API_KEY,
        headers=["app-key", "account-key"],
        required_headers=["app-key", "account-key"],
    ),
    sla=SLAContract(
        timeout_seconds=60,
        timeout_ms=60000,
        availability_target="99.5%",
        max_response_time_ms=10000,
        max_retries=3,
        retry_strategy=RetryStrategy.EXPONENTIAL,
    ),
    exception_handling=ExceptionHandlingContract(
        strategy=ExceptionHandlingStrategy.RETRY,
        retryable_errors=[408, 429, 500, 502, 503, 504],
        non_retryable_errors=[400, 401, 403, 404],
        max_retries=3,
        backoff_base_ms=1000,
        backoff_max_ms=10000,
        fallback_enabled=False,
    ),
    quality_metrics=QualityMetricsContract(
        latency_p95_threshold_ms=8000,
        latency_p99_threshold_ms=15000,
        error_rate_threshold_percent=0.5,
        availability_threshold_percent=99.5,
    ),
    description="Integração para upload de arquivos SPED fiscais. Retorna ID do processo para rastreamento.",
    dependencies=[],
)


# INT-002: Web Application → Result API
RESULT_API_SOURCE = ComponentInfo(
    name="Web Application",
    component_type=ComponentType.WEB_APP,
    technology="React/Next.js",
    version="2.0.0",
)

RESULT_API_TARGET = ComponentInfo(
    name="Result API",
    component_type=ComponentType.API,
    technology="Python/FastAPI",
    version="1.0.0",
    endpoint="https://resultado.stg.asistaxtech.com.br",
    port=8003,
)

INT_002_RESULT_API = IntegrationContract(
    name="Web Application → Result API",
    integration_id="INT-002",
    integration_type=IntegrationType.INTERNAL,
    source=RESULT_API_SOURCE,
    target=RESULT_API_TARGET,
    protocol=Protocol.HTTPS,
    version_info=VersioningContract(api_version="v1", contract_version="1.0.0"),
    endpoints=[
        EndpointContract(
            path="/api/v1/resultado/processo/{processoId}",
            method="GET",
            response_schema={
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "diagnostico": {"type": "string"},
                        "codigo": {"type": "integer"},
                        "auditoriaId": {"type": "integer"},
                        "nome": {"type": "string"},
                        "nivel": {"type": "integer"},
                        "qtdeResultados": {"type": "integer"},
                        "resultadoId": {"type": "integer"},
                        "processoId": {"type": "integer"},
                    },
                },
            },
            description="Consulta resultados sintéticos",
            timeout_ms=30000,
        ),
        EndpointContract(
            path="/api/v1/resultado/processo/{processoId}/auditoria/{auditoriaId}",
            method="GET",
            response_schema={
                "type": "object",
                "properties": {
                    "cabecalho": {"type": "array", "items": {"type": "string"}},
                    "dados": {"type": "array", "items": {"type": "array"}},
                },
            },
            description="Consulta resultados analíticos detalhados",
            timeout_ms=60000,
        ),
    ],
    auth=AuthContract(
        auth_type=AuthType.API_KEY,
        headers=["app-key", "account-key"],
        required_headers=["app-key", "account-key"],
    ),
    sla=SLAContract(
        timeout_seconds=60,
        timeout_ms=60000,
        availability_target="99.5%",
        max_response_time_ms=10000,
        max_retries=3,
    ),
    exception_handling=ExceptionHandlingContract(
        strategy=ExceptionHandlingStrategy.CIRCUIT_BREAKER,
        retryable_errors=[503],
        max_retries=3,
        fallback_enabled=True,
        fallback_cache_ttl_seconds=300,
    ),
    quality_metrics=QualityMetricsContract(
        latency_p95_threshold_ms=5000,
        latency_p99_threshold_ms=10000,
        error_rate_threshold_percent=0.5,
        consistency_check_enabled=True,
    ),
    description="Integração para consulta de resultados de auditoria fiscal.",
    dependencies=["INT-001"],
)


# INT-003: Web Application → Core API
CORE_API_SOURCE = ComponentInfo(
    name="Web Application",
    component_type=ComponentType.WEB_APP,
    technology="React/Next.js",
    version="2.0.0",
)

CORE_API_TARGET = ComponentInfo(
    name="Core API",
    component_type=ComponentType.API,
    technology="Python/FastAPI",
    version="1.0.0",
    endpoint="https://core.stg.asistaxtech.com.br",
    port=8002,
)

INT_003_CORE_API = IntegrationContract(
    name="Web Application → Core API",
    integration_id="INT-003",
    integration_type=IntegrationType.INTERNAL,
    source=CORE_API_SOURCE,
    target=CORE_API_TARGET,
    protocol=Protocol.HTTPS,
    version_info=VersioningContract(api_version="v1", contract_version="1.0.0"),
    endpoints=[
        EndpointContract(
            path="/api/v1/processo/{processoId}",
            method="GET",
            response_schema={
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "status": {"type": "integer"},
                    "dataHoraCriacao": {"type": "string"},
                    "dataHoraInicio": {"type": "string"},
                    "dataHoraFim": {"type": "string"},
                    "quantidadeResultado": {"type": "integer"},
                    "diagnostico": {
                        "type": "object",
                        "properties": {
                            "erro": {"type": "integer"},
                            "advertencia": {"type": "integer"},
                            "relatorio": {"type": "integer"},
                            "beneficio": {"type": "integer"},
                        },
                    },
                },
            },
            description="Consulta status do processo de auditoria",
            timeout_ms=10000,
        )
    ],
    auth=AuthContract(
        auth_type=AuthType.API_KEY,
        headers=["app-key", "account-key"],
        required_headers=["app-key", "account-key"],
    ),
    sla=SLAContract(
        timeout_seconds=30,
        timeout_ms=30000,
        availability_target="99.5%",
        max_response_time_ms=5000,
        max_retries=3,
    ),
    exception_handling=ExceptionHandlingContract(
        strategy=ExceptionHandlingStrategy.RETRY,
        retryable_errors=[408, 429, 500, 502, 503, 504],
        non_retryable_errors=[400, 401, 403, 404],
        max_retries=3,
        backoff_base_ms=500,
        backoff_max_ms=5000,
    ),
    quality_metrics=QualityMetricsContract(
        latency_p95_threshold_ms=3000,
        latency_p99_threshold_ms=8000,
        error_rate_threshold_percent=0.5,
    ),
    description="Integração para consulta de status de processamento.",
    dependencies=["INT-001"],
)


# INT-004: Upload API → Core API (Processamento Assíncrono)
UPLOAD_TO_CORE_SOURCE = ComponentInfo(
    name="Upload API",
    component_type=ComponentType.API,
    technology="Python/FastAPI",
    version="1.0.0",
)

UPLOAD_TO_CORE_TARGET = ComponentInfo(
    name="Core API",
    component_type=ComponentType.API,
    technology="Python/FastAPI",
    version="1.0.0",
)

INT_004_UPLOAD_TO_CORE = IntegrationContract(
    name="Upload API → Core API",
    integration_id="INT-004",
    integration_type=IntegrationType.INTERNAL,
    source=UPLOAD_TO_CORE_SOURCE,
    target=UPLOAD_TO_CORE_TARGET,
    protocol=Protocol.GRPC,
    version_info=VersioningContract(api_version="v1", contract_version="1.0.0"),
    endpoints=[
        EndpointContract(
            path="/api.v1.Processamento/CriarJob",
            method="POST",
            description="Cria job de processamento via gRPC",
            timeout_ms=5000,
        )
    ],
    auth=AuthContract(
        auth_type=AuthType.JWT,
        headers=["Authorization"],
        required_headers=["Authorization"],
    ),
    sla=SLAContract(
        timeout_seconds=30,
        timeout_ms=30000,
        availability_target="99.9%",
        max_response_time_ms=3000,
    ),
    exception_handling=ExceptionHandlingContract(
        strategy=ExceptionHandlingStrategy.RETRY,
        max_retries=5,
        backoff_base_ms=200,
        backoff_max_ms=2000,
    ),
    quality_metrics=QualityMetricsContract(
        latency_p95_threshold_ms=2000, error_rate_threshold_percent=0.1
    ),
    description="Integração interna para criação de jobs de processamento.",
    dependencies=["INT-001"],
)


# INT-005: Core API → Cloud Storage
STORAGE_SOURCE = ComponentInfo(
    name="Core API", component_type=ComponentType.API, technology="Python/FastAPI"
)

STORAGE_TARGET = ComponentInfo(
    name="Cloud Storage",
    component_type=ComponentType.STORAGE,
    technology="Google Cloud Storage",
    version="2.0.0",
)

INT_005_CORE_TO_STORAGE = IntegrationContract(
    name="Core API → Cloud Storage",
    integration_id="INT-005",
    integration_type=IntegrationType.INTERNAL,
    source=STORAGE_SOURCE,
    target=STORAGE_TARGET,
    protocol=Protocol.HTTPS,
    version_info=VersioningContract(api_version="v1", contract_version="1.0.0"),
    endpoints=[
        EndpointContract(
            path="/upload/storage/v1/b/{bucket}/o",
            method="POST",
            description="Upload de arquivo para Cloud Storage",
            timeout_ms=120000,
        ),
        EndpointContract(
            path="/download/storage/v1/b/{bucket}/o/{object}",
            method="GET",
            description="Download de arquivo do Cloud Storage",
            timeout_ms=60000,
        ),
    ],
    auth=AuthContract(
        auth_type=AuthType.NONE, description="Autenticação via Service Account"
    ),
    sla=SLAContract(
        timeout_seconds=120,
        timeout_ms=120000,
        availability_target="99.9%",
        max_response_time_ms=60000,
    ),
    exception_handling=ExceptionHandlingContract(
        strategy=ExceptionHandlingStrategy.RETRY,
        retryable_errors=[500, 502, 503],
        max_retries=3,
        backoff_base_ms=2000,
    ),
    quality_metrics=QualityMetricsContract(
        latency_p95_threshold_ms=30000, error_rate_threshold_percent=0.1
    ),
    description="Integração para armazenamento de arquivos SPED.",
    dependencies=[],
)


# INT-006: Core API → Database
DATABASE_SOURCE = ComponentInfo(
    name="Core API", component_type=ComponentType.API, technology="Python/FastAPI"
)

DATABASE_TARGET = ComponentInfo(
    name="Cloud SQL",
    component_type=ComponentType.DATABASE,
    technology="PostgreSQL 14",
    version="14.0",
)

INT_006_CORE_TO_DATABASE = IntegrationContract(
    name="Core API → Cloud SQL",
    integration_id="INT-006",
    integration_type=IntegrationType.INTERNAL,
    source=DATABASE_SOURCE,
    target=DATABASE_TARGET,
    protocol=Protocol.HTTPS,
    version_info=VersioningContract(api_version="v1", contract_version="1.0.0"),
    endpoints=[
        EndpointContract(
            path="/api/v1/processos",
            method="POST",
            description="Inserir processo no banco",
            timeout_ms=5000,
        ),
        EndpointContract(
            path="/api/v1/processos/{id}",
            method="GET",
            description="Consultar processo",
            timeout_ms=3000,
        ),
        EndpointContract(
            path="/api/v1/resultados",
            method="POST",
            description="Inserir resultados",
            timeout_ms=10000,
        ),
    ],
    auth=AuthContract(
        auth_type=AuthType.NONE, description="Autenticação via Cloud SQL Proxy"
    ),
    sla=SLAContract(
        timeout_seconds=10,
        timeout_ms=10000,
        availability_target="99.9%",
        max_response_time_ms=3000,
    ),
    exception_handling=ExceptionHandlingContract(
        strategy=ExceptionHandlingStrategy.RETRY, max_retries=3, backoff_base_ms=500
    ),
    quality_metrics=QualityMetricsContract(
        latency_p95_threshold_ms=2000,
        latency_p99_threshold_ms=5000,
        error_rate_threshold_percent=0.1,
    ),
    description="Integração para persistência de dados processados.",
    dependencies=[],
)


# REGISTRO DE TODOS OS CONTRATOS
INTEGRATION_CONTRACTS = {
    "INT-001": INT_001_UPLOAD_API,
    "INT-002": INT_002_RESULT_API,
    "INT-003": INT_003_CORE_API,
    "INT-004": INT_004_UPLOAD_TO_CORE,
    "INT-005": INT_005_CORE_TO_STORAGE,
    "INT-006": INT_006_CORE_TO_DATABASE,
}


def get_contract(integration_id: str) -> IntegrationContract:
    """Retorna o contrato de integração pelo ID."""
    return INTEGRATION_CONTRACTS.get(integration_id)


def validate_integration(
    integration_id: str, status_code: int, latency_ms: int
) -> Dict:
    """
    Valida uma requisição contra o contrato de integração.

    Retorna dict com:
    - valid: bool
    - should_retry: bool
    - should_circuit_break: bool
    - error_message: str
    """
    contract = get_contract(integration_id)
    if not contract:
        return {
            "valid": False,
            "should_retry": False,
            "should_circuit_break": False,
            "error_message": f"Contract {integration_id} not found",
        }

    return {
        "valid": contract.is_retryable_error(status_code) or status_code < 400,
        "should_retry": contract.should_retry(status_code),
        "should_circuit_break": contract.is_circuit_breaker_error(status_code),
        "latency_ok": contract.quality_metrics.check_latency(latency_ms),
        "error_rate_ok": contract.quality_metrics.check_error_rate(0.0),
        "contract_version": contract.version_info.get_signature(),
        "sla_timeout_ms": contract.sla.timeout_ms,
    }
