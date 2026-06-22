# Cognitive Runtime

Um backend distribuído e multi-agente que transforma a descrição em linguagem
natural de um projeto de software em um código-fonte funcional e validado —
planejado, gerado, revisado e publicado no GitHub por um conjunto de LLMs
especializados rodando **em paralelo** sobre um pipeline Celery/Redis, com o
progresso transmitido ao navegador em tempo real via SSE.

> **O que é engenharia e o que é IA.** O *código de aplicação que o sistema
> produz* é escrito por LLMs (Claude, DeepSeek, GPT, Gemini). Tudo o que torna
> isso confiável — o grafo de orquestração, o pipeline paralelo de tarefas, o
> modelo de banco/sessão, o controle de concorrência na fase de escrita, o loop
> de validação multi-estágio e a camada de streaming — é engenharia escrita à
> mão. Este repositório é sobre o **runtime**, não sobre os prompts.

---

## Por que existe

Pedir a um LLM para "escrever meu app" de uma vez só desmorona em qualquer
coisa não-trivial: sem paralelismo, sem validação, sem recuperação, sem
visibilidade. O Cognitive Runtime trata geração de código como um **problema de
workflow distribuído**, e não como um problema de prompt:

- **decompõe** o objetivo em *sistemas* independentes e roteia cada um para o
  modelo mais barato capaz de fazer o trabalho bem;
- **gera todos em paralelo**, como tarefas separadas na fila;
- **valida de forma determinística** (checagens de AST + estrutura + segurança)
  antes de confiar na auto-avaliação de qualquer LLM;
- **transmite cada passo**, para que o processo seja observável, não uma caixa-preta;
- **publica** o resultado no GitHub e abre um **pull request** para cada
  alteração subsequente.

É um projeto de portfólio demonstrando Python assíncrono, orquestração de
tarefas distribuídas e controle de concorrência — não um produto.

---

## Arquitetura

```
                         ┌─────────────┐
   Navegador (React 19) ─▶  FastAPI     │  POST /api/projects
        ▲                │  (async)     │
        │ SSE            └──────┬───────┘
        │                       │ enfileira
        │              ┌────────▼─────────┐
        │              │   Redis 7         │  broker + pub/sub
        │              │  broker | pubsub  │
        │              └───┬───────────▲───┘
        │   publica eventos│           │ .delay()
        │                  ▼           │
        │        ┌───────────────────────────────┐
        └────────│        Worker(s) Celery        │
   GET /stream   │   (subgrafos LangGraph)        │
   (replay + sub)│                                 │
                 │  plan ─▶ generate ─▶ validate   │
                 │            (paralelo)  │        │
                 │                 ┌──────┴─────┐  │
                 │              passou       falhou │
                 │                 │     refine ≤2 │
                 │                 ▼              │
                 │              write ─▶ disco + GitHub
                 └─────────────────┬───────────────┘
                                   ▼
                         PostgreSQL 16 (estado)
```

### O pipeline (Celery → Redis → SSE)

```
POST /api/projects
  └─ plan_project                      Architect (o4-mini → gpt-4o)
       ├─ + Research (gemini-2.5-flash)  ── em paralelo no modo "create"
       └─ fan-out: uma tarefa generate por sistema
            │
            ├─ generate_system   (paralelo)   Claude Sonnet 4.5 OU DeepSeek Coder
            │     └─ validate_system          AST + estrutura + segurança + revisão LLM
            │           ├─ falhou & retries<2 ─▶ refine_system ─▶ valida de novo
            │           └─ todos prontos      ─▶ write_files (reivindicado atomicamente)
            │
            └─ write_files
                  ├─ CREATE: escreve arquivos → git init → cria repo → push main
                  └─ MODIFY: branch ai/<slug>-<ts> → push → abre Pull Request
```

Cada transição de estado publica um evento no canal Redis `project:{id}`.
`GET /api/projects/{id}/stream` primeiro faz **replay** do histórico do projeto
a partir do Postgres (eventos passados + um snapshot de cada tarefa) e só então
assina o pub/sub ao vivo — de modo que um cliente que conecta tarde ainda vê a
história completa.

