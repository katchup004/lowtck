# Arquiteto de Ofertas

<p align="center">
  <img src="assets/banner.png" alt="Arquiteto de Ofertas — 6 Agentes, Do Zero ao Lancamento" width="100%">
</p>

**Sistema completo de 6 agentes para criacao de produtos digitais low ticket — do zero ao lancamento.**

Uma skill para [Claude Code](https://docs.anthropic.com/en/docs/claude-code) que transforma uma ideia em um produto digital pronto para vender, com pesquisa de mercado, copy, pagina de vendas, criativos e estrategia de anuncios.

---

## O Que Faz

O Arquiteto de Ofertas e um sistema de 6 agentes especializados que trabalham em sequencia. Cada agente constroi sobre o trabalho do anterior, transformando uma ideia crua em um produto digital completo e pronto para lancamento.

```
Ideia → Pesquisa → Copy → VSL → Pagina → Criativos → Anuncios
         Agent 1   Agent 2  Agent 3  Agent 4   Agent 5    Agent 6
```

### Os 6 Agentes

| # | Agente | O Que Entrega |
|---|--------|---------------|
| 1 | **Analista de Mercado** | Relatorio de viabilidade, analise de oferta/demanda, mapa de dores (3 pilares), persona detalhada, veredito GO/NO-GO |
| 2 | **Copywriter de Produto** | Mecanismo unico batizado, arquitetura do funil (front-end + bumps + upsells + downsells), framework de promessa e garantia, banco completo de copy |
| 3 | **Roteirista de VSL & Copy de Vendas** | Roteiro VSL completo com 10 blocos cronometrados, copy da pagina de vendas com 12 secoes estruturadas |
| 4 | **Construtor de Pagina de Vendas** | Pagina HTML responsiva, mobile-first, sem frameworks externos, com placeholders para assets, Pixel e GTM |
| 5 | **Diretor de Criativos** | Especificacoes JSON para geracao de imagens (NanoBanana), 7 angulos de criativo, 4 formatos (feed, stories, landscape, carrossel) |
| 6 | **Estrategista de Trafego Pago** | Estrategia completa de Facebook/Meta Ads em 3 fases (validacao, otimizacao, escala), mapeamento de publicos, KPIs, budget, checklist de lancamento |

---

## Metodologia

A skill e fundamentada em duas metodologias comprovadas:

### Framework Fernando Miranda — Construcao de Ofertas Irresistiveis

**Formula central: Valor = Oportunidade - Risco**

- **Oportunidade:** Resultado concreto + menor tempo + menor esforco = "pilula magica"
- **Risco:** Reduzido por prova social, prova logica, autoridade e garantia
- **Mecanismo Unico:** O "como" diferenciado que te separa de todos os concorrentes
- **Teste do "friozinho na barriga":** Se a garantia nao te da um leve medo, esta timida demais

### Metodo Guissa Les — Pesquisa de Publico em 3 Pilares

| Pilar | Fonte | Tipo de Dor | Profundidade |
|-------|-------|-------------|-------------|
| 1 | YouTube (comentarios) | Dores comuns | O que as pessoas admitem em publico |
| 2 | Instagram (caixinhas) | Dores latentes | O que escondem mas confessam com anonimato |
| 3 | Lives | Dores cruas | A verdade nua entre pares |

### Principios Centrais

1. **Empatia antes de engenharia** — entender o cliente tao bem que o produto se vende sozinho
2. **COPY + X** — X e a pesquisa de publico, o fator mais importante
3. **Clareza mata confusao** — confusao e inimiga da conversao
4. **Promessa ousada → produto ousado** — a promessa forca o produto a ser excelente
5. **Novo o suficiente para gerar esperanca, conhecido o suficiente para ser crivel** — o equilibrio do mecanismo unico

---

## Instalacao

### Pre-requisitos

- [Claude Code](https://docs.anthropic.com/en/docs/claude-code) instalado e configurado
- Conta Anthropic com acesso ao Claude

### Instalacao Rapida (Recomendada)

Copie o arquivo da skill para o diretorio de comandos do Claude Code:

```bash
# Clonar o repositorio
git clone https://github.com/NoelCunha/arquiteto-de-ofertas.git

# Copiar a skill para o diretorio do Claude Code
cp arquiteto-de-ofertas/arquiteto-de-ofertas.md ~/.claude/commands/
```

### Instalacao Manual

1. Baixe o arquivo `arquiteto-de-ofertas.md` deste repositorio
2. Coloque-o na pasta `~/.claude/commands/` (global) ou `.claude/commands/` (por projeto)
3. Reinicie o Claude Code

### Verificar Instalacao

No Claude Code, digite `/` e procure por `arquiteto-de-ofertas` na lista de skills disponiveis.

---

## Como Usar

### 1. Ativar a Skill

No Claude Code, digite:

```
/arquiteto-de-ofertas
```

### 2. Responder as Perguntas Iniciais

A skill vai pedir 9 informacoes essenciais:

| # | Pergunta | Exemplo |
|---|----------|---------|
| 1 | Nicho/Mercado | Saude, financas, relacionamentos |
| 2 | Problema especifico | Insonia, zumbido no ouvido, ansiedade |
| 3 | Publico-alvo | Mulheres 40-60 anos, classe B/C |
| 4 | Tipo de produto | Ebook, video-aulas, protocolo, templates |
| 5 | Preco do front-end | R$47, R$67, R$97 |
| 6 | Assets existentes | Depoimentos, autoridade no nicho |
| 7 | Concorrentes conhecidos | Produtos similares que voce conhece |
| 8 | Idioma | pt-BR (padrao) ou ingles |
| 9 | Plataforma de vendas | Hotmart, Kiwify, Eduzz |

### 3. Acompanhar os 6 Agentes

Cada agente trabalha em sequencia. Apos cada entrega, voce pode:

- **Aprovar** → Proximo agente
- **Pedir ajustes** → O agente revisa antes de prosseguir
- **Voltar** → Retornar a um agente anterior para ajustar fundacoes

### 4. Receber as Entregas

Ao final dos 6 agentes, voce tera:

```
 Relatorio de viabilidade de mercado
 Mapa de dores (comuns, latentes, cruas)
 Persona com medos especificos
 Mecanismo unico batizado e ancorado
 Arquitetura do funil completo
 Framework de promessa e garantia
 Banco de copy (headlines, bullets, CTAs, objecoes)
 Roteiro VSL completo
 Copy da pagina de vendas
 Pagina HTML responsiva pronta
 JSON de criativos para geracao de imagens
 Estrategia completa de Facebook Ads
 Mapeamento de publicos
 KPIs e metricas de referencia
 Planejamento de budget (3 cenarios)
 Checklist de lancamento
 Arvore de decisao para escala
```

---

## Detalhamento dos Agentes

### Agent 1: Analista de Mercado

**Input:** Nicho e problema proposto pelo usuario
**Output:** Relatorio de viabilidade completo

O que ele faz:
- Pesquisa volume de busca e tendencias (Google Trends)
- Valida demanda no YouTube (views, comentarios, engajamento)
- Analisa sinais sociais (Instagram, TikTok, Facebook)
- Pesquisa em foruns e comunidades (Reddit, Quora)
- Mapeia concorrentes diretos (Hotmart, Kiwify, Eduzz, Udemy)
- Avalia nivel de sofisticacao do mercado (1 a 5)
- Executa pesquisa de dores nos 3 pilares (YouTube, Instagram, Lives)
- Define persona detalhada com medos especificos
- Emite veredito GO / CAUTION / NO-GO com score 1-10

**Criterio de parada:** Somente prossegue se o veredito for GO ou CAUTION.

### Agent 2: Copywriter de Produto

**Input:** Relatorio do Agent 1
**Output:** Arquitetura completa da oferta

O que ele faz:
- Cria o mecanismo unico (nome + definicao + ancoragem em provas existentes)
- Projeta o funil completo: front-end, order bumps, upsells, downsells
- Constroi o framework de promessa seguindo o padrao "pilula magica"
- Define a garantia usando o "teste do friozinho na barriga"
- Mapeia inevitabilidade e custo da inacao
- Gera banco de copy: 10 headlines, 5 subheadlines, 15+ bullets de beneficio, 10+ fascinations, 5 CTAs, tabela de objecoes/respostas

### Agent 3: Roteirista de VSL & Copy de Vendas

**Input:** Assets do Agent 2
**Output:** Roteiro VSL + Copy da pagina

O que ele faz:
- Escreve roteiro VSL completo com 10 blocos cronometrados (~16 min):
  - Gancho (0:00-0:30) → Identificacao (0:30-2:00) → Ruptura (2:00-3:00) → Historia (3:00-5:00) → Mecanismo (5:00-8:00) → Prova (8:00-10:00) → Oferta (10:00-13:00) → Garantia (13:00-14:00) → Custo da Inacao (14:00-15:00) → CTA Final (15:00-16:00)
- Estrutura copy da pagina com 12 secoes:
  - Above the fold → Identificacao → Por que outros falharam → Mecanismo unico → Produto → Bonus → Empilhamento → Garantia → Prova social → FAQ → Ultimo CTA → Footer

### Agent 4: Construtor de Pagina de Vendas

**Input:** Copy do Agent 3
**Output:** Arquivo HTML completo e responsivo

Especificacoes tecnicas:
- Mobile-first (85%+ do trafego brasileiro e mobile)
- HTML unico com CSS e JS inline
- Sem frameworks externos (zero Bootstrap, zero jQuery)
- Target: menos de 50KB
- Sistema de placeholders para assets reais
- Pixel do Facebook e GTM pre-configurados
- Elementos de conversao: sticky CTA, FAQ accordion, selo de garantia
- Breakpoints: mobile (<768px), tablet (768-1024px), desktop (>1024px)

### Agent 5: Diretor de Criativos

**Input:** Copy do Agent 2 + Pesquisa do Agent 1
**Output:** JSON completo com especificacoes de criativos

Formatos gerados:
| Formato | Dimensoes | Quantidade |
|---------|-----------|-----------|
| Feed Quadrado | 1080x1080 | 5-7 |
| Stories/Reels | 1080x1920 | 3-5 |
| Feed Paisagem | 1200x628 | 3-4 |
| Carrossel | 1080x1080 (x5) | 2-3 sets |

7 angulos de criativo:
1. Espelho/Frustracao — refletir a dor atual
2. Antes e Depois — mostrar transformacao
3. Autoestima/Vergonha Velada — tocar dor latente
4. Metodo do Mundo Real (UGC) — depoimento organico
5. Autoridade/Prova Logica — apelar ao racional
6. Urgencia/Custo da Inacao — motivar pela perda
7. Curiosidade/Mecanismo — gerar intriga sobre o metodo

Cada criativo e especificado em JSON com layers (background, imagem, textos, CTA), copy do anuncio (primary text, headline, description) e guidelines visuais.

### Agent 6: Estrategista de Trafego Pago

**Input:** Todos os outputs anteriores
**Output:** Estrategia completa de Facebook/Meta Ads

Estrutura em 3 fases:

**Fase 1 — Validacao (Dias 1-7)**
- Campanha de teste de criativos (CBO)
- 3 ad sets com publicos diferentes
- 5 ads por ad set (um por angulo)
- Regras de otimizacao (quando matar, quando escalar)

**Fase 2 — Otimizacao (Dias 8-21)**
- Escala dos vencedores com variacoes
- Novos publicos baseados nos dados
- Campanha de remarketing dedicada
- Criativos especificos para remarketing

**Fase 3 — Escala (Dia 22+)**
- Escala vertical (aumentar budget)
- Escala horizontal (novos publicos)
- Escala criativa (novos angulos)
- Escala de plataforma (Google, TikTok)

Inclui tambem:
- Mapeamento completo de publicos (frios, mornos, quentes, lookalikes)
- Tabela de KPIs com metas e acoes corretivas
- Diagnostico rapido (CPC alto? CTR baixo? Conversao ruim?)
- Planejamento de budget em 3 cenarios (conservador, moderado, agressivo)
- Checklist de lancamento pre/pos
- Arvore de decisao para escala

---

## Adaptacao ao Mercado Brasileiro

A skill foi projetada especificamente para o mercado brasileiro:

| Aspecto | Adaptacao |
|---------|-----------|
| Prova social | Depoimentos de pessoas comuns, nao celebridades |
| Historias | Pessoais e relatables ("Maria, de Curitiba") |
| Velocidade | Resultados em dias/semanas, nao meses |
| Credibilidade | Sem promessas perfeitas ("100% garantido" perde confianca) |
| Urgencia | Real, baseada na dor, nao em timers falsos |
| Pagamento | Parcelamento em 12x, desconto no PIX |
| Suporte | WhatsApp como canal de confianca |
| Design | Mobile-first (85%+ do trafego) |
| Tom | Informal mas respeitoso ("voce", nao "senhor") |

---

## Estrutura do Repositorio

```
arquiteto-de-ofertas/
├── README.md                    # Este arquivo
├── arquiteto-de-ofertas.md      # Arquivo da skill (copiar para ~/.claude/commands/)
├── docs/
│   ├── guia-instalacao.md       # Guia detalhado de instalacao
│   ├── exemplos-de-uso.md       # Exemplos praticos por nicho
│   └── metodologia.md           # Base teorica detalhada
├── examples/
│   └── exemplo-output.md        # Exemplo de output completo
└── LICENSE                      # Licenca MIT
```

---

## Exemplos de Nichos Testados

A skill funciona para qualquer nicho de info-produto, mas foi otimizada para:

- **Saude:** Emagrecimento, zumbido, insonia, TDAH, ansiedade, dores cronicas
- **Relacionamentos:** Reconquista, seduccao, comunicacao, casamento
- **Financas:** Renda extra, investimentos, organizacao financeira
- **Produtividade:** Foco, habitos, organizacao, gestao de tempo
- **Habilidades:** Ingles, programacao, design, culinaria, musica
- **Beleza:** Skincare, rejuvenescimento, cabelo, autoestima

---

## Dicas para Melhores Resultados

1. **Seja especifico na entrada** — "mulheres 40-60 com zumbido no ouvido" converte melhor que "saude"
2. **Confie no veredito do Agent 1** — se o mercado nao e viavel, mude de nicho
3. **Revise cada agente** — aprove somente quando estiver satisfeito
4. **Teste os criativos** — gere as imagens no NanoBanana e teste pelo menos 5 variacoes
5. **Siga o checklist de lancamento** — cada item existe por um motivo
6. **Nao pule o remarketing** — e onde esta o lucro real no low ticket

---

## Contribuindo

Contribuicoes sao bem-vindas! Se voce quer melhorar a skill:

1. Fork este repositorio
2. Crie uma branch (`git checkout -b feature/melhoria`)
3. Commit suas mudancas (`git commit -m 'Adiciona nova funcionalidade'`)
4. Push para a branch (`git push origin feature/melhoria`)
5. Abra um Pull Request

### Ideias para contribuicao:
- Novos angulos de criativo
- Templates de email marketing (follow-up pos-compra)
- Integracao com outras plataformas de anuncio (Google Ads, TikTok Ads)
- Traducao para ingles/espanhol
- Exemplos de output por nicho

---

## Licenca

Este projeto esta licenciado sob a licenca MIT — veja o arquivo [LICENSE](LICENSE) para detalhes.

---

## Autor

**Noel Cunha** — [GitHub](https://github.com/NoelCunha)

Criado com Claude Code por Anthropic.

---

> "O papel do marketing e conhecer tao bem o cliente e o mercado que o produto se ajusta a ele e vende sozinho." — Peter Drucker


---

## Gerenciador web dos agentes (este repositório)

Interface web local, sem dependências externas (apenas Python 3.8+):

```bash
python3 web/server.py --host 127.0.0.1 --port 8000
# abra http://localhost:8000
```

### Telas

- **Projetos:** cria projetos com os dados do produto e executa os agentes ativos. Cada provedor configurado vira uma **trilha** própria: as trilhas rodam em paralelo, com o mesmo projeto, e cada uma usa só o seu provedor. As saídas aparecem lado a lado, uma coluna por provedor, com status próprio, para comparação. Você pode editar as saídas e marcar cada uma como concluída ou aprovada. Quando a execução terminar, o botão **Gerar PDF** baixa um relatório com os dados do projeto e as saídas de cada provedor, uma seção por provedor (gerado sem bibliotecas externas, em `web/pdf.py`).
- **Agentes ativos por projeto:** a trilha padrão é formada pelos agentes **1 (Analista de Mercado), 2 (Copywriter de Produto), 5 (Diretor de Criativos) e 6 (Estrategista de Tráfego)**. Os agentes **3 (Roteirista & Copy de Vendas)** e **4 (Construtor de Página)** vêm **desligados** por padrão, porque os provedores gratuitos costumam responder 503 nesse volume. Ligue-os no formulário do projeto ou pelo botão em cada agente quando tiver uma API paga.
- **Agentes:** edita as instruções dos 6 agentes e das seções gerais. Cada salvamento gera um backup em `data/backups/`.
- **Chaves de API:** cole a chave de cada provedor, veja só os últimos 4 caracteres, troque ou remova a chave e teste a conexão. Você não precisa editar arquivos. Um teste com 503 aparece em amarelo: a chave foi aceita e só o provedor está sobrecarregado.

### Onde ficam os dados

Tudo fica no seu computador, na pasta `data/` (ignorada pelo Git):

| Arquivo | Conteúdo |
|---|---|
| `data/projects.json` | todos os projetos, seus inputs, status e as saídas de cada agente |
| `data/settings.json` | chaves de API e modelos escolhidos (permissão 600 onde o sistema suporta) |
| `data/projects_migrated/` | projetos da primeira versão, já importados |
| `data/backups/` | cópias da skill antes de cada edição |

Projetos criados por versões anteriores são convertidos automaticamente para o formato de trilhas na inicialização. Projetos da primeira versão (pastas em `data/projects/`) também são importados e a pasta antiga é renomeada para `data/projects_migrated/`.

### Segurança das chaves

- Chaves só podem ser **gravadas** quando a página é aberta em `localhost` neste computador. Um acesso por outro endereço (por exemplo, uma prévia pública) recebe erro 403.
- As chaves nunca são enviadas de volta para a tela inteiras; a interface mostra só `••••1234`.
- Se preferir, as chaves também podem ficar num arquivo `.env` na raiz (veja `.env.example`). Chaves salvas pela interface têm prioridade sobre o `.env`.

### Configuração por variáveis (opcional)

- `ARQ_PROVIDER`: ordem dos provedores, por exemplo `groq,openrouter`. Se vazio, usa todos os provedores com chave.
- `ARQ_MODEL_<PROVEDOR>`: modelo de um provedor específico (a interface também grava isso na aba de chaves). Exemplo: `ARQ_MODEL_GROQ=openai/gpt-oss-20b`.
- `ARQ_MAX_TOKENS`: limite de tokens por resposta (padrão 16000). Use um valor menor no plano gratuito.
- `ARQ_API_KEY`, `ARQ_MODEL`, `ARQ_BASE_URL`: para `anthropic` e `openai`.

Testes: `python3 -m unittest discover -s tests -v` (usam um provedor falso; nenhuma chave real é necessária).

### Como funciona a execução por provedor

1. Ao criar ou executar um projeto, o servidor lista os provedores com chave válida. Sem nenhum, o projeto fica em modo manual (use o botão **Prompt** e cole as saídas).
2. Para cada provedor, cria-se uma trilha. Todas rodam **em paralelo**, cada uma com seu próprio modelo, sem misturar o contexto com as saídas das outras trilhas.
3. Dentro de uma trilha, os agentes ativos rodam em ordem, e cada um recebe as saídas aprovadas ou concluídas anteriores **dessa mesma trilha**.
4. Se um provedor falhar (por exemplo, 401), só a trilha dele para. As outras continuam.
5. Ao reiniciar o servidor, qualquer status "em execução" volta para "pendente".


---

## Provedores gratuitos (awesome-freellm-apis)

### Configuração pelo arquivo `.env` (alternativa)

O jeito mais simples agora é colar a chave na aba **Chaves de API** do gerenciador. Se preferir arquivos:

1. Copie `.env.example` para `.env` na raiz do projeto.
2. Cole sua chave na variável do provedor (ex.: `GROQ_API_KEY=...`).
3. Inicie o servidor: `python3 web/server.py --port 8000`.

O servidor lê o `.env` ao iniciar e detecta sozinho quais provedores têm chave. Não é preciso `export` nem `ARQ_PROVIDER`. Se quiser fixar a ordem, defina `ARQ_PROVIDER` no `.env`. O `.env` não vai para o Git.

Os provedores do catálogo [open-free-llm-api/awesome-freellm-apis](https://github.com/open-free-llm-api/awesome-freellm-apis) já vêm configurados em `web/free_providers.json` (gerado por `python3 web/build_providers.py <clone>`). Você só precisa criar sua própria chave no site do provedor e colocá-la na variável indicada. Nenhuma chave é incluída no repositório.

Para usar uma cadeia de provedores, em ordem de preferência (se um der erro ou limite 429, o próximo é tentado):

```bash
export ARQ_PROVIDER=groq,openrouter,mistral-ai
export GROQ_API_KEY=...
export OPENROUTER_API_KEY=...
export MISTRAL_API_KEY=...
python3 web/server.py --port 8000
```

Provedores sem chave são ignorados (o motivo aparece no terminal e no badge da tela). Para forçar um modelo com um único provedor, use `ARQ_MODEL=<id>`.

| Slug | Provedor | Variável da chave | Modelo padrão |
|---|---|---|---|
| `nvidia-nim` | NVIDIA NIM | `NVIDIA_API_KEY` | `moonshotai/kimi-k3.1-pro` |
| `modelscope` | ModelScope | `MODELSCOPE_API_KEY` | `deepseek-ai/DeepSeek-V4.1-Flash` |
| `openrouter` | OpenRouter | `OPENROUTER_API_KEY` | `nvidia/nemotron-3-ultra-550b-a55b:free` |
| `opencode` | OpenCode Zen | `OPENCODE_API_KEY` | `muse-ember-1.1-free` |
| `kilo-code` | Kilo Code | `KILO_API_KEY` | `dots-studio-dots-3-note-preview-free` |
| `google-gemini` | Google Gemini | `GEMINI_API_KEY` | `gemini-4-hydrogen` |
| `llm7-io` | LLM7.io | `LLM7_API_KEY` | `glm-5.3-flash` |
| `mistral-ai` | Mistral AI | `MISTRAL_API_KEY` | `codestral` |
| `groq` | Groq | `GROQ_API_KEY` | `openai/gpt-oss-20b` |
| `ovhcloud-ai-endpoints` | OVHcloud AI Endpoints | `OVHCLOUD_API_KEY` | `qwen3.8-27b` |
| `agnes-ai` | Agnes AI | `AGNES_API_KEY` | `agnes-3.0-flash` |
| `gonka-broker` | Gonka Broker | `GONKA_API_KEY` | `zai-org-glm-5-3-flash` |
| `z-ai-zhipu-ai` | Z AI (Zhipu AI) | `ZHIPU_API_KEY` | `glm-4.7` |
| `chutes-ai` | Chutes.ai | `CHUTES_API_KEY` | `deepseek-ai/DeepSeek-R1` |
| `glhf-chat` | Glhf.chat | `GLHF_API_KEY` | `meta-llama/Meta-Llama-3.1-70B-Instruct` |
| `grok-(xai)` | Grok (xAI) | `XAI_API_KEY` | `grok-2-mini` |
| `siliconflow` | SiliconFlow | `SILICONFLOW_API_KEY` | `—` |
| `ollama-cloud` | Ollama Cloud | `OLLAMA_API_KEY` | `deepseek-v4-pro:0813` |

Os modelos padrão vêm do catálogo e não foram testados ao vivo; se um deles não existir na sua conta, defina `ARQ_MODEL`. Para `anthropic` e `openai` continuam valendo `ARQ_API_KEY` (ou `ANTHROPIC_API_KEY` / `OPENAI_API_KEY`) e `ARQ_MODEL` obrigatório.

## Solução de problemas

- **`HTTP 403: error code: 1010`** — bloqueio do Cloudflare contra o cliente HTTP padrão do Python. Corrigido: as requisições agora enviam um User-Agent de navegador. Se continuar, atualize o código (`git pull`).
- **`falha de rede: ... TLS/SSL connection has been closed`** — a máquina não consegue alcançar o host do provedor (firewall, proxy ou rede restrita). Teste em outra rede ou verifique o acesso ao domínio do provedor.
- **Erro numa trilha** — a coluna daquele provedor mostra a mensagem. Você pode reexecutar a partir de um agente; as outras colunas não são afetadas.
- **`HTTP 503` / `Overloaded`** — o provedor está sobrecarregado (fila cheia). A chave foi aceita; é um problema temporário do servidor. O sistema tenta de novo com espera curta e depois usa o próximo provedor. No teste de conexão, isso aparece como aviso amarelo, não como chave inválida.
- **`HTTP 401`** — chave inválida ou revogada. Gere uma nova no site do provedor e atualize o `.env`.
- **`HTTP 429`** — limite de tokens por minuto (TPM) do plano gratuito. Se o provedor indicar um tempo de espera curto (até 2 minutos), o sistema espera e tenta de novo sozinho. Se o limite for diário ou a espera for longa, passa para o próximo provedor configurado. Para reduzir o consumo por chamada, defina `ARQ_MAX_TOKENS=4000` no `.env`. Mais provedores em `ARQ_PROVIDER` também ajudam.
