import os, hashlib, hmac, secrets, jwt, time
from dotenv import load_dotenv
load_dotenv()
def hash_senha(senha):
    salt=secrets.token_hex(16)
    return salt+':'+hashlib.pbkdf2_hmac('sha256',senha.encode(),bytes.fromhex(salt),600000).hex()
def verificar(senha,registro):
    salt,esperado=registro.split(':')
    return hmac.compare_digest(esperado,hashlib.pbkdf2_hmac('sha256',senha.encode(),bytes.fromhex(salt),600000).hex())
def segredo():
    s=os.environ.get('JWT_SECRET','')
    if len(s)<32: raise RuntimeError('Configure JWT_SECRET com pelo menos 32 caracteres')
    return s
def emitir(u): return jwt.encode({'sub':str(u['id']),'exp':int(time.time())+3600},segredo(),algorithm='HS256')
def decodificar(t): return int(jwt.decode(t,segredo(),algorithms=['HS256'],options={'require':['exp','sub']})['sub'])
