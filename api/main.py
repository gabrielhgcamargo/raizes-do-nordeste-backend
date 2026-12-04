from typing import Literal
from fastapi import FastAPI, Depends, Request, Query
from fastapi.security import HTTPBearer,HTTPAuthorizationCredentials
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from domain.regras import Canal,Erro,agora
from infrastructure.db import banco,migrar
from infrastructure.seguranca import hash_senha,verificar,emitir,decodificar
from application import pedidos as serv
import uuid,sqlite3
class DetalheErro(BaseModel):
    field: str
    issue: str


class RespostaErro(BaseModel):
    error: str
    message: str
    details: list[DetalheErro]
    timestamp: str
    path: str
    requestId: str

def respostas_erro(*codigos):
    descricoes = {
        401: "Token ausente, inválido ou credenciais incorretas",
        403: "Perfil sem permissão para executar a operação",
        404: "Recurso não encontrado",
        409: "Conflito com uma regra de negócio",
        422: "Dados informados inválidos",
        500: "Erro interno do servidor"
    }

    return {
        codigo: {
            "model": RespostaErro,
            "description": descricoes[codigo]
        }
        for codigo in codigos
    }

app = FastAPI(
    title="Raízes do Nordeste API",
    version="1.0.0",
    description=(
        "API REST para gerenciamento de pedidos multicanal, "
        "cardápio, estoque por unidade, pagamentos simulados "
        "e auditoria da rede Raízes do Nordeste. "
        "Os valores monetários são representados em centavos."
    )
)
@app.on_event('startup')
def startup(): migrar()
def resposta(r,status,codigo,msg,details=None):
    return JSONResponse(status_code=status,content={'error':codigo,'message':msg,'details':details or [],'timestamp':agora(),'path':r.url.path,'requestId':str(uuid.uuid4())})
@app.exception_handler(Erro)
async def negocio(r,e): return resposta(r,e.status,e.codigo,e.mensagem)
@app.exception_handler(RequestValidationError)
async def validacao(r,e): return resposta(r,422,'DADOS_INVALIDOS','Revise os campos informados',[{'field':'.'.join(map(str,x['loc'])),'issue':x['msg']} for x in e.errors()])
@app.exception_handler(HTTPException)
async def http(r,e): return resposta(r,e.status_code,'ERRO_HTTP',str(e.detail))
@app.exception_handler(Exception)
async def interno(r,e): return resposta(r,500,'ERRO_INTERNO','Falha interna')
bearer=HTTPBearer(auto_error=False)
def usuario(t:HTTPAuthorizationCredentials=Depends(bearer)):
    if not t: raise Erro(401,'TOKEN_AUSENTE','Informe o token Bearer')
    try: id=decodificar(t.credentials)
    except Exception: raise Erro(401,'TOKEN_INVALIDO','Token inválido ou expirado')
    with banco() as c:
        u=c.execute('SELECT id,nome,perfil FROM usuarios WHERE id=?',(id,)).fetchone()
        if not u: raise Erro(401,'USUARIO_INVALIDO','Usuário não encontrado')
        return dict(u)
def perfis(*permitidos):
    def dep(u=Depends(usuario)):
        if u['perfil'] not in permitidos: raise Erro(403,'ACESSO_NEGADO','Perfil sem permissão')
        return u
    return dep
class Login(BaseModel):
    email:str=Field(pattern=r'^[^@\s]+@[^@\s]+\.[^@\s]+$'); senha:str=Field(min_length=8,max_length=128)
class Cadastro(Login):
    nome:str=Field(min_length=2,max_length=100); consentimento:bool=False
class Item(BaseModel):
    produtoId:int=Field(gt=0); quantidade:int=Field(gt=0,le=100,strict=True)
class Pedido(BaseModel):
    unidadeId:int=Field(gt=0); clienteId:int|None=None; canalPedido:Canal; itens:list[Item]=Field(min_length=1,max_length=30); formaPagamento:Literal['MOCK']='MOCK'
class Pagamento(BaseModel):
    chave:str=Field(min_length=8,max_length=100); resultado:Literal['APROVADO','RECUSADO']
class Status(BaseModel): status:Literal['COZINHA','PRONTO','ENTREGUE','CANCELADO']
class Movimento(BaseModel):
    produtoId:int=Field(gt=0); quantidade:int=Field(strict=True); motivo:str=Field(min_length=3,max_length=100)
# Contratos de saída utilizados na documentação OpenAPI.
class UsuarioSaida(BaseModel):
    id: int
    nome: str
    perfil: Literal['CLIENTE','ATENDENTE','COZINHA','GERENTE','ADMIN']

class LoginSaida(BaseModel):
    accessToken: str
    tokenType: Literal['Bearer']
    expiresIn: int
    user: UsuarioSaida

class UnidadeSaida(BaseModel):
    id: int
    nome: str

class CardapioSaida(BaseModel):
    id: int
    nome: str
    preco: int = Field(description='Preço em centavos')
    saldo: int

