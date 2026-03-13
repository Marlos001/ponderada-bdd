# language: pt

Funcionalidade: Resiliência e Tratamento de Falhas
  Como um sistema robusto
  Quero que o processamento seja resiliente a falhas pontuais
  Para garantir disponibilidade mesmo sob condições adversas

  Cenário: Retry automático em falha temporária de rede
    Dado que a chamada à API falha com timeout
    Quando o mecanismo de retry é acionado
    Then deve realizar até 3 tentativas com backoff exponencial
    E se uma tentativa for bem-sucedida, retorna o resultado

  Cenário: Circuit breaker abre após múltiplas falhas
    Dado que o serviço está apresentando falhas consecutivas
    Quando o número de falhas excede o limiar (5 em 30 segundos)
    Then o circuit breaker muda para estado OPEN
    E chamadas subsequentes são rejeitadas imediatamente
    E após o timeout de recuperação, muda para HALF_OPEN

  Cenário: Fallback cache em indisponibilidade de serviço
    Dado que o serviço de resultados está indisponível
    Quando uma consulta é realizada
    Then deve retornar dados do cache se disponíveis
    E deve indicar que dados podem estar desatualizados

  Cenário: Timeout configurado por integração
    Dado que cada integração possui SLA definido
    Quando uma chamada excede o timeout configurado
    Then a requisição é cancelada
    E um erro de timeout é retornado ao cliente

  Cenário: Polling com limite de tentativas
    Dado que estou consultando status de processo
    Quando o processo não conclui após número máximo de polls (60)
    Then o polling é interrompido
    E um erro de timeout de polling é retornado
