# Architectural Decisions

Registro de decisões não-óbvias. O *porquê* — não o *o quê*.

> **⚠️ Algumas entradas descrevem uma arquitetura anterior, já removida.**
> As decisões **004, 005, 006, 007 e 009** referem-se a um *workflow engine*
> próprio (`WorkflowContext`, `executor_service`, `app/workflows/`,
> `ExecutionCheckpoint`, recovery no startup) que **não existe mais** — o pipeline
> atual é baseado em Celery + LangGraph (ver [README](../README.md) e
> [CLAUDE.md](../CLAUDE.md)). Mantidas aqui apenas como registro histórico.
> As decisões **001, 002, 003, 008 e 010 continuam válidas** e refletem o código atual.

---

## 001 — Celery com `--pool=solo` no Windows

**Decisão:** Usar `--pool=solo` em desenvolvimento Windows.

**Motivo:** Celery usa `multiprocessing` por padrão, que não funciona corretamente no Windows com código async. `--pool=solo` roda tudo em thread única, sem `fork`. Suficiente para desenvolvimento local.

**Impacto:** Em produção Linux, trocar para `--pool=prefork` ou usar Celery com gevent/eventlet conforme necessidade de concorrência.

---

## 002 — IDs como `str(uuid4())` em vez de UUID nativo

**Decisão:** PKs são `String` com default `lambda: str(uuid4())`.

**Motivo:** Evita problemas de serialização entre SQLAlchemy, Pydantic e JSON. UUID nativo do Postgres requer tratamento especial em vários pontos da stack.

---

## 003 — Sem Alembic (por ora)

**Decisão:** `init_db()` usa `create_all`. Mudanças de schema exigem DROP TABLE manual.

**Motivo:** O schema ainda está em evolução rápida. Alembic agrega overhead de manutenção de migrations quando o modelo muda frequentemente. Adotar quando o schema estabilizar.

**Risco:** Dados de desenvolvimento são perdidos a cada mudança de schema. Aceitável nesta fase.

---

## 004 — `WorkflowContext` como subclasse de `dict`

**Decisão:** `WorkflowContext(dict)` em vez de Pydantic model ou dataclass.

**Motivo:** Steps escrevem e leem contexto dinamicamente durante execução — o schema não é conhecido em tempo de compilação. `dict` permite flexibilidade máxima. A conversão `dict(context)` antes de salvar em JSONB é o único ponto de serialização necessário.

**Trade-off:** Sem type safety no contexto. Aceitável enquanto os steps são simples e o contexto é inspecionável via logs.

---

## 005 — `executor_service` como wrapper fino

**Decisão:** `executor_service.execute_task()` apenas delega para `task_executor.execute_task_workflow()`.

**Motivo:** Separação de camadas — `services/` é ponto de entrada estável para o domínio; `application/` contém a lógica de orquestração que pode crescer. Permite que `executor_service` evolua (ex: pré/pós processamento) sem tocar em callers.

---

## 006 — Recovery no startup da FastAPI

**Decisão:** `recover_incomplete_tasks()` roda no lifespan antes de aceitar requests.

**Motivo:** Tasks em `QUEUED | RUNNING | RETRYING` no momento de um crash precisam ser retomadas. O startup é o ponto mais confiável para isso — antes de qualquer novo request entrar.

**Risco:** Se o volume de tasks pendentes for alto, o startup pode ser lento. Mitigar com limite de recovery paralelo quando necessário.

---

## 007 — Checkpoint com `context` JSONB

**Decisão:** `ExecutionCheckpoint.context` armazena snapshot do `WorkflowContext` em cada step.

**Motivo:** Permite resume exato a partir do último checkpoint — o contexto acumulado pelos steps anteriores é restaurado, não apenas o número do step. Essencial para workflows com estado (AI agents, long-running tasks).

**Implementação:** Sempre salvar `dict(context)` — nunca a instância `WorkflowContext` diretamente.

---

## 010 — Architect e Research em paralelo com fan-out estático

**Decisão:** `architect_node` e `research_node` partem do `START` com duas arestas separadas — LangGraph executa os dois simultaneamente e só avança para `synthesize_node` quando ambos terminam.

**Motivo:** Research (I/O bound — API externa) e Planning (CPU/LLM bound) não têm dependência entre si. Rodar em paralelo reduz latência total ao custo zero de complexidade — é apenas `add_edge(START, "architect")` + `add_edge(START, "research")`.

**Alternativa descartada:** `Send` API do LangGraph — útil para paralelismo dinâmico (número variável de branches em runtime). Fan-out estático é suficiente aqui e mais legível.

---

## 009 — Orchestration layer separada do workflow engine

**Decisão:** LangGraph (`app/orchestration/`) é uma camada separada do workflow engine (`app/workflows/`). O workflow engine chama a orchestration, não o contrário.

**Motivo:** O workflow engine cuida de durabilidade, checkpoints, retries e recovery — infraestrutura. O LangGraph cuida de raciocínio cognitivo — domínio. Misturar os dois criaria dependência circular e tornaria a troca de framework de orquestração destrutiva para a infraestrutura.

**Impacto:** Cada `WorkflowStep` pode invocar um subgraph cognitivo independente. O resultado volta via `context`, que é persistido no checkpoint JSONB.

---

## 008 — `expire_on_commit=False` na session

**Decisão:** `async_sessionmaker` com `expire_on_commit=False`.

**Motivo:** Em código async, acessar atributos de objetos após `commit()` sem `expire_on_commit=False` causaria lazy loading implícito que quebra com sessão async. `refresh()` explícito é feito onde necessário.
