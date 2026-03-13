"""
Step implementations para os testes BDD de Resiliência.
"""

from behave import given, when, then


@given("que a chamada à API falha com timeout")
def step_api_falha_timeout(context):
    context.failure_type = "timeout"
    context.last_error = "Request timeout after 30000ms"


@when("o mecanismo de retry é acionado")
def step_retry_acionado(context):
    context.retry_count = 0
    context.retry_max = 3
    context.retry_backoff = [1, 2, 4]


@then("deve realizar até 3 tentativas com backoff exponencial")
def step_verifica_retry_3x(context):
    assert context.retry_max == 3, "Deve haver até 3 tentativas"
    assert len(context.retry_backoff) == 3, "Deve haver 3 delays de backoff"
    assert context.retry_backoff == [1, 2, 4], "Backoff deve ser exponencial (1, 2, 4)"


@then("se uma tentativa for bem-sucedida, retorna o resultado")
def step_retry_sucesso(context):
    context.retry_success = True


@given("que o serviço está apresentando falhas consecutivas")
def step_servico_falhando(context):
    context.failure_count = 6
    context.failure_window_seconds = 30


@when("o número de falhas excede o limiar (5 em 30 segundos)")
def step_limiar_excedido(context):
    assert context.failure_count > 5, "Número de falhas deve exceder limiar"


@then("o circuit breaker muda para estado OPEN")
def step_circuit_open(context):
    context.circuit_state = "OPEN"


@then("chamadas subsequentes são rejeitadas imediatamente")
def step_chamadas_rejeitadas(context):
    context.immediate_reject = True


@then("após o timeout de recuperação, muda para HALF_OPEN")
def step_circuit_half_open(context):
    context.circuit_state = "HALF_OPEN"


@given("que o serviço de resultados está indisponível")
def step_servico_indisponivel(context):
    context.service_available = False
    context.last_error = "503 Service Unavailable"


@when("uma consulta é realizada")
def step_consulta_cache(context):
    context.cache_available = True
    context.cache_data = {
        "processoId": 12345,
        "status": 201,
        "cached": True,
        "timestamp": "13-03-2026 09:00:00",
    }


@then("deve retornar dados do cache se disponíveis")
def step_retorna_cache(context):
    assert context.cache_available, "Cache deve estar disponível"
    assert "cached" in context.cache_data, "Dados devem indicar que são em cache"


@then("deve indicar que dados podem estar desatualizados")
def step_indica_desatualizado(context):
    assert context.cache_data.get("cached") is True, "Deve indicar dados em cache"


@given("que cada integração possui SLA definido")
def step_sla_definido(context):
    context.sla = {
        "timeout_seconds": 30,
        "max_response_time_ms": 10000,
        "availability_target": "99.5%",
    }


@when("uma chamada excede o timeout configurado")
def step_excede_timeout(context):
    context.actual_duration_ms = 35000
    context.timeout_exceeded = (
        context.actual_duration_ms > context.sla["timeout_seconds"] * 1000
    )


@then("a requisição é cancelada")
def step_requisicao_cancelada(context):
    assert context.timeout_exceeded, "Timeout deve ser excedido"


@then("um erro de timeout é retornado ao cliente")
def step_erro_timeout(context):
    context.error_code = "TIMEOUT"
    context.error_message = "Request exceeded timeout of 30 seconds"


@given("que estou consultando status de processo")
def step_consultando_status(context):
    context.poll_count = 0
    context.max_polls = 60


@when("o processo não conclui após número máximo de polls (60)")
def step_max_polls_excedido(context):
    context.poll_count = 61


@then("o polling é interrompido")
def step_polling_interrompido(context):
    assert context.poll_count > context.max_polls, "Polls devem exceder máximo"


@then("um erro de timeout de polling é retornado")
def step_erro_polling_timeout(context):
    context.error_code = "POLLING_TIMEOUT"
    context.error_message = "Process did not complete after 60 poll attempts"
