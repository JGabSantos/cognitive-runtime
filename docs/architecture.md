# Modular Cognitive Runtime — Architecture

> **⚠️ Documento de visão (north-star), não estado atual.**
> Este arquivo descreve o desenho-alvo de longo prazo. Vários componentes aqui
> (9 domínios cognitivos, Governor/Memory/Reporter agents, ChromaDB/pgvector,
> LlamaIndex, cache semântico, sandbox Docker de execução) **ainda não estão
> implementados**. Para o que de fato existe e roda hoje, veja o
> [README](../README.md). O sistema atual implementa um subconjunto: Architect,
> Research, dois Coders e a Validação, sobre um pipeline Celery/Redis.

## Objective

A modular cognitive runtime using LangGraph as the orchestration layer. The goal is **not** a monolithic AI agent, but a scalable distributed reasoning system composed of:

- specialized cognitive domains
- deterministic infrastructure layers
- isolated execution contexts
- externalized memory systems
- hierarchical orchestration

The system behaves like:

- a distributed operating system for cognition
- a network of specialized workers
- a deterministic workflow runtime with reasoning modules

And **not** like:

- a chatbot with tools
- prompt chaining spaghetti
- a giant autonomous black-box agent

**Core principles:** scalability · low latency · context efficiency · operational robustness · long-running workflows · parallel execution · low token waste · maintainability · deterministic control

---

## Core Stack

**Orchestration Layer**

| Component     | Technology                       |
|---------------|----------------------------------|
| Graph runtime | LangGraph                        |
| Language      | Python                           |
| Cache/queue   | Redis                            |
| Persistence   | PostgreSQL                       |

**Responsibilities:** DAG execution, state management, retries, scheduling, branching, checkpointing, concurrency, workflow persistence, observability, subgraph orchestration.

---

## Key Architectural Decision: Fewer Agents

The architecture intentionally **reduces** the number of active cognitive agents to avoid:

- excessive prompt handoffs
- graph entropy
- context pollution
- checkpoint explosion
- orchestration overhead

Infrastructure responsibilities are **not** modeled as agents. Examples — retrieval, embeddings, reranking, chunking, caching, pruning — are deterministic infrastructure layers, not cognitive entities.

---

## Cognitive Domains

| # | Domain | Primary Model | Fallback | Responsibility |
|---|--------|---------------|----------|----------------|
| 1 | **Architect Agent** | o4-mini → GPT-4o | Claude Sonnet | Planning, decomposition, DAG generation, dependency analysis, orchestration logic |
| 2 | **Research Agent** | Gemini 2.0 Flash / 1.5 Pro | Perplexity API | Documentation, APIs, RFCs, grounding, web retrieval |
| 3 | **Complex Coder** | Claude Sonnet | GPT-4o | Architecture-heavy implementation, refactors, difficult coding |
| 4 | **Fast Coder** | DeepSeek Coder V3 | Codestral | Boilerplate, CRUD, repetitive/simple implementation |
| 5 | **Validator / Critic** | Claude Sonnet | GPT-4o | Review, debugging, architecture validation, edge-case analysis |
| 6 | **Security Auditor** | GPT-4o / Claude | Local security tooling | Security review before execution |
| 7 | **Governor Agent** | o4-mini | GPT-4o | Retry logic, loop prevention, orchestration sanity, failure handling, budget control |
| 8 | **Memory Synthesizer** | GPT-4o-mini | Lightweight local model | Episodic memory compression, checkpoint summarization, memory pruning |
| 9 | **Reporter / Synthesizer** | GPT-4o-mini | Local Llama model | Human-readable summaries and final outputs |

---

## Deterministic Infrastructure Layers

These are **not agents** — they are infrastructure.

| Layer | Technology | Responsibility |
|-------|------------|----------------|
| Vector DB | ChromaDB / pgvector | Semantic storage |
| Retrieval Framework | LlamaIndex | Retrieval orchestration |
| Embeddings | BGE-M3 | Semantic embeddings |
| Reranking | Jina Reranker | Semantic reranking |
| Semantic Cache | Redis + GPTCache | Reuse expensive reasoning |
| Execution Layer | Docker Sandbox | Deterministic isolated execution |
| Queue Layer | Redis / Celery | Task scheduling |
| Observability | LangSmith / OpenTelemetry | Tracing and debugging |

---

## Subgraph Architecture

Isolated LangGraph subgraphs prevent global state pollution, context explosion, noisy checkpoints, and cross-domain interference.

```
Main Graph
├── Architect Subgraph
├── Research Subgraph
├── Coding Subgraph
├── Validation Subgraph
└── Memory Subgraph
```

Each subgraph:

- owns local state
- maintains local checkpoints
- receives isolated context
- communicates through structured outputs only

---

## Context Engineering Strategy

Agents **never** receive the entire project context. Each domain only receives:

- relevant files
- local summaries
- dependency-related chunks
- retrieved context
- task-specific artifacts

Goals: reduce token usage · improve reasoning quality · minimize hallucinations · reduce context drift

---

## Memory Architecture

LLMs are **not** memory systems. Persistent memory is externalized via:

- vector databases
- embeddings
- episodic summaries
- semantic retrieval
- compressed checkpoints

Supported operations: memory pruning · checkpoint compaction · episodic summarization · retrieval prioritization · TTL/aging strategies

> **Warning:** LangGraph checkpoint growth is a major scaling risk. Checkpoint compaction and summarization are mandatory.

---

## Execution Principles

### Deterministic Execution

LLMs **never** directly execute code. LLMs may generate commands, suggest actions, analyze failures, and propose fixes. Actual execution happens inside Docker sandboxes or isolated deterministic subprocesses.

### Hierarchical Cost Scaling

| Tier | When to use |
|------|-------------|
| Expensive reasoning models | Difficult planning, architecture decisions, critical debugging, complex validation |
| Cheap / local models | Repetitive generation, summarization, memory compression, low-risk operations |

### Multi-Layer Validation

Validation combines: deterministic checks · runtime checks · tests · AST parsing · schema validation · linting · security analysis · LLM reasoning.

LLM-only validation is insufficient.

---

## Planned Workflow

```
User Input
    ↓
Architect Agent
    ↓
Research + Retrieval  (parallelized)
    ↓
Coding Subgraph
    ├── Complex Coder
    └── Fast Coder
    ↓
Validation Subgraph
    ├── Validator
    ├── Security Auditor
    └── Deterministic Validation
    ↓
Executor (Docker Sandbox)
    ↓
Governor Agent
    ↓
Memory Synthesizer
    ↓
Reporter
    ↓
User
```

---

## Design Philosophy

**Prioritizes:**
- fewer cognitive domains
- stronger orchestration
- deterministic infrastructure
- isolated subgraphs
- aggressive context minimization
- semantic caching
- parallel execution
- memory compaction

**Avoids:**
- excessive micro-agents
- unnecessary LLM routing
- prompt chaining entropy
- uncontrolled context accumulation

---

## Open Questions / Critical Review Areas

1. Scalability
2. Graph entropy
3. Orchestration complexity
4. Operational cost
5. Latency bottlenecks
6. Context engineering
7. Checkpoint growth
8. Memory hierarchy
9. Retrieval strategy
10. Subgraph isolation
11. Security risks
12. Failure handling
13. Model allocation efficiency
14. Observability
15. Maintainability

Additional questions:
- Should any domains merge further?
- Are local models sufficient in additional layers?
- Is orchestration overly centralized?
- Is LangGraph the correct long-term orchestration framework?
- Does the architecture risk becoming orchestration-heavy instead of reasoning-efficient?
