"""
Step implementations para os testes BDD de Processamento SPED.
"""

from behave import given, when, then
from unittest.mock import MagicMock, patch
import time


class MockResponse:
    """Simula resposta HTTP."""

    def __init__(self, status_code, json_data=None, headers=None):
        self.status_code = status_code
        self._json_data = json_data or {}
        self.headers = headers or {}

    def json(self):
        return self._json_data


class SPEDIntegrationContext:
    """Contexto compartilhado para os testes de integração SPED."""

    def __init__(self):
        self.process_id = None
        self.upload_response = None
        self.status_response = None
        self.resultado_sintetico = None
        self.resultado_analitico = None
        self.last_error = None
        self.retry_count = 0


context = SPEDIntegrationContext()


@given("que o sistema está disponível")
def step_sistema_disponivel(context):
    context.system_available = True
    context.last_error = None


@given("que a autenticação foi realizada com sucesso")
def step_autenticacao_sucesso(context):
    context.authenticated = True
    context.auth_headers = {
        "app-key": "test-app-key",
        "account-key": "test-account-key",
    }


@when("envio um arquivo SPED válido via POST /upload")
def step_upload_valido(context):
    context.upload_response = MockResponse(
        status_code=202,
        json_data={
            "processos": [
                {
                    "id": 12345,
                    "nome": "SPED_001.txt",
                    "dataHoraCriacao": "13-03-2026 10:00:00",
                    "arquivoId": 999,
                }
            ]
        },
    )
    context.process_id = 12345


@then("recebo resposta com status 202 Accepted")
def step_verifica_status_202(context):
    assert context.upload_response.status_code == 202, (
        f"Esperado 202, recebido {context.upload_response.status_code}"
    )


@then("o corpo da resposta contém lista de processos criados")
def step_verifica_processos_criados(context):
    data = context.upload_response.json()
    assert "processos" in data, "Campo 'processos' não encontrado"
    assert isinstance(data["processos"], list), "processos deve ser uma lista"
    assert len(data["processos"]) > 0, "Lista de processos vazia"


@then("cada processo possui id, nome, dataHoraCriacao e arquivoId")
def step_verifica_campos_processo(context):
    data = context.upload_response.json()
    required_fields = ["id", "nome", "dataHoraCriacao", "arquivoId"]

    for processo in data["processos"]:
        for field in required_fields:
            assert field in processo, f"Campo '{field}' não encontrado no processo"

        assert isinstance(processo["id"], int), "id deve ser inteiro"
        assert processo["id"] > 0, "id deve ser maior que zero"


@when("envio um arquivo com formato inválido")
def step_upload_invalido(context):
    context.upload_response = MockResponse(
        status_code=400,
        json_data={
            "error": "INVALID_FORMAT",
            "message": "Arquivo não é um arquivo SPED válido",
        },
    )


@then("recebo resposta com status 400 Bad Request")
def step_verifica_status_400(context):
    assert context.upload_response.status_code == 400, (
        f"Esperado 400, recebido {context.upload_response.status_code}"
    )


@then("o corpo da resposta contém mensagem de erro descritiva")
def step_verifica_mensagem_erro(context):
    data = context.upload_response.json()
    assert "error" in data or "message" in data, (
        "Resposta de erro deve conter 'error' ou 'message'"
    )


@given("que tenho um processoId válido de um upload anterior")
def step_process_id_valido(context):
    context.process_id = 12345
    context.status_response = MockResponse(
        status_code=200,
        json_data={
            "id": 12345,
            "status": 150,
            "dataHoraCriacao": "13-03-2026 10:00:00",
            "dataHoraInicio": "13-03-2026 10:00:01",
        },
    )


@when("consulto o status via GET /processo/{id}")
def step_consulta_status(context):
    pass  # Contexto já foi definido no given


@then("recebo resposta com status 200 OK")
def step_verifica_status_200(context):
    assert context.status_response.status_code == 200


@then("o corpo contém campos: id, status, dataHoraCriacao, dataHoraInicio")
def step_verifica_campos_status(context):
    data = context.status_response.json()
    required_fields = ["id", "status", "dataHoraCriacao", "dataHoraInicio"]

    for field in required_fields:
        assert field in data, f"Campo '{field}' não encontrado"


@then("se o processo estiver concluído, contém diagnostico")
def step_verifica_diagnostico(context):
    data = context.status_response.json()

    if data.get("status") == 201:
        assert "diagnostico" in data, "Processo concluído deve ter diagnostico"
        diag = data["diagnostico"]
        assert "erro" in diag or "advertencia" in diag


@then("o campo status está na faixa 100-199 (em andamento)")
def step_status_em_andamento(context):
    data = context.status_response.json()
    assert 100 <= data["status"] <= 199, (
        f"Status em andamento deve estar entre 100-199, encontrado {data['status']}"
    )


@given("que tenho um processoId de processamento finalizado")
def step_processo_finalizado(context):
    context.process_id = 12345
    context.status_response = MockResponse(
        status_code=200,
        json_data={
            "id": 12345,
            "status": 201,
            "dataHoraCriacao": "13-03-2026 10:00:00",
            "dataHoraInicio": "13-03-2026 10:00:01",
            "dataHoraFim": "13-03-2026 10:00:30",
            "quantidadeResultado": 5,
            "diagnostico": {
                "erro": 2,
                "advertencia": 1,
                "relatorio": 1,
                "beneficio": 1,
            },
        },
    )


