# cognitive-runtime — CLAUDE.md

## O que é este projeto

Sistema multi-agente de geração de projetos de software. O usuário descreve o que quer construir via interface web, e o sistema orquestra múltiplos LLMs em paralelo para planejar, gerar, validar e publicar o código no GitHub. Modificações subsequentes abrem PRs automaticamente.

---

## Stack

| Componente | Tecnologia |
|---|---|
| API | FastAPI |
| ORM | SQLAlchemy 2.0 async (`Mapped[]`) + `NullPool` |
| Banco | PostgreSQL 16 (Docker) |
| Cache / Broker / Pub-Sub | Redis 7 (Docker) |
| Task queue | Celery (`--pool=solo` no Windows) |
| Orquestração LLM | LangGraph |
| Frontend | React 19 + Vite + Tailwind + Radix UI (build em `app/static`, servido pela API) |
| Controle de versão | Git + GitHub API |
| Runtime | Python 3.12 |

---

## Iniciar o ambiente de desenvolvimento

```powershell
# 1. Infra (PostgreSQL + Redis)
docker-compose up -d

# 2. API + Celery (abre dois terminais automaticamente)
.\dev.ps1
```

`dev.ps1` inicia uvicorn com `--reload` e Celery com `watchmedo auto-restart`. Ambos reiniciam automaticamente ao salvar arquivos `.py`.

Interface disponível em: **http://localhost:8000**

---

## Estrutura

```
app/
├── api/
│   ├── auth.py          # require_api_key — header X-API-Key (opcional)
│   ├── main.py          # FastAPI app, lifespan (init_db), monta /static
│   └── routes/
│       ├── projects.py  # CRUD de projetos, stream SSE, messages, cancel, retry, delete
│       └── usage.py     # /api/usage — agrega tokens/custo por modelo
├── core/
│   └── config.py        # Settings (pydantic-settings, lê .env)
├── infrastructure/
│   ├── database.py      # AsyncEngine com NullPool, AsyncSessionLocal, get_db
│   ├── redis_client.py  # publish_sync() e get_async_redis()
│   ├── github_client.py # create_repo(), init_and_push(), push_branch_and_pr()
│   ├── init_db.py       # create_all() no startup
│   └── logging.py
├── models/
│   ├── base.py          # Base declarativa
│   ├── project.py       # Project, ProjectEvent
│   └── project_task.py  # ProjectTask
├── orchestration/
│   ├── state.py         # TypedDicts de estado dos subgrafos
│   └── subgraphs/
│       ├── architect.py # o4-mini (fallback gpt-4o) — gera plano e lista de sistemas
│       ├── research.py  # gemini-2.5-flash — contexto técnico
│       ├── coding.py    # claude-sonnet-4-5 + deepseek-coder — geração por sistema
│       └── validation.py# claude-sonnet-4-5 + AST — valida arquivos gerados
├── static/              # build do Vite (frontend/) servido pela API — NÃO editar à mão
│   ├── index.html
│   └── assets/
└── workers/
    ├── celery_app.py    # Celery app principal (broker/backend = Redis)
    └── ai_tasks.py      # 5 tasks: plan_project, generate_system, validate_system,
                         #          refine_system, write_files

frontend/                # fonte React 19 + Vite + Radix; `npm run build` → app/static
```

---

## Modelos de projeto

| Model | Tabela | Campos relevantes |
|---|---|---|
| `Project` | `projects` | `id`, `name`, `objective`, `status`, `project_dir`, `github_repo`, `github_pr_url` |
| `ProjectEvent` | `project_events` | `id`, `project_id`, `type`, `data` (JSONB) |
| `ProjectTask` | `project_tasks` | `id`, `project_id`, `type`, `system_name`, `agent`, `status`, `retry_count`, `input_data`, `output_data` (JSONB) |

**`ProjectTask.type`:** `plan | generate | validate | refine | write`

**`Project.status`:** `pending | running | done | failed | cancelled`

**IDs:** sempre `str(uuid4())`.

---

## Fluxo de pipeline (Celery)