### Roteamento de modelos

| Papel       | Modelo                         | Usado para                                            |
|-------------|--------------------------------|-------------------------------------------------------|
| Architect   | `o4-mini` (fallback `gpt-4o`)  | Decompor o objetivo em sistemas e atribuir um modelo a cada |
| Research    | `gemini-2.5-flash`             | Contexto técnico (apenas no modo create)              |
| Coder       | `claude-sonnet-4-5`            | Lógica de negócio, API, models, código crítico        |
| Coder       | `deepseek-coder`               | Infra, Docker, frontend, config, utilitários          |
| Validator   | `claude-sonnet-4-5` + AST      | Revisão de qualidade sobre as checagens determinísticas |

O Architect decide, por sistema, qual coder usar; os dois coders fazem fallback
um para o outro em caso de falha.

---

## Destaques de engenharia

São estas as partes que valem a leitura do código:

- **Reivindicação atômica da escrita — sem publicação dupla.**
  Vários workers `validate_system` terminam ao mesmo tempo; exatamente um deve
  disparar o `write_files` final. `_try_claim_write()` toma um lock
  `SELECT … FOR UPDATE` na linha do projeto, reconfere que todo sistema tem uma
  validação terminal e insere a tarefa `write` dentro dessa transação — assim,
  uma corrida entre workers não consegue construir nem publicar em duplicidade.
  → [app/workers/ai_tasks.py](app/workers/ai_tasks.py)

- **Paralelismo real sobre Celery, não teatro de asyncio.**
  Cada sistema é a sua própria tarefa na fila, então a geração, validação e
  refinamento de sistemas diferentes se sobrepõem. Semáforos por provedor
  (Claude = 2, DeepSeek = 3) limitam as chamadas de API concorrentes dentro de
  um worker.
  → [app/orchestration/subgraphs/coding.py](app/orchestration/subgraphs/coding.py)

- **Validação determinística antes do julgamento do LLM.**
  Quatro estágios: `ast.parse` para sintaxe (o portão rígido de aprovação/falha),
  diff estrutural entre planejado e gerado, varredura de segurança por regex
  (segredos hardcoded, SQL injection via f-string, `eval`/`exec`/`pickle`) e só
  então uma revisão de qualidade do Claude pontuada contra um limiar de 7.0.
  Sistemas que falham são mapeados de volta ao seu dono e reenfileirados para um
  loop de refinamento limitado (≤ 2 tentativas).
  → [app/orchestration/subgraphs/validation.py](app/orchestration/subgraphs/validation.py)

- **SSE com replay de histórico.** Clientes que conectam tarde reconstroem o
  estado completo a partir do banco antes de irem ao vivo — o stream é retomável,
  não "dispare e esqueça".
  → [app/api/routes/projects.py](app/api/routes/projects.py)

- **NullPool para async sobre Celery.** O Celery cria um novo event loop por
  tarefa; um `AsyncEngine` com pool entregaria conexões presas a um loop morto.
  O `NullPool` faz cada sessão abrir e fechar a própria conexão — correto, a
  custo desprezível para esta carga.
  → [app/infrastructure/database.py](app/infrastructure/database.py)

- **Cancelamento cooperativo.** O `cancel` revoga as tarefas Celery enfileiradas
  e muda o projeto para `cancelled`; cada tarefa checa `_is_cancelled` antes de
  fazer trabalho caro de LLM, então o que está em voo se esvazia de forma limpa.

---

## Stack

| Camada             | Tecnologia                                           |
|--------------------|------------------------------------------------------|
| API                | FastAPI (async)                                       |
| ORM / Banco        | SQLAlchemy 2.0 async (`Mapped[]`) + NullPool / PostgreSQL 16 |
| Broker / pub-sub   | Redis 7                                               |
| Fila de tarefas    | Celery (`--pool=solo` no Windows)                    |
| Orquestração LLM   | LangGraph (subgrafos isolados por domínio cognitivo) |
| Frontend           | React 19 + Vite + Tailwind + Radix UI, servido como build estático pela FastAPI |
| Integração VCS     | Git + GitHub REST API                                |
| Runtime            | Python 3.12                                           |

