from enum import Enum
from datetime import datetime, timezone
class Canal(str, Enum):
    APP='APP'; TOTEM='TOTEM'; BALCAO='BALCAO'; PICKUP='PICKUP'; WEB='WEB'
class Erro(Exception):
    def __init__(self,status,codigo,mensagem):
        self.status=status; self.codigo=codigo; self.mensagem=mensagem
TRANSICOES={'PAGO':{'COZINHA','CANCELADO'},'COZINHA':{'PRONTO'},'PRONTO':{'ENTREGUE'},'AGUARDANDO_PAGAMENTO':{'CANCELADO'}}
def agora(): return datetime.now(timezone.utc).isoformat()