```
POST /api/projects
  → cria Project + ProjectTask(type=plan) → plan_project.delay()

plan_project
  ├── architect_graph (o4-mini) ──┐ paralelo em create
  └── research_graph (Gemini)  ──┘
  → cria 1 ProjectTask(type=generate) por sistema
  → generate_system.delay() para cada um

generate_system              ← Claude Sonnet ou DeepSeek Coder
  → coding_graph.ainvoke()
  → salva files em output_data
  → cria ProjectTask(type=validate)
  → validate_system.delay()

validate_system              ← Claude Sonnet + AST
  → validation_graph.ainvoke()
  → se falhou e retry < 2: cria ProjectTask(type=refine) → refine_system.delay()
  → senão: _try_claim_write() — SELECT FOR UPDATE na linha do projeto;
           só um worker cria ProjectTask(type=write) → write_files.delay()

refine_system
  → coding_graph.ainvoke() com validation_report
  → cria novo ProjectTask(type=validate) → validate_system.delay()

write_files
  → se push_to_github=False: apenas escreve arquivos em disco
  → se CREATE: escreve arquivos + git init + cria repo GitHub + push main
  → se MODIFY: escreve branch ai/<slug>-<ts> + push + abre PR no GitHub
  → publica project_done via Redis
```

**Paralelismo:** cada `generate_system` roda em paralelo. Um sistema pode estar sendo validado enquanto outro ainda está sendo gerado.

**`push_to_github`:** flag opcional por projeto (default `False`), propagada pelo pipeline desde `POST /api/projects`. Sem ela, o resultado é só escrito em disco — não cria repo nem abre PR.

**Claim atômico da escrita:** vários `validate_system` terminam concorrentemente; `_try_claim_write()` usa `SELECT ... FOR UPDATE` para garantir que exatamente um worker dispare `write_files` (sem build/publicação dupla).

---

## Roteamento por LLM

| Agente | LLM | Quando |
|---|---|---|
| Architect | `o4-mini` (fallback `gpt-4o`) | Sempre |
| Research | `gemini-2.5-flash` | Só em modo `create` |
| Coder | `claude-sonnet-4-5` | sistemas com `"llm": "claude"` |
| Coder | `deepseek-coder` | sistemas com `"llm": "deepseek"` |
| Validation | `claude-sonnet-4-5` + AST | Sempre |

Os dois coders fazem fallback um para o outro em caso de falha.

O Architect decide qual LLM recebe cada sistema (`"llm": "claude"` para lógica complexa, `"llm": "deepseek"` para infra/frontend).

---

## Streaming SSE (tempo real)

Workers publicam eventos no Redis channel `project:{id}`. A rota `GET /api/projects/{id}/stream` replaya eventos do banco e subscreve o pubsub para eventos novos.

**Tipos de evento publicados:**

| Tipo | Quando |
|---|---|
| `task_started` | task muda para running |
| `task_created` | nova task enfileirada |
| `task_done` | task concluída com sucesso |
| `task_failed` | task falhou |
| `file` | arquivo gerado (path + content) |
| `status` | mensagem de progresso livre |
| `project_done` | projeto finalizado (inclui `github_url` e `pr_url`) |
| `project_failed` | projeto falhou (após esgotar retries) |
| `project_cancelled` | projeto cancelado pelo usuário |

No `stream`, eventos passados do banco são reproduzidos (replay) antes da subscrição ao pubsub, e tasks já existentes vêm como `task_snapshot`.

---

## GitHub Integration

**Variáveis necessárias no `.env`:**
```
GITHUB_TOKEN=ghp_...       # token com permissão repo
GITHUB_USERNAME=seu_user
```

**CREATE:** cria repo privado no GitHub, faz `git init` local, commita e faz push para `main`.

**MODIFY:** cria branch `ai/<slug>-<timestamp>`, escreve apenas os arquivos do round atual, abre PR. A UI exibe botão "Review PR on GitHub".

**`github_client.py`** contém: `create_repo()`, `init_and_push()`, `push_branch_and_pr()`, `open_pr()`.

---

## Endpoints da API