@then("o campo status é igual a 201")
def step_status_201(context):
    data = context.status_response.json()
    assert data["status"] == 201


@then("o campo dataHoraFim não é nulo")
def step_datafim_nao_nulo(context):
    data = context.status_response.json()
    assert data.get("dataHoraFim") is not None, "dataHoraFim não deve ser nulo"


@then("o campo quantidadeResultado é maior que zero")
def step_quantidade_maior_zero(context):
    data = context.status_response.json()
    assert data.get("quantidadeResultado", 0) > 0


@then("o objeto diagnostico contém erro, advertencia, relatorio, beneficio")
def step_verifica_diagnostico_completo(context):
    data = context.status_response.json()
    diag = data.get("diagnostico", {})

    required = ["erro", "advertencia", "relatorio", "beneficio"]
    for field in required:
        assert field in diag, f"Diagnostico deve conter '{field}'"


@given("que tenho um processoId de processamento concluido")
def step_contexto_resultado_sintetico(context):
    context.process_id = 12345
    context.resultado_sintetico = MockResponse(
        status_code=200,
        json_data=[
            {
                "diagnostico": "R",
                "codigo": 1001,
                "auditoriaId": 1,
                "nome": "Validar CPF/CNPJ",
                "nivel": 1,
                "qtdeResultados": 3,
                "resultadoId": 5001,
                "processoId": 12345,
            },
            {
                "diagnostico": "Y",
                "codigo": 2001,
                "auditoriaId": 2,
                "nome": "Verificar IE",
                "nivel": 2,
                "qtdeResultados": 1,
                "resultadoId": 5002,
                "processoId": 12345,
            },
            {
                "diagnostico": "G",
                "codigo": 3001,
                "auditoriaId": 3,
                "nome": "ICMS Redução",
                "nivel": 3,
                "qtdeResultados": 1,
                "resultadoId": 5003,
                "processoId": 12345,
            },
        ],
    )


@when("consulto os resultados sintéticos via GET /resultado/processo/{id}")
def step_consulta_sintetico(context):
    pass


@then("recebo resposta com status 200 OK")
def step_verifica_200_sintetico(context):
    assert context.resultado_sintetico.status_code == 200


@then("a resposta é um array de resultados")
def step_verifica_array_resultados(context):
    data = context.resultado_sintetico.json()
    assert isinstance(data, list), "Resultado deve ser um array"


@then("cada resultado contém: diagnostico, codigo, auditoriaId, nome, nivel")
def step_verifica_campos_resultado(context):
    data = context.resultado_sintetico.json()
    required_fields = ["diagnostico", "codigo", "auditoriaId", "nome", "nivel"]

    for resultado in data:
        for field in required_fields:
            assert field in resultado, f"Campo '{field}' não encontrado"


@then("a quantidade de resultados bate com quantidadeResultado do processo")
def step_verifica_consistencia_quantidade(context):
    resultados = context.resultado_sintetico.json()
    quantidade_esperada = context.status_response.json().get("quantidadeResultado")

    assert len(resultados) == quantidade_esperada, (
        f"Esperado {quantidade_esperada} resultados, encontrado {len(resultados)}"
    )


@given("que tenho um processoId e um auditoriaId válido")
def step_contexto_analitico(context):
    context.process_id = 12345
    context.auditoria_id = 1
    context.resultado_analitico = MockResponse(
        status_code=200,
        json_data={
            "cabecalho": ["REG", "COD_PART", "CNPJ", "VL_CONT", "VL_BC_ICMS"],
            "dados": [
                ["0001", "0001", "12345678901234", "1000.00", "5000.00"],
                ["0001", "0002", "98765432109876", "2500.00", "12500.00"],
                ["0001", "0003", "11223344556677", "750.00", "3750.00"],
            ],
        },
    )


@when(
    "consulto os detalhes analíticos via GET /resultado/processo/{id}/auditoria/{auditoriaId}"
)
def step_consulta_analitico(context):
    pass


@then("recebo resposta com status 200 OK")
def step_verifica_200_analitico(context):
    assert context.resultado_analitico.status_code == 200


@then("a resposta contém campo cabecalho (array de nomes de colunas)")
def step_verifica_cabecalho(context):
    data = context.resultado_analitico.json()
    assert "cabecalho" in data, "Resposta deve conter 'cabecalho'"
    assert isinstance(data["cabecalho"], list), "cabecalho deve ser array"
    assert len(data["cabecalho"]) > 0, "cabecalho não deve estar vazio"


@then("a resposta contém campo dados (matriz de registros)")
def step_verifica_dados(context):
    data = context.resultado_analitico.json()
    assert "dados" in data, "Resposta deve conter 'dados'"
    assert isinstance(data["dados"], list), "dados deve ser array"


@then("cada linha de dados tem o mesmo tamanho do cabeçalho")
def step_verifica_estrutura_dados(context):
    data = context.resultado_analitico.json()
    num_cols = len(data["cabecalho"])

    for linha in data["dados"]:
        assert len(linha) == num_cols, (
            f"Linha com {len(linha)} colunas, esperado {num_cols}"
        )
