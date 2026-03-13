# language: pt

Funcionalidade: Processamento de Arquivo SPED
  Como um cliente da ASIS TaxTech
  Quero enviar arquivos SPED para processamento assíncrono
  Para obter resultados de auditoria fiscal

  Contexto:
    Dado que o sistema está disponível
    E a autenticação foi realizada com sucesso

  Cenário: Upload de arquivo SPED válido retorna processo criado
    Quando envio um arquivo SPED válido via POST /upload
    Então recebo resposta com status 202 Accepted
    E o corpo da resposta contém lista de processos criados
    E cada processo possui id, nome, dataHoraCriacao e arquivoId

  Cenário: Upload com arquivo inválido retorna erro de validação
    Quando envio um arquivo com formato inválido
    Então recebo resposta com status 400 Bad Request
    E o corpo da resposta contém mensagem de erro descritiva

  Cenário: Consulta de status retorna informações corretas
    Dado que tenho um processoId válido de um upload anterior
    Quando consulto o status via GET /processo/{id}
    Então recebo resposta com status 200 OK
    E o corpo contém campos: id, status, dataHoraCriacao, dataHoraInicio
    E se o processo estiver concluído, contém diagnostico

  Cenário: Processo em andamento retorna status correto
    Dado que tenho um processoId de um arquivo enviado recentemente
    Quando consulto o status antes da conclusão
    Então o campo status está na faixa 100-199 (em andamento)

  Cenário: Processo concluído retorna dados completos
    Dado que tenho um processoId de processamento finalizado
    Quando consulto o status
    Then o campo status é igual a 201
    E o campo dataHoraFim não é nulo
    E o campo quantidadeResultado é maior que zero
    E o objeto diagnostico contém erro, advertencia, relatorio, beneficio

  Cenário: Resultados sintéticos retornam dados consistentes
    Dado que tenho um processoId de processamento concluido
    Quando consulto os resultados sintéticos via GET /resultado/processo/{id}
    Then recebo resposta com status 200 OK
    E a resposta é um array de resultados
    E cada resultado contém: diagnostico, codigo, auditoriaId, nome, nivel
    E a quantidade de resultados bate com quantidadeResultado do processo

  Cenário: Resultados analíticos retornam dados detalhados
    Dado que tenho um processoId e um auditoriaId válido
    Quando consulto os detalhes analíticos via GET /resultado/processo/{id}/auditoria/{auditoriaId}
    Then recebo resposta com status 200 OK
    E a resposta contém campo cabecalho (array de nomes de colunas)
    E a resposta contém campo dados (matriz de registros)
    E cada linha de dados tem o mesmo tamanho do cabeçalho