| Método | Path | Descrição |
|---|---|---|
| `GET` | `/api/projects` | Listar projetos (inclui github_repo, github_pr_url) |
| `POST` | `/api/projects` | Criar projeto (`{"objective": "...", "push_to_github": false}`) |
| `GET` | `/api/projects/{id}/stream` | SSE — replay + eventos em tempo real |
| `POST` | `/api/projects/{id}/messages` | Enviar modificação (modo modify → abre PR) |
| `GET` | `/api/projects/{id}/tasks` | Listar tasks do projeto |
| `POST` | `/api/projects/{id}/cancel` | Cancelar projeto em execução |
| `POST` | `/api/projects/{id}/retry` | Re-enfileirar tasks que falharam/travaram |
| `DELETE` | `/api/projects/{id}` | Apagar projeto + eventos + tasks |
| `GET` | `/api/usage` | Uso de tokens e custo estimado por modelo |

Se `API_KEY` estiver definido no ambiente, toda rota `/api/projects` (e `/api/usage`) exige o header `X-API-Key` (ver `app/api/auth.py`).

---

## Config (`.env`)

```
APP_NAME, APP_ENV
API_HOST, API_PORT
DATABASE_URL          # postgresql+asyncpg://...
OPENAI_API_KEY        # Architect (o4-mini)
GEMINI_API_KEY        # Research
CLAUDE_API_KEY        # Coding + Validation
DEEPSEEK_API_KEY      # Coding (infra/frontend)
PROJECTS_DIR          # diretório local onde projetos são escritos (default no config.py)
REDIS_URL             # redis://localhost:6379/0
GITHUB_TOKEN          # token com permissão repo (só necessário se push_to_github)
GITHUB_USERNAME       # seu usuário GitHub (idem)
API_KEY               # se definido, exige header X-API-Key nas rotas /api
```

---

## Schema / Migrações

**Não há Alembic.** `init_db()` usa `create_all` — só cria tabelas que não existem, não adiciona colunas.

Mudanças de schema exigem DROP das tabelas afetadas:
```sql
DROP TABLE project_tasks CASCADE;
DROP TABLE project_events CASCADE;
DROP TABLE projects CASCADE;
```
Reiniciar uvicorn recria automaticamente.

**Nunca sugerir `create_all` como migração em produção.**

---

## NullPool — por que usamos

O `AsyncEngine` padrão mantém um connection pool ligado ao event loop onde foi criado. Celery cria um novo `asyncio.run()` por task (novo event loop), o que corrompe conexões do pool. `NullPool` desativa o pool — cada `async with AsyncSessionLocal()` cria e fecha sua própria conexão. Overhead mínimo para o nosso volume de uso.

---

## Regras para Claude

### 🔴 REGRA FUNDAMENTAL — NUNCA LER O `.env`
**Jamais usar Read, cat, ou qualquer ferramenta para abrir o arquivo `.env`.** Ele contém chaves de API reais. Para verificar ou editar variáveis de ambiente, usar sempre o `.env.example` — que tem a mesma estrutura mas sem valores reais. Se precisar saber se uma variável está preenchida, perguntar ao usuário.

### Antes de qualquer edição
- Ler os arquivos relevantes primeiro. Nunca assumir conteúdo pelo nome.
- Confirmar com o usuário antes de `DROP TABLE` ou qualquer operação destrutiva.

### Código
- Sem comentários óbvios. Só comentar WHY não-óbvio.
- Sem abstrações prematuras.
- Sem tratamento de erro para casos impossíveis.
- `dict | None = None` para parâmetros opcionais (Python 3.10+ union syntax).

### Celery / async
- Cada Celery task deve ter exatamente `asyncio.run()` por bloco de operações DB. Com `NullPool` múltiplas chamadas são seguras, mas agrupar operações no mesmo `async with` é preferível.
- Sempre importar todos os modelos no topo de `ai_tasks.py` para evitar erro de mapper do SQLAlchemy.
- Celery sempre com `--pool=solo` no Windows. Nunca sugerir outro pool.

### GitHub
- `write_files` detecta automaticamente create vs modify verificando `proj.github_repo`.
- Para modify, usar `_collect_files_current_round()` — não `_collect_all_files()`.
- Operações git/GitHub são síncronas (subprocess + requests) — chamadas fora do `asyncio.run()`.

### Schema
- Alertar proativamente sobre DROP TABLE quando uma mudança de schema for necessária.
- Campos novos em modelos existentes sempre exigem DROP + restart.

### Respostas
- Mostrar apenas o diff real quando a mudança for pequena.
- Para mudanças multi-arquivo, listar tabela de arquivos alterados no fim.
- Não repetir código que não mudou.
- Alertar proativamente sobre efeitos colaterais.
