# Fluxo de Integração SPED - Processamento Assíncrono

## Visão Geral

Este documento descreve o fluxo de integração para processamento de arquivos SPED (Sistema Público de Escrituração Digital) na plataforma ASIS TaxTech. O fluxo modela o processamento assíncrono de arquivos fiscais desde o upload até a disponibilização dos resultados de auditoria.

---

## A Estrutura de Integração

### Camadas da Arquitetura

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           CAMADA DE APRESENTAÇÃO                            │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────────────────┐│
│  │   Web App      │  │   Mobile App   │  │   Sistema ERP (Cliente)    ││
│  │  React/Next.js │  │   React Native │  │   Integração via API        ││
│  └────────┬────────┘  └────────┬────────┘  └──────────────┬──────────────┘│
└───────────┼────────────────────┼──────────────────────────┼────────────────┘
            │                    │                          │
            └────────────────────┼──────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                            CAMADA DE API GATEWAY                            │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                         API Gateway / Load Balancer                   │  │
│  │                    (Nginx / AWS API Gateway)                         │  │
│  │         Roteamento, Rate Limiting, SSL/TLS Termination              │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
                                 │
            ┌────────────────────┼────────────────────┐
            ▼                    ▼                    ▼
┌──────────────────┐  ┌──────────────────┐  ┌──────────────────────────┐
│    Upload API    │  │    Core API      │  │    Result API           │
│   (Port 8001)    │  │   (Port 8002)    │  │    (Port 8003)          │
│                  │  │                  │  │                          │
│ - Validação      │  │ - Orquestração    │  │ - Consulta resultados   │
│ - Armazenamento  │  │ - Processamento   │  │ - Dados sintéticos      │
│ - Geração ID     │  │ - Fila Jobs       │  │ - Dados analíticos      │
└────────┬─────────┘  └────────┬─────────┘  └────────────┬─────────────┘
         │                      │                          │
         └──────────────────────┼──────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           CAMADA DE DADOS E ARMAZENAMENTO                    │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────────────┐  │
│  │  Cloud Storage  │  │    Cloud SQL     │  │    Message Queue        │  │
│  │  (GCS/S3)      │  │  (PostgreSQL)   │  │    (Pub/Sub)           │  │
│  │  Arquivos SPED │  │  Metadados      │  │    Jobs Assíncronos     │  │
│  └─────────────────┘  └─────────────────┘  └─────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Módulos e Componentes

#### 1. Componentes de Software

| Componente | Tecnologia | Responsabilidade | Porta |
|------------|------------|------------------|-------|
| Web Application | React/Next.js | Interface do usuário | 3000 |
| Upload API | Python/FastAPI | Recebimento de arquivos | 8001 |
| Core API | Python/FastAPI | Orquestração de processamento | 8002 |
| Result API | Python/FastAPI | Consulta de resultados | 8003 |
| PostgreSQL | PostgreSQL 14 | Dados transacionais | 5432 |
| Redis | Redis 7 | Cache e filas | 6379 |
| GCS | Google Cloud Storage | Armazenamento de arquivos | N/A |

#### 2. Componentes de Hardware/Infraestrutura

| Recurso | Especificação | Finalidade |
|---------|---------------|------------|
| Kubernetes Cluster | 3 nodes, 4 vCPU, 16GB RAM | Orquestração de contêineres |
| Load Balancer | NGINX Ingress | Balanceamento de carga |
| CDN | CloudFlare | Entrega de conteúdo estático |
| Object Storage | GCS Standard | Armazenamento de arquivos SPED |

#### 3. Processos de Negócio

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    FLUXO DE PROCESSAMENTO SPED                              │
│                                                                             │
│  ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐  │
│  │  USUÁRIO│    │  UPLOAD │    │  CORE   │    │ FILA    │    │ RESULT  │  │
│  │         │───▶│   API   │───▶│   API   │───▶│ (Redis) │───▶│   API   │  │
│  │         │    │         │    │         │    │         │    │         │  │
│  └─────────┘    └─────────┘    └─────────┘    └─────────┘    └─────────┘  │
│      │              │              │              │              │        │
│      ▼              ▼              ▼              ▼              ▼        │
│  [1. Upload]   [2. Valida]  [3. Orkestrar] [4. Processa] [5. Consulta]   │
│                                                                             │
│  Timeline:                                                                 │
│  T+0s    → Upload enviado                                               │
│  T+0-2s  → Retorno processo ID (202 Accepted)                            │
│  T+0-5s  → Poll inicial (status 100-199)                                  │
│  T+5-30s → Processamento (pode variar por tamanho)                       │
│  T+30s+  → Status 201 (Concluído)                                         │
│  T+30s+  → Resultados disponíveis                                         │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## B Descrição do Controle de Qualidade de Integração

### 1. Contratos de Integração

Cada integração possui um contrato formalizado com:

