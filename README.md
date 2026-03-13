# Ponderada BDD - Fluxo de Integração SPED

Projeto acadêmico demonstrando fluxo de integração como código com BDD, testes e padrões de resiliência.

## Stack

- **Python 3.10+**
- **Behave** - BDD com Gherkin em português
- **pytest** - Testes unitários e de integração
- **Flask** - API de demonstração

## Estrutura de Diretórios

```
ponderada-bdd/
├── docs/
│   └── INTEGRATION_FLOW.md          # Documentação do fluxo
├── features/                        # BDD com Behave
│   ├── sped_processamento.feature  # Feature: Processamento SPED
│   ├── resilience.feature            # Feature: Resiliência
│   ├── quality_control.feature      # Feature: Controle de Qualidade
│   ├── confirmacao.feature          # Feature: Confirmação
│   └── steps/                       # Implementação dos steps
├── src/
│   ├── contracts/
│   │   └── integration_contracts.py  # Contratos de integração
│   ├── resilience/
│   │   └── circuit_breaker.py       # Circuit breaker + Retry
│   └── services/
│       └── integration_flow.py       # Serviço de fluxo
├── tests/
│   ├── unit/                       # Testes unitários
│   │   ├── test_circuit_breaker.py
│   │   └── test_contracts.py
│   └── integration/
│       └── test_integration_flow.py # Testes de integração
├── requirements.txt
└── README.md
```

## Como Instalar

```bash
cd ponderada-bdd
pip install -r requirements.txt
```

## Como Rodar

### BDD com Behave

```bash
# Todos os testes
behave

# Feature específica
behave features/sped_processamento.feature
behave features/resilience.feature
behave features/quality_control.feature
```

### Testes Unitários

```bash
pytest tests/unit/ -v
pytest tests/integration/ -v
```

## Fluxo de Integração

### Integrações Definidas

| ID | Nome | Source | Target | Protocolo |
|----|------|--------|--------|-----------|
| INT-001 | Web → Upload API | Web App | Upload API | HTTPS |
| INT-002 | Web → Result API | Web App | Result API | HTTPS |
| INT-003 | Web → Core API | Web App | Core API | HTTPS |
| INT-004 | Upload → Core | Upload API | Core API | gRPC |
| INT-005 | Core → Storage | Core API | Cloud Storage | HTTPS |
| INT-006 | Core → Database | Core API | Cloud SQL | JDBC |

### Controle de Qualidade

Cada integração inclui:

- **Tempo**: Timeout configurável, SLA definido
- **Protocolos**: HTTPS/TLS 1.3, gRPC
- **Versões**: Versionamento na URL, contract version header
- **Exceções**: Circuit Breaker, Retry com backoff, Fallback

## Contratos de Integração

Os contratos são definidos em `src/contracts/integration_contracts.py` e incluem:

- `IntegrationContract`: Contrato completo
- `EndpointContract`: Endpoints com schemas
- `AuthContract`: Autenticação
- `SLAContract`: SLA com timeouts
- `ExceptionHandlingContract`: Tratamento de exceções
- `QualityMetricsContract`: Métricas de qualidade
- `VersioningContract`: Versionamento

## Padrões de Resiliência

Implementados em `src/resilience/circuit_breaker.py`:

- **Circuit Breaker**: Estados CLOSED → OPEN → HALF_OPEN
- **Retry**: Estratégias FIXED, EXPONENTIAL, FIBONACCI
- **Fallback**: Cache com TTL

## Exemplos de Uso

### Executando uma integração com resiliência

```python
from src.resilience.circuit_breaker import IntegrationClient
from src.contracts.integration_contracts import get_contract

contract = get_contract("INT-001")
client = IntegrationClient("INT-001", contract=contract)

result = client.call(lambda: upload_file(file))
```

### Validando uma integração

```python
from src.contracts.integration_contracts import validate_integration

result = validate_integration("INT-001", status_code=200, latency_ms=3000)

print(f"Valid: {result['valid']}")
print(f"Should retry: {result['should_retry']}")
print(f"Timeout: {result['sla_timeout_ms']}ms")
```

## Referências

- ASIS TaxTech Project (g04)
- BDD/Gherkin com Behave
- Circuit Breaker Pattern
- Retry with Exponential Backoff
