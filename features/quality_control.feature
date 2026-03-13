# language: pt

Funcionalidade: Controle de Qualidade de Integração
  Como um Engenheiro de Qualidade
  Quero monitorar e validar a qualidade das integrações
  Para garantir que os SLAs sejam cumpridos

  Cenário: Validação de versão de contrato
    Dado que a integração possui assinatura de versão "1.0.0"
    Quando uma requisição é feita sem o header X-Contract-Version
    Then a requisição deve ser aceita (compatibilidade retroativa)
    E um aviso deve ser registrado nos logs

  Cenário: Validação de versão de contrato com header
    Dado que a integração possui assinatura de versão "1.0.0"
    Quando uma requisição é feita com header X-Contract-Version: "1.0.0"
    Then a requisição é processada normalmente

  Cenário: Validação de protocolo HTTPS
    Dado que a integração exige protocolo HTTPS
    Quando uma requisição é feita via HTTP
    Then a requisição deve ser redirecionada para HTTPS
    Ou retornado erro 400 Bad Request

  Cenário: Métricas de latência são registradas
    Dado que uma requisição é feita a um endpoint
    Then o tempo de resposta deve ser medido
    E registrado em métricas estruturadas (Prometheus)
    E disponível para consulta via /metrics

  Cenário: Consistência entre APIs é validada
    Dado um processo com status concluído (201)
    Quando consulto os resultados sintéticos
    Then a soma de diagnosticos (R+Y+W+G) deve igualar quantidadeResultado
    E cada diagnostico no array deve corresponder à contagem no processo

  Cenário: Rastreabilidade entre resultados é mantida
    Dado um resultado sintético com auditoriaId
    Quando consulto os detalhes analíticos
    Then o auditoriaId retornado deve corresponder ao solicitado
    E o processoId deve ser igual ao do contexto