- **Identificador único** (INT-001, INT-002, etc.)
- **Assinatura de versão** para rastreabilidade
- **Schema de requisição e resposta**
- **SLA definido** (timeout, disponibilidade, tempo máximo de resposta)

### 2. Monitoramento de Qualidade

#### Métricas Coletadas

| Métrica | Descrição | Threshold | Severidade |
|---------|-----------|-----------|------------|
| Latência P95 | Tempo de resposta P95 | < 5000ms | Crítica |
| Taxa de Erro | Percentual de respostas 5xx | < 0.5% | Crítica |
| Disponibilidade | Uptime do endpoint | ≥ 99.5% | Crítica |
| Consistência | Integridade dados entre APIs | 100% | Crítica |

#### Logs Estruturados

Cada requisição gera logs com:
- **trace_id**: Identificador de correlação
- **span_id**: Identificador do span
- **timestamp**: Momento da operação
- **duration_ms**: Tempo de execução
- **status_code**: Código HTTP retornado
- **error_message**: Mensagem de erro (se aplicável)

### 3. Tratamento de Exceções

| Cenário | Estratégia | Retry | Fallback |
|---------|-----------|-------|----------|
| Timeout na chamada | Retry com backoff exponencial | 3x | Retorna erro controlado |
| Serviço indisponível (503) | Circuit Breaker | N/A | Cache último resultado |
| Erro de validação (4xx) | Retorna erro imediato | 0x | N/A |
| Erro interno (5xx) | Retry com backoff | 3x | Retorna erro controlado |
| Dados inconsistentes | Alerta e auditoria | N/A | N/A |

### 4. Controle de Versões

- **API Version**: Informada na URL (`/api/v1/`)
- **Contract Version**: Informada no header `X-Contract-Version`
- **Assinatura de versão**: Hash SHA256 do schema

---

## Fluxo de Integração como Código

### Cenário: Processamento de Arquivo SPED

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  FLUXO: Usuário上传 arquivo SPED → Processamento → Resultado              │
│                                                                             │
│  [USUÁRIO]        [UPLOAD API]       [CORE API]        [RESULT API]        │
│      │                 │                  │                  │              │
│      │  1. POST /upload│                  │                  │              │
│      │────────────────▶│                  │                  │              │
│      │                 │  2. Armazena     │                  │              │
│      │                 │  3. Cria job     │                  │              │
│      │                 │─────────────────▶│                  │              │
│      │                 │                  │  4. Processa     │              │
│      │                 │                  │  (async)         │              │
│      │                 │                  │──────────┐       │              │
│      │                 │                  │          │       │              │
│      │                 │                  │◀─────────┘       │              │
│      │  5. 202 Accepted│                  │                  │              │
│      │◀────────────────│                  │                  │              │
│      │                 │                  │                  │              │
│      │  6. GET /processo/{id}             │                  │              │
│      │─────────────────────────────────────────────────────▶│              │
│      │                 │                  │    7. Status     │              │
│      │◀─────────────────────────────────────────────────────│              │
│      │                 │                  │                  │              │
│      │  (repete 6-7 até status = 201)    │                  │              │
│      │                 │                  │                  │              │
│      │  8. GET /resultado/processo/{id}  │                  │              │
│      │─────────────────────────────────────────────────────▶│              │
│      │  9. Resultados│                  │                  │              │
│      │◀─────────────────────────────────────────────────────│              │
│      │                 │                  │                  │              │
│      │  10. Confirmação✓ (Email/SMS/Push)                  │              │
│      └─────────────────────────────────────────────────────▶│              │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Tabela de Integrações

| ID | Nome | Source | Target | Protocolo | Tipo |
|----|------|--------|--------|-----------|------|
| INT-001 | Web → Upload API | Web App | Upload API | HTTPS | Síncrono |
| INT-002 | Upload → Core API | Upload API | Core API | gRPC | Assíncrono |
| INT-003 | Web → Core API | Web App | Core API | HTTPS | Síncrono |
| INT-004 | Web → Result API | Web App | Result API | HTTPS | Síncrono |
| INT-005 | Core → Storage | Core API | Cloud Storage | SDK | Síncrono |
| INT-006 | Core → Database | Core API | Cloud SQL | JDBC | Síncrono |

---

## Resumo de Qualidade

| Aspecto | Controle Implementado |
|----------|---------------------|
| **Tempo** | Timeout configurável por integração, polling com SLA |
| **Protocolos** | HTTPS/TLS 1.3, gRPC com ProtoBuf |
| **Versões** | Versionamento na URL, contract version header |
| **Exceções** | Circuit Breaker, Retry com backoff, Fallback cache |
| **Monitoramento** | Logs estruturados, métricas Prometheus, traces Jaeger |

---

*Documento gerado para fins acadêmicos - Ponderada ASIS TaxTech*
