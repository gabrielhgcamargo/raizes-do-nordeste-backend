# Raízes do Nordeste — API REST

Projeto Multidisciplinar — Trilha Back-End | UNINTER | 2026

## 1. Apresentação

A API Raízes do Nordeste centraliza operações de uma rede de lanchonetes com múltiplas unidades e canais de atendimento. O projeto contempla consulta de cardápio, criação de pedidos, controle de estoque, pagamentos simulados, acompanhamento do atendimento e auditoria.

O MVP prioriza o Fluxo A: pedido → pagamento mock → atualização de status. Os dados e as contas de demonstração são fictícios. A aplicação destina-se à avaliação acadêmica e não deve ser utilizada em produção.

## 2. Tecnologias

| Tecnologia | Finalidade |
|---|---|
| Python 3.12 | Linguagem de programação |
| FastAPI | API REST e documentação interativa |
| SQLite | Persistência relacional |
| JWT | Autenticação por token |
| Swagger/OpenAPI | Contratos da API |
| Postman | Testes de requisições HTTP |
| Pytest | Teste automatizado de integração |
| Git/GitHub | Controle de versão e distribuição |

## 3. Arquitetura e organização

```text
raizes/
├── api/              # Rotas, contratos, validações e permissões
├── application/      # Serviços e orquestração dos casos de uso
├── domain/           # Regras, enums, transições e erros de domínio
├── infrastructure/   # Persistência, migration, seed e segurança
├── docs/             # Diagramas, OpenAPI, Postman e cenários
├── tests/            # Teste integrado
├── .env.example      # Modelo de configuração
├── .gitignore
├── requirements.txt
└── README.md
```

A separação por camadas facilita a manutenção das regras de negócio, a persistência e a exposição dos recursos HTTP.

## 4. Instalação e execução no Windows

### 4.1. Pré-requisitos

- Python 3.12 e pip;
- Git;
- Postman para execução da coleção de testes;
- Editor de código, como Visual Studio Code (opcional).

### 4.2. Obter o projeto

```powershell
git clone https://github.com/gabrielhgcamargo/raizes-do-nordeste-backend.git
cd raizes-do-nordeste-backend
```

Se o projeto já estiver disponível localmente, abra sua pasta raiz.

### 4.3. Criar o ambiente virtual e instalar dependências

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

Abra o arquivo `.env` e substitua o valor de `JWT_SECRET` pela chave gerada. Mantenha as demais configurações conforme o modelo fornecido. Nunca publique o arquivo `.env` ou chaves reais.

### 4.4. Preparar o banco de dados

```powershell
.\.venv\Scripts\python.exe -m infrastructure.seed
```

A migration `infrastructure/001.sql` cria as tabelas. O seed disponibiliza duas unidades, três produtos e cinco contas de demonstração com perfis distintos. Saldos existentes não são sobrescritos pelo seed.

### 4.5. Iniciar a API

```powershell
.\.venv\Scripts\python.exe -m uvicorn api.main:app --reload
```

| Recurso | Endereço |
|---|---|
| Swagger UI | http://127.0.0.1:8000/docs |
| OpenAPI JSON | http://127.0.0.1:8000/openapi.json |
| Contrato OpenAPI estático | [docs/openapi.json](docs/openapi.json) |

Mantenha o terminal em execução durante os testes. Para encerrar o servidor, pressione `Ctrl+C`.

## 5. Autenticação e perfis

As contas abaixo são destinadas exclusivamente à demonstração local.

| Perfil | E-mail |
|---|---|
| CLIENTE | cliente@raizes.test |
| ATENDENTE | atendente@raizes.test |
| COZINHA | cozinha@raizes.test |
| GERENTE | gerente@raizes.test |
| ADMIN | admin@raizes.test |

Senha fictícia de demonstração: `Demo@2026`.

Execute `POST /auth/login` com o e-mail e a senha. No Swagger, copie apenas o valor de `accessToken` para o botão **Authorize**. Em clientes HTTP, utilize o cabeçalho `Authorization: Bearer <token>`. O token possui validade de 3.600 segundos.

## 6. Recursos da API

| Método | Rota | Finalidade |
|---|---|---|
| POST | `/usuarios` | Cadastrar cliente |
| POST | `/auth/login` | Autenticar usuário |
| GET | `/unidades` | Listar unidades |
| GET | `/unidades/{id}/cardapio` | Consultar cardápio e saldo |
| POST | `/pedidos` | Criar pedido |
| GET | `/pedidos` | Listar e filtrar pedidos |
| GET | `/pedidos/{id}` | Consultar pedido |
| POST | `/pedidos/{id}/pagamentos` | Simular pagamento |
| PATCH | `/pedidos/{id}/status` | Atualizar atendimento |
| POST | `/unidades/{id}/estoque/movimentos` | Movimentar estoque |
| GET | `/auditoria` | Consultar registros de auditoria |

Os contratos, parâmetros e códigos HTTP estão disponíveis na documentação OpenAPI. Os valores monetários são representados por números inteiros em centavos.

### Exemplo de criação de pedido

