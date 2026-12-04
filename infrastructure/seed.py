from infrastructure.db import banco,migrar
from infrastructure.seguranca import hash_senha
if __name__=='__main__':
    migrar()
    with banco() as c:
        for i,p in enumerate(['CLIENTE','ATENDENTE','COZINHA','GERENTE','ADMIN'],1):
            c.execute('INSERT OR IGNORE INTO usuarios(id,nome,email,senha,perfil) VALUES(?,?,?,?,?)',(i,p,p.lower()+'@raizes.test',hash_senha('Demo@2026'),p))
        c.executemany('INSERT OR IGNORE INTO unidades VALUES(?,?)',[(1,'Unidade Matriz'),(2,'Unidade Centro')])
        c.executemany('INSERT OR IGNORE INTO produtos VALUES(?,?,?)',[(1,'Sanduíche de carne de sol',2490),(2,'Suco de caju',850),(3,'Tapioca de queijo',1590)])
        c.executemany('INSERT OR IGNORE INTO estoque VALUES(?,?,?)',[(u,p,20) for u in (1,2) for p in (1,2,3)])