class ItemSaida(BaseModel):
    produtoId: int
    quantidade: int
    precoUnitario: int = Field(description='Preço unitário em centavos')

class PedidoResumo(BaseModel):
    id: int
    clienteId: int
    unidadeId: int
    canalPedido: Canal
    status: Literal['AGUARDANDO_PAGAMENTO','PAGO','COZINHA','PRONTO','ENTREGUE','CANCELADO']
    total: int = Field(description='Total em centavos')
    criadoEm: str

class PedidoSaida(PedidoResumo):
    itens: list[ItemSaida]

class PagamentoSaida(BaseModel):
    id: int
    pedidoId: int
    chave: str
    status: Literal['APROVADO','RECUSADO','ESTORNADO']
    valor: int = Field(description='Valor em centavos')

class EstoqueSaida(BaseModel):
    saldo: int

class AuditoriaSaida(BaseModel):
    id: int
    usuarioId: int | None
    acao: str
    recursoId: int
    data: str


def contrato_sucesso(codigo, modelo, descricao, exemplo, *erros):
    return {
        codigo: {
            'model': modelo,
            'description': descricao,
            'content': {'application/json': {'example': exemplo}}
        },
        **respostas_erro(*erros)
    }

@app.post('/usuarios',status_code=201,tags=['Auth'],responses=contrato_sucesso(201, UsuarioSaida, 'Cliente cadastrado', {'id': 1, 'nome': 'CLIENTE', 'perfil': 'CLIENTE'}, 409,422,500))
def cadastro(d:Cadastro):
    with banco() as c:
        try: id=c.execute("INSERT INTO usuarios(nome,email,senha,perfil,consentimento) VALUES(?,?,?,'CLIENTE',?)",(d.nome,d.email.lower(),hash_senha(d.senha),agora() if d.consentimento else None)).lastrowid
        except sqlite3.IntegrityError: raise Erro(409,'EMAIL_EXISTENTE','E-mail já cadastrado')
        return {'id':id,'nome':d.nome,'perfil':'CLIENTE'}
@app.post('/auth/login',tags=['Auth'],responses=contrato_sucesso(200, LoginSaida, 'Autenticação realizada', {'accessToken': 'TOKEN_JWT_EXEMPLO', 'tokenType': 'Bearer', 'expiresIn': 3600, 'user': {'id': 1, 'nome': 'CLIENTE', 'perfil': 'CLIENTE'}}, 401,422,500))
def login(d:Login):
    with banco() as c: u=c.execute('SELECT * FROM usuarios WHERE email=?',(d.email.lower(),)).fetchone()
    if not u or not verificar(d.senha,u['senha']): raise Erro(401,'CREDENCIAIS_INVALIDAS','E-mail ou senha inválidos')
    return {'accessToken':emitir(u),'tokenType':'Bearer','expiresIn':3600,'user':{k:u[k] for k in ('id','nome','perfil')}}
@app.get('/unidades',tags=['Cardápio'],responses=contrato_sucesso(200, list[UnidadeSaida], 'Unidades cadastradas', [{'id': 1, 'nome': 'Unidade exemplo'}], 422,500))
def unidades(page:int=Query(1,ge=1),limit:int=Query(10,ge=1,le=100)):
    with banco() as c: return [dict(x) for x in c.execute('SELECT * FROM unidades ORDER BY id LIMIT ? OFFSET ?',(limit,(page-1)*limit))]
@app.get('/unidades/{id}/cardapio',tags=['Cardápio'],responses=contrato_sucesso(200, list[CardapioSaida], 'Cardápio da unidade', [{'id': 1, 'nome': 'Sanduíche de carne de sol', 'preco': 2490, 'saldo': 20}], 404,422,500))
def cardapio(id:int,page:int=Query(1,ge=1),limit:int=Query(10,ge=1,le=100)):
    with banco() as c:
        if not c.execute('SELECT 1 FROM unidades WHERE id=?',(id,)).fetchone(): raise Erro(404,'UNIDADE_INEXISTENTE','Unidade não encontrada')
        return [dict(x) for x in c.execute('SELECT p.id,p.nome,p.preco,e.saldo FROM produtos p JOIN estoque e ON e.produtoId=p.id WHERE e.unidadeId=? ORDER BY p.id LIMIT ? OFFSET ?',(id,limit,(page-1)*limit))]
