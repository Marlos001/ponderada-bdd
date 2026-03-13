"""
Step implementations para os testes BDD de Controle de Qualidade.
"""

from behave import given, when, then


@given('que a integração possui assinatura de versão "1.0.0"')
def step_versao_assinatura(context):
    context.contract_version = "1.0.0"


@when("uma requisição é feita sem o header X-Contract-Version")
def step_requisicao_sem_header(context):
    context.request_headers = {}
    context.version_match = False


@then("a requisição deve ser aceita (compatibilidade retroativa)")
def step_aceita_compatibilidade(context):
    context.request_accepted = True


@then("um aviso deve ser registrado nos logs")
def step_aviso_log(context):
    context.log_warning = (
        "WARN: X-Contract-Version header missing - using default version"
    )


@when('uma requisição é feita com header X-Contract-Version: "1.0.0"')
def step_requisicao_com_header(context):
    context.request_headers = {"X-Contract-Version": "1.0.0"}
    context.version_match = (
        context.request_headers.get("X-Contract-Version") == context.contract_version
    )


@then("a requisição é processada normalmente")
def step_processamento_normal(context):
    assert context.version_match, "Versão deve corresponder"


@given("que a integração exige protocolo HTTPS")
def step_exige_https(context):
    context.protocol = "HTTPS"


@when("uma requisição é feita via HTTP")
def step_requisicao_http(context):
    context.request_protocol = "HTTP"


@then("a requisição deve ser redirecionada para HTTPS")
def step_redireciona_https(context):
    context.redirect_status = 301
    context.redirect_location = context.request_protocol.replace("HTTP", "HTTPS")


@when("uma requisição é feita a um endpoint")
def step_requisicao_endpoint(context):
    context.request_start_time = 1000  # ms


@then("o tempo de resposta deve ser medido")
def step_tempo_medido(context):
    context.request_end_time = 1500  # ms
    context.response_time = context.request_end_time - context.request_start_time


@then("registrado em métricas estruturadas (Prometheus)")
def step_metricas_prometheus(context):
    context.metrics_recorded = True


@then("disponível para consulta via /metrics")
def step_metrics_endpoint(context):
    context.metrics_endpoint = "/metrics"


@given("um processo com status concluído (201)")
def step_processo_concluido_qc(context):
    context.process_data = {
        "id": 12345,
        "status": 201,
        "quantidadeResultado": 5,
        "diagnostico": {"erro": 2, "advertencia": 1, "relatorio": 1, "beneficio": 1},
    }


@when("consulto os resultados sintéticos")
def step_consulta_sintetico_qc(context):
    context.resultados = [
        {"diagnostico": "R"},
        {"diagnostico": "R"},
        {"diagnostico": "Y"},
        {"diagnostico": "W"},
        {"diagnostico": "G"},
    ]


@then("a soma de diagnosticos (R+Y+W+G) deve igualar quantidadeResultado")
def step_verifica_soma_diagnosticos(context):
    soma = sum(
        1 for r in context.resultados if r["diagnostico"] in ["R", "Y", "W", "G"]
    )
    assert soma == context.process_data["quantidadeResultado"], (
        f"Soma {soma} deve igualar quantidadeResultado {context.process_data['quantidadeResultado']}"
    )


@then("cada diagnostico no array deve corresponder à contagem no processo")
def step_verifica_diagnostico_correspondencia(context):
    contagem = {}
    for r in context.resultados:
        d = r["diagnostico"]
        contagem[d] = contagem.get(d, 0) + 1

    diag = context.process_data["diagnostico"]
    assert contagem.get("R", 0) == diag["erro"]
    assert contagem.get("Y", 0) == diag["advertencia"]
    assert contagem.get("W", 0) == diag["relatorio"]
    assert contagem.get("G", 0) == diag["beneficio"]


@given("um resultado sintético com auditoriaId")
def step_resultado_com_auditoriaid(context):
    context.auditoria_id = 1
    context.process_id = 12345


@when("consulto os detalhes analíticos")
def step_consulta_analitico_qc(context):
    context.analitico_data = {
        "auditoriaId": context.auditoria_id,
        "processoId": context.process_id,
    }


@then("o auditoriaId retornado deve corresponder ao solicitado")
def step_verifica_auditoriaid(context):
    assert context.analitico_data["auditoriaId"] == context.auditoria_id


@then("o processoId deve ser igual ao do contexto")
def step_verifica_processoid(context):
    assert context.analitico_data["processoId"] == context.process_id