---

## Como rodar

Você precisa de chaves de API dos provedores que pretende exercitar (OpenAI,
Anthropic, DeepSeek, Google) e, para a etapa de publicação, de um token do
GitHub. Copie o template e preencha — **nunca commite o `.env`**:

```bash
cp .env.example .env
# edite o .env: OPENAI_API_KEY, CLAUDE_API_KEY, DEEPSEEK_API_KEY, GEMINI_API_KEY,
#               GITHUB_TOKEN, GITHUB_USERNAME
```

### Opção A — Docker (stack completa)

Sobe Postgres, Redis, a API e um worker Celery. A UI é o build React já compilado
em `app/static`, servido pela FastAPI.

```bash
docker compose up -d --build
# UI em http://localhost:8000
```

### Opção B — Dev local (Windows)

```powershell
docker compose up -d postgres redis   # só a infra
.\dev.ps1                              # uvicorn --reload + Celery (auto-restart)
# UI em http://localhost:8000
```

Para trabalhar no frontend com hot reload, rode o servidor de dev do Vite (que
faz proxy de `/api` para o backend) e recompile para `app/static` ao terminar:

```bash
cd frontend
npm install
npm run dev      # http://localhost:5173
npm run build    # gera a saída em ../app/static
```

### Testes

A suíte é totalmente mockada — não precisa de Postgres nem Redis:

```bash
.venv/Scripts/python -m pytest -q     # 14 passed
```

---

## API

| Método   | Caminho                       | Descrição                                    |
|----------|-------------------------------|----------------------------------------------|
| `POST`   | `/api/projects`               | Cria um projeto (`{"objective", "push_to_github"}`) |
| `GET`    | `/api/projects`               | Lista projetos                               |
| `GET`    | `/api/projects/{id}/stream`   | SSE — replay + eventos ao vivo               |
| `POST`   | `/api/projects/{id}/messages` | Solicita uma modificação (abre um PR)        |
| `GET`    | `/api/projects/{id}/tasks`    | Lista as tarefas de um projeto               |
| `POST`   | `/api/projects/{id}/cancel`   | Cancela um projeto em execução               |
| `POST`   | `/api/projects/{id}/retry`    | Re-enfileira tarefas que falharam/travaram   |
| `DELETE` | `/api/projects/{id}`          | Apaga um projeto e seus eventos/tarefas      |
| `GET`    | `/api/usage`                  | Uso de tokens e custo estimado por modelo    |

O `push_to_github` é **opcional** por projeto: desligado, o código gerado é
apenas escrito em disco; ligado, um CREATE publica um repositório novo e um
MODIFY abre um PR. Se `API_KEY` estiver definido no ambiente, toda rota
`/api/projects` exige o header `X-API-Key`.

---

## Decisões técnicas

- **Celery `--pool=solo` no Windows** — o pool prefork padrão quebra com código
  async no Windows; o solo roda single-thread sem `fork`. Em produção Linux,
  usaria prefork/gevent.
- **Chaves primárias como UUID em string** — evita atrito de serialização entre
  SQLAlchemy, Pydantic e JSONB.
- **Sem Alembic ainda** — `create_all` no startup enquanto o schema ainda muda;
  mudanças de schema são aplicadas dropando as tabelas afetadas em dev. Adotar
  Alembic quando o schema estabilizar. (Documentado aqui para ser um trade-off
  consciente, não um descuido.)
- **Build do frontend versionado** — `app/static` é a saída do Vite de
  `frontend/`; versioná-lo permite que a imagem Docker sirva a UI sem uma etapa
  de build Node.

---

## Estado & limitações

- Construído e testado no Windows (daí o `--pool=solo` e o `dev.ps1`).
- O schema é gerido por `create_all`, não por migrations — ok para um demo, não
  para dados de produção.
- A qualidade da saída dos LLMs depende dos provedores; o loop de validação pega
  sintaxe quebrada e cheiros de segurança óbvios, não todo bug de lógica.
