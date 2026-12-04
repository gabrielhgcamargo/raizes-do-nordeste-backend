import os, subprocess, sys
from fastapi.testclient import TestClient
from api.main import app

def test_fluxo(tmp_path,monkeypatch):
    monkeypatch.setenv('DB_PATH',str(tmp_path/'teste.db'))
    monkeypatch.setenv('JWT_SECRET','chave-de-teste-local-com-mais-de-32-caracteres')
    subprocess.run([sys.executable,'-m','infrastructure.seed'],check=True)
    with TestClient(app) as c:
        def login(p):
            r=c.post('/auth/login',json={'email':p+'@raizes.test','senha':'Demo@2026'}); assert r.status_code==200; return {'Authorization':'Bearer '+r.json()['accessToken']}
        cli=login('cliente'); gerente=login('gerente'); cozinha=login('cozinha')
        d={'unidadeId':1,'canalPedido':'TOTEM','itens':[{'produtoId':1,'quantidade':2}]}
        assert c.get('/pedidos').status_code==401
        assert c.get('/auditoria',headers=cli).status_code==403
        assert c.get('/unidades/1/cardapio').status_code==200
        for body,code in [({k:v for k,v in d.items() if k!='canalPedido'},422),({**d,'itens':[{'produtoId':1,'quantidade':-1}]},422),({**d,'itens':[{'produtoId':999,'quantidade':1}]},404),({**d,'itens':[{'produtoId':1,'quantidade':99}]},409)]:
            r=c.post('/pedidos',json=body,headers=cli); assert r.status_code==code; assert 'error' in r.json()
        r=c.post('/pedidos',json=d,headers=cli); assert r.status_code==201; id=r.json()['id']; assert r.json()['total']==4980
        assert c.get('/pedidos?canalPedido=TOTEM',headers=cli).json()[0]['id']==id
        pay={'chave':'teste-12345','resultado':'APROVADO'}
        r=c.post(f'/pedidos/{id}/pagamentos',json=pay,headers=cli); assert r.status_code==200
        assert c.post(f'/pedidos/{id}/pagamentos',json=pay,headers=cli).json()==r.json()
        for s in ('COZINHA','PRONTO','ENTREGUE'):
            assert c.patch(f'/pedidos/{id}/status',json={'status':s},headers=cozinha).json()['status']==s
        id2=c.post('/pedidos',json=d,headers=cli).json()['id']
        assert c.post(f'/pedidos/{id2}/pagamentos',json={'chave':'teste-67890','resultado':'RECUSADO'},headers=cli).json()['status']=='RECUSADO'
        assert c.get(f'/pedidos/{id2}',headers=cli).json()['status']=='CANCELADO'
        assert c.get('/unidades/1/cardapio').json()[0]['saldo']==18
        assert any(a['acao']=='CRIAR_PEDIDO' for a in c.get('/auditoria?limit=100',headers=gerente).json())
