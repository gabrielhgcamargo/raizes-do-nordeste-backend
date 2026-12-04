from domain.regras import Erro,agora,TRANSICOES
from infrastructure.db import banco

def auditar(c,u,acao,id): c.execute('INSERT INTO auditoria(usuarioId,acao,recursoId,data) VALUES(?,?,?,?)',(u['id'],acao,id,agora()))
def obter(c,id,u):
    p=c.execute('SELECT * FROM pedidos WHERE id=?',(id,)).fetchone()
    if not p or (u['perfil']=='CLIENTE' and p['clienteId']!=u['id']): raise Erro(404,'PEDIDO_INEXISTENTE','Pedido não encontrado')
    return dict(p)
def detalhe(c,p):
    return {**p,'itens':[dict(i) for i in c.execute('SELECT produtoId,quantidade,precoUnitario FROM itens WHERE pedidoId=?',(p['id'],))]}
def mover(c,u,p,q,motivo):
    r=c.execute('UPDATE estoque SET saldo=saldo+? WHERE unidadeId=? AND produtoId=? AND saldo+?>=0',(q,u,p,q))
    if not r.rowcount: raise Erro(409,'ESTOQUE_INSUFICIENTE','Saldo indisponível para movimentação')
    c.execute('INSERT INTO movimentos(unidadeId,produtoId,quantidade,motivo) VALUES(?,?,?,?)',(u,p,q,motivo))
def criar(d,u):
    with banco() as c:
        if not c.execute('SELECT 1 FROM unidades WHERE id=?',(d.unidadeId,)).fetchone(): raise Erro(404,'UNIDADE_INEXISTENTE','Unidade não encontrada')
        if len({i.produtoId for i in d.itens})!=len(d.itens): raise Erro(422,'ITEM_DUPLICADO','Agrupe quantidades por produto')
        cliente=d.clienteId or u['id']
        if u['perfil']=='CLIENTE' and cliente!=u['id']: raise Erro(403,'ACESSO_NEGADO','Pedido de outro cliente')
        if not c.execute("SELECT 1 FROM usuarios WHERE id=? AND perfil='CLIENTE'",(cliente,)).fetchone(): raise Erro(404,'CLIENTE_INEXISTENTE','Cliente não encontrado')
        linhas=[]
        for i in d.itens:
            p=c.execute('SELECT preco FROM produtos WHERE id=?',(i.produtoId,)).fetchone()
            if not p: raise Erro(404,'PRODUTO_INEXISTENTE','Produto não encontrado')
            mover(c,d.unidadeId,i.produtoId,-i.quantidade,'RESERVA'); linhas.append((i.produtoId,i.quantidade,p['preco']))
        total=sum(q*v for _,q,v in linhas)
        id=c.execute('INSERT INTO pedidos(clienteId,unidadeId,canalPedido,status,total,criadoEm) VALUES(?,?,?,?,?,?)',(cliente,d.unidadeId,d.canalPedido.value,'AGUARDANDO_PAGAMENTO',total,agora())).lastrowid
        c.executemany('INSERT INTO itens VALUES(?,?,?,?)',[(id,*l) for l in linhas]); auditar(c,u,'CRIAR_PEDIDO',id)
        return detalhe(c,obter(c,id,u))
def liberar(c,p):
    for i in c.execute('SELECT * FROM itens WHERE pedidoId=?',(p['id'],)).fetchall(): mover(c,p['unidadeId'],i['produtoId'],i['quantidade'],'DEVOLUCAO')
def pagar(id,d,u):
    with banco() as c:
        p=obter(c,id,u)
        antigo=c.execute('SELECT * FROM pagamentos WHERE pedidoId=? OR chave=?',(id,d.chave)).fetchone()
        if antigo:
            if antigo['pedidoId']==id and antigo['chave']==d.chave and antigo['status']==d.resultado: return dict(antigo)
            raise Erro(409,'PAGAMENTO_DUPLICADO','Pagamento já registrado ou chave em uso')
        if p['status']!='AGUARDANDO_PAGAMENTO': raise Erro(409,'STATUS_INVALIDO','Pedido não aguarda pagamento')
        pid=c.execute('INSERT INTO pagamentos(pedidoId,chave,status,valor) VALUES(?,?,?,?)',(id,d.chave,d.resultado,p['total'])).lastrowid
        status='PAGO' if d.resultado=='APROVADO' else 'CANCELADO'
        if status=='CANCELADO': liberar(c,p)
        c.execute('UPDATE pedidos SET status=? WHERE id=?',(status,id)); auditar(c,u,'PAGAMENTO_'+d.resultado,id)
        return dict(c.execute('SELECT * FROM pagamentos WHERE id=?',(pid,)).fetchone())
def atualizar(id,status,u):
    with banco() as c:
        p=obter(c,id,u)
        if status not in TRANSICOES.get(p['status'],set()): raise Erro(409,'TRANSICAO_INVALIDA','Mudança de status não permitida')
        if status=='CANCELADO':
            liberar(c,p); c.execute("UPDATE pagamentos SET status='ESTORNADO' WHERE pedidoId=?",(id,))
        c.execute('UPDATE pedidos SET status=? WHERE id=?',(status,id)); auditar(c,u,'STATUS_'+status,id)
        return detalhe(c,obter(c,id,u))
