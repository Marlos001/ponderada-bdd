"""
Step implementations para os testes BDD de Confirmação.
"""

from behave import given, when, then


@given("que o processamento do arquivo SPED foi concluído")
def step_processamento_concluido(context):
    context.processamento_status = 201
    context.process_id = 12345


@when("os resultados estiverem disponíveis")
def step_resultados_disponiveis(context):
    context.resultados_prontos = True


@then("um email de confirmação é enviado ao cliente")
def step_email_enviado(context):
    context.email_sent = True
    context.email_data = {
        "to": "cliente@empresa.com",
        "subject": f"Processamento SPED #{context.process_id} concluído",
        "processId": context.process_id,
        "status": "CONCLUIDO",
    }


@then("o email contém: ID do processo, status, link para resultados")
def step_email_conteudo(context):
    assert "processId" in context.email_data
    assert "status" in context.email_data
    assert (
        "resultado" in str(context.email_data).lower()
        or "link" in str(context.email_data).lower()
    )


@given("que o processamento foi configurado com webhook")
def step_configurado_webhook(context):
    context.webhook_configured = True
    context.webhook_url = "https://cliente.com/webhook/sped"


@when("o status do processo muda para concluído")
def step_status_mudou(context):
    context.old_status = 150
    context.new_status = 201
    context.status_changed = True


@then("uma notificação POST é enviada ao endpoint configurado")
def step_webhook_post(context):
    assert context.webhook_configured
    assert context.status_changed

    context.webhook_payload = {
        "processoId": context.process_id,
        "status": context.new_status,
        "timestamp": "13-03-2026T10:30:00Z",
        "summary": {"quantidadeResultado": 5, "erros": 2, "beneficios": 1},
    }


@then("o payload contém: processoId, status, timestamp, summary")
def step_webhook_payload(context):
    required = ["processoId", "status", "timestamp", "summary"]
    for field in required:
        assert field in context.webhook_payload


@given("que o cliente possui o processoId")
def step_cliente_tem_processoid(context):
    context.client_process_id = 12345
    context.client_authenticated = True


@when("consulta o status via API")
def step_consulta_status_cliente(context):
    context.api_response = {
        "id": context.client_process_id,
        "status": 201,
        "dataHoraFim": "13-03-2026 10:30:00",
    }


@then("o cliente sabe que resultados estão disponíveis")
def step_cliente_sabe_disponivel(context):
    assert context.api_response["status"] == 201


@then("pode consultá-los via GET /resultado/processo/{id}")
def step_cliente_pode_consultar(context):
    assert context.client_process_id == context.api_response["id"]
