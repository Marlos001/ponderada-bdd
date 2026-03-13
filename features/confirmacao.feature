# language: pt

Funcionalidade: Confirmação de Processamento
  Como um cliente do sistema
  Quero receber confirmação quando o processamento concluir
  Para saber que os resultados estão disponíveis

  Cenário: Confirmação automática por email
    Dado que o processamento do arquivo SPED foi concluído
    Quando os resultados estiverem disponíveis
    Then um email de confirmação é enviado ao cliente
    E o email contém: ID do processo, status, link para resultados

  Cenário: Confirmação por webhook
    Dado que o processamento foi configurado com webhook
    Quando o status do processo muda para concluído
    Then uma notificação POST é enviada ao endpoint configurado
    E o payload contém: processoId, status, timestamp, summary

  Cenário: Confirmação por polling manual
    Dado que o cliente possui o processoId
    Quando consulta o status via API
    E o status é 201 (concluído)
    Then o cliente sabe que resultados estão disponíveis
    E pode consultá-los via GET /resultado/processo/{id}