```json
{
  "unidadeId": 1,
  "clienteId": 1,
  "canalPedido": "TOTEM",
  "itens": [{"produtoId": 1, "quantidade": 2}],
  "formaPagamento": "MOCK"
}
```

O canal de origem é obrigatório e admite APP, TOTEM, BALCAO, PICKUP e WEB. A consulta pode ser filtrada, por exemplo, por `GET /pedidos?canalPedido=TOTEM&page=1&limit=10`.

## 7. Regras de negócio e segurança

- A criação de pedidos valida os itens, calcula o preço no servidor e reserva estoque em transação.
- Pagamentos são simulados, sem integração financeira real. A chave de idempotência evita duplicação; a recusa cancela o pedido e restitui o estoque.
- As etapas de atendimento incluem COZINHA, PRONTO e ENTREGUE. O cancelamento é reservado à gestão; o cancelamento de pedido pago antes da cozinha registra estorno simulado.
- Clientes consultam apenas seus próprios pedidos. Operações administrativas são protegidas por perfil.
- Senhas são armazenadas com hash; respostas de autenticação não retornam a senha armazenada.
- O cadastro prevê registro de consentimento e os registros de auditoria identificam usuário, ação, recurso e data.
- Erros possuem estrutura JSON padronizada, incluindo código, mensagem, detalhes, data, rota e identificador da requisição.

## 8. Testes e evidências

### 8.1. Postman

Importe a [coleção Postman](docs/raizes.postman_collection.json). Com a API em execução, abra o Collection Runner, mantenha as 21 requisições na ordem original e execute uma iteração local. A variável `baseUrl` deve apontar para `http://127.0.0.1:8000`. Os scripts de login preenchem os tokens e os identificadores necessários ao fluxo.

Para reproduzir as condições iniciais, utilize um banco de demonstração novo. Caso seja necessário reinicializar o banco, encerre a API, faça backup e remova somente o arquivo `raizes.db` de demonstração antes de executar novamente o seed. Essa operação apaga os dados existentes; não a utilize em bancos com dados que precisam ser preservados.

### 8.2. Pytest

Em outro terminal, na raiz do projeto:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

O teste integrado utiliza um banco temporário.

### 8.3. Resultados observados

Execuções locais realizadas em 04/12/2026:

| Verificação | Resultado |
|---|---|
| Postman — requisições da coleção | 21 |
| Postman — verificações aprovadas | 41 de 41 |
| Postman — falhas, erros e ignoradas | 0 |
| Postman — duração total | 2,552 s |
| Postman — tempo médio de resposta | 61 ms |
| Pytest — validação após atualização do Swagger | 1 teste aprovado |
| Pytest — duração da validação final | 3,44 s |
| Pytest — avisos de depreciação | 3 |

A execução do Postman ocorreu antes da atualização final dos exemplos Swagger; o Pytest foi repetido após essa atualização. Os tempos correspondem ao ambiente local e não constituem teste de carga ou garantia de desempenho em produção. Os avisos de depreciação não impediram a aprovação do teste.

O [plano de cenários](docs/cenarios.json) descreve as verificações funcionais e negativas, incluindo autenticação, autorização, validação de entradas, estoque insuficiente, pagamento recusado e auditoria.

## 9. Diagramas e documentação

| Artefato | Arquivo |
|---|---|
| Arquitetura | [arquitetura.png](docs/arquitetura.png) |
| Casos de uso | [casos-de-uso.png](docs/casos-de-uso.png) |
| Modelo entidade-relacionamento | [der.png](docs/der.png) |
| Diagrama de classes | [classes.png](docs/classes.png) |
| Diagrama de atividade | [atividade.png](docs/atividade.png) |
| OpenAPI | [openapi.json](docs/openapi.json) |
| Coleção de testes | [raizes.postman_collection.json](docs/raizes.postman_collection.json) |

## 10. Limitações e evolução

O cadastro inicial de unidades e produtos é realizado pelo seed. O acesso de funcionários entre unidades é global nesta versão. Fidelização completa, campanhas promocionais, administração integral do catálogo, expiração automática de reservas, retenção automatizada de dados e alta disponibilidade constituem propostas de evolução, não funcionalidades integralmente implementadas.

Não há processamento financeiro real nem implantação pública da API nesta versão. O Swagger interativo é disponibilizado localmente após a execução do servidor; o contrato estático e a coleção de testes são distribuídos no repositório.

## 11. Repositório e links

- Repositório: https://github.com/gabrielhgcamargo/raizes-do-nordeste-backend
- [Contrato OpenAPI](docs/openapi.json)
- [Coleção Postman](docs/raizes.postman_collection.json)
- Swagger local: http://127.0.0.1:8000/docs

## 12. Referências técnicas

- Python: https://docs.python.org/3.12/
- FastAPI: https://fastapi.tiangolo.com/
- SQLite: https://www.sqlite.org/docs.html
- OpenAPI: https://spec.openapis.org/
- Postman: https://learning.postman.com/docs/
- Pytest: https://docs.pytest.org/