@app.post('/pedidos',status_code=201,tags=['Pedidos'],responses=contrato_sucesso(201, PedidoSaida, 'Pedido criado', {'id': 1, 'clienteId': 1, 'unidadeId': 1, 'canalPedido': 'TOTEM', 'status': 'AGUARDANDO_PAGAMENTO', 'total': 4980, 'criadoEm': '2026-12-04T19:00:00+00:00', 'itens': [{'produtoId': 1, 'quantidade': 2, 'precoUnitario': 2490}]}, 401,403,404,409,422,500))
def criar(d:Pedido,u=Depends(perfis('CLIENTE','ATENDENTE','GERENTE','ADMIN'))): return serv.criar(d,u)
@app.get('/pedidos',tags=['Pedidos'],responses=contrato_sucesso(200, list[PedidoResumo], 'Pedidos encontrados', [{'id': 1, 'clienteId': 1, 'unidadeId': 1, 'canalPedido': 'TOTEM', 'status': 'AGUARDANDO_PAGAMENTO', 'total': 4980, 'criadoEm': '2026-12-04T19:00:00+00:00'}], 401,422,500))
def listar(canalPedido:Canal|None=None,status:str|None=None,page:int=Query(1,ge=1),limit:int=Query(10,ge=1,le=100),u=Depends(usuario)):
    sql='SELECT * FROM pedidos WHERE 1=1'; args=[]
    for campo,valor in [('clienteId',u['id'] if u['perfil']=='CLIENTE' else None),('canalPedido',canalPedido),('status',status)]:
        if valor is not None: sql+=' AND '+campo+'=?'; args.append(valor)
    with banco() as c: return [dict(x) for x in c.execute(sql+' ORDER BY id LIMIT ? OFFSET ?',(*args,limit,(page-1)*limit))]
@app.get('/pedidos/{id}',tags=['Pedidos'],responses=contrato_sucesso(200, PedidoSaida, 'Pedido localizado', {'id': 1, 'clienteId': 1, 'unidadeId': 1, 'canalPedido': 'TOTEM', 'status': 'AGUARDANDO_PAGAMENTO', 'total': 4980, 'criadoEm': '2026-12-04T19:00:00+00:00', 'itens': [{'produtoId': 1, 'quantidade': 2, 'precoUnitario': 2490}]}, 401,404,422,500))
def consultar(id:int,u=Depends(usuario)):
    with banco() as c: return serv.detalhe(c,serv.obter(c,id,u))
@app.post('/pedidos/{id}/pagamentos',tags=['Pagamentos'],responses=contrato_sucesso(200, PagamentoSaida, 'Resultado do pagamento simulado', {'id': 1, 'pedidoId': 1, 'chave': 'aprovado-1', 'status': 'APROVADO', 'valor': 4980}, 401,403,404,409,422,500))
def pagar(id:int,d:Pagamento,u=Depends(perfis('CLIENTE','ATENDENTE','GERENTE','ADMIN'))): return serv.pagar(id,d,u)
@app.patch('/pedidos/{id}/status',tags=['Pedidos'],responses=contrato_sucesso(200, PedidoSaida, 'Status atualizado', {'id': 1, 'clienteId': 1, 'unidadeId': 1, 'canalPedido': 'TOTEM', 'status': 'COZINHA', 'total': 4980, 'criadoEm': '2026-12-04T19:00:00+00:00', 'itens': [{'produtoId': 1, 'quantidade': 2, 'precoUnitario': 2490}]}, 401,403,404,409,422,500))
def status(id:int,d:Status,u=Depends(perfis('COZINHA','ATENDENTE','GERENTE','ADMIN'))):
    if d.status=='CANCELADO' and u['perfil'] not in ('GERENTE','ADMIN'): raise Erro(403,'ACESSO_NEGADO','Cancelamento reservado à gestão')
    return serv.atualizar(id,d.status,u)
@app.post('/unidades/{id}/estoque/movimentos',status_code=201,tags=['Estoque'],responses=contrato_sucesso(201, EstoqueSaida, 'Movimentação registrada', {'saldo': 18}, 401,403,404,409,422,500))
def movimento(id:int,d:Movimento,u=Depends(perfis('GERENTE','ADMIN'))):
    with banco() as c:
        if not d.quantidade: raise Erro(422,'QUANTIDADE_INVALIDA','Movimento não pode ser zero')
        if not c.execute('SELECT 1 FROM estoque WHERE unidadeId=? AND produtoId=?',(id,d.produtoId)).fetchone(): raise Erro(404,'ESTOQUE_INEXISTENTE','Estoque não encontrado')
        serv.mover(c,id,d.produtoId,d.quantidade,d.motivo); serv.auditar(c,u,'MOVIMENTO_ESTOQUE',id)
        return {'saldo':c.execute('SELECT saldo FROM estoque WHERE unidadeId=? AND produtoId=?',(id,d.produtoId)).fetchone()[0]}
@app.get('/auditoria',tags=['Auditoria'],responses=contrato_sucesso(200, list[AuditoriaSaida], 'Registros de auditoria', [{'id': 1, 'usuarioId': 1, 'acao': 'CRIAR_PEDIDO', 'recursoId': 1, 'data': '2026-12-04T19:00:00+00:00'}], 401,403,422,500))
def auditoria(page:int=Query(1,ge=1),limit:int=Query(10,ge=1,le=100),u=Depends(perfis('GERENTE','ADMIN'))):
    with banco() as c:
        serv.auditar(c,u,'CONSULTAR_AUDITORIA',0)
        return [dict(x) for x in c.execute('SELECT * FROM auditoria ORDER BY id DESC LIMIT ? OFFSET ?',(limit,(page-1)*limit))]
