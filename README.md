# novatech-revenue-cockpit

[![CI](https://github.com/amaral-code/novatech-revenue-cockpit/actions/workflows/ci.yml/badge.svg)](https://github.com/amaral-code/novatech-revenue-cockpit/actions/workflows/ci.yml)

**PT** · [EN](#english)

Cockpit de receita da NovaTech. Ele junta, numa tela, a previsão do trimestre, o pipeline, os leads quentes, os clientes em risco e o cross-sell, a partir das releases de 4 modelos do portfólio. Cada pessoa vê só o que é seu: a diretoria vê a empresa toda, o gerente vê a sua região e o vendedor vê a sua carteira. O protocolo foi escrito antes do código, e 7 falhas foram provocadas e medidas.

![Visão geral da diretoria](imagens/1-visao-geral.jpg)

## Problema

- Os 4 modelos já existem, cada um com o seu repositório e o seu CSV. Para responder "quanto vamos faturar e onde está o risco?", alguém abre 4 arquivos e cruza tudo na mão.
- Um painel que junta modelos herda os erros deles. Um arquivo trocado ou quebrado pode virar um número errado na frente da diretoria, sem aviso.
- O vendedor não pode ver a carteira do colega, e o gerente não pode ver outra região. Esconder com um filtro de tela não basta: o filtro pode ser trocado pela URL.

## Solução

| Peça | O que foi feito | Por quê ([decisões](docs/decisoes.md)) |
| --- | --- | --- |
| Fontes | as releases **v1.0.0** de [previsão](https://github.com/amaral-code/sales-forecasting) (16), [lead scoring](https://github.com/amaral-code/lead-scoring-ml) (14), [churn](https://github.com/amaral-code/churn-prediction) (15) e [cross-sell](https://github.com/amaral-code/cross-sell-recommender) (18), mais o pipeline e os donos do [gerador](https://github.com/amaral-code/novatech-data-generator), sem dado pessoal | o cockpit não treina modelo: só mostra o que passou pelo projeto de origem |
| Contratos | [`contratos.py`](cockpit/contratos.py): hash SHA-256 do arquivo da release, colunas e faixas de cada modelo | um arquivo que não bate não entra, e o painel avisa |
| Acesso | [`aplicar_escopo`](cockpit/dados.py) na camada de dados, antes de qualquer tela; o filtro da barra lateral e o `?vendedor=` da URL só estreitam | testado com os 15 vendedores e as 4 regiões |
| Login | senha só como hash bcrypt; 5 erros seguidos bloqueiam por 15 minutos, contados no processo, e não na aba | sem provedor de SSO na demonstração; em produção, `st.login` com o SSO da empresa |
| Limites | cada painel mostra a versão e a data do modelo, o que ele garante e o que não garante; um selo amarelo aparece depois de 45 dias | quem decide precisa saber quanto confiar no número |
| Registro | uma linha JSON por login e por página aberta, com o tempo em ms; sem senha e sem dado das tabelas | [runbook](docs/runbook.md) |
| Deploy | Streamlit Community Cloud; [Dockerfile](Dockerfile) sem root com healthcheck, testado no CI; [Terraform](infra/main.tf) do App Runner com alarme de orçamento, validado e **não aplicado** | a conta AWS da série não tem cartão |

## Resultado

### As 6 perguntas da diretoria, na primeira tela

Dados até 30/11/2026, o último dia do gerador:

| Pergunta | Resposta | De onde vem |
| --- | --- | --- |
| Quanto vamos faturar no trimestre? | **R$ 2,91 mi** de dez/2026 a fev/2027; intervalo de 80% de R$ 2,82 mi a R$ 3,08 mi | previsão (16) |
| Quanto há no pipeline, e quanto fecha? | **R$ 2,29 mi** em 94 oportunidades; **R$ 1,29 mi** pela taxa histórica de cada etapa | CRM e oportunidades fechadas |
| Quantos leads quentes estão parados? | **89** quentes, **21** abertos há mais de 60 dias | lead scoring (14) |
| Quanto de receita mensal está em risco? | **R$ 263 mil** de MRR em 64 clientes que a lista manda contatar | churn (15) |
| Quanto dá para vender a mais? | **R$ 457 mil por mês** se 385 clientes aceitarem as ofertas; 194 delas com regra confirmada | cross-sell (18) |
| Quem precisa de atenção? | Lunna Sampaio (Sul) e Benicio Sá (Centro-Oeste), com 3 leads quentes parados cada | tabela por vendedor |

A taxa histórica de cada etapa foi medida nas oportunidades fechadas que passaram por ela: Qualificação 39%, Descoberta 48%, Proposta 61% e Negociação 81%.

![Pipeline aberto e ponderado](imagens/2-pipeline.jpg)

### Requisitos do [protocolo](docs/protocolo.md)

| Requisito | Medido |
| --- | --- |
| Contrato com cada modelo | 4 de 4 arquivos passam; 1 byte trocado em qualquer um é recusado |
| Cada um vê só o que é seu | 15 vendedores e 4 regiões, nas 4 tabelas: **0 linhas** de outro dono; as 15 carteiras somam a empresa toda |
| O filtro não abre o que o papel fecha | outro vendedor no filtro ou na URL: **0 linhas** |
| Login | 5 erros bloqueiam até a senha certa; o bloqueio cai depois de 15 minutos |
| Rápido | pior p95 de **0,58 s** (meta 1,5 s), em 6 páginas x 2 papéis x 20 aberturas ([tempo.csv](relatorio/tempo.csv)) |

**65 testes** no CI, mais o experimento de falhas e o de tempo, cada um com uma barreira.

## Falhas provocadas

[`experimentos/falhas.py`](experimentos/falhas.py) estraga um arquivo por vez e abre as 6 páginas como diretoria ([falhas.csv](relatorio/falhas.csv)):

| Cenário | Exceções | Páginas com aviso | Números na visão geral |
| --- | --- | --- | --- |
| normal | 0 | 0 | 5 de 5 |
| previsão ausente | 0 | 2 | 4 |
| coluna do score renomeada | 0 | 2 | 4 |
| uma chance de churn alterada | 0 | 2 | 4 |
| cross-sell cortado no meio | 0 | 2 | 4 |
| os 4 ausentes | 0 | 5 | 1 (pipeline, que vem do CRM) |
| 60 dias sem release nova | 0 | 5 com selo amarelo | 5 de 5 |

**O experimento achou um erro.** Na primeira rodada, sem o arquivo do score, a visão geral mostrava **"Leads quentes: 0"** em vez de avisar. Um zero falso é pior do que um painel vazio. O commit [`eba08be`](https://github.com/amaral-code/novatech-revenue-cockpit/commit/eba08be) registra o achado; o seguinte troca o card por um aviso e acrescenta um teste.

## Limites

- **O dado não é ao vivo.** Vale a data de cada release, que o app mostra. O pipeline é um retrato do gerador em 30/11/2026.
- **A previsão é só da empresa toda.** O projeto 16 não prevê por região nem por vendedor, então o gerente e o vendedor veem o mesmo número da diretoria.
- **Os modelos herdam os seus próprios limites,** e cada painel diz qual é. A previsão ficou abaixo do real em 10 de 12 meses; o churn tem AUC de 0,685; nenhum modelo de cross-sell venceu a popularidade.
- **O bloqueio do login fica na memória do processo.** Com mais de uma instância, cada uma conta os seus erros; reiniciar o app zera a contagem.
- **No Streamlit Community Cloud o registro some quando o app reinicia,** e o app hiberna sem uso.
- **O tempo medido é o do servidor,** sem a rede e sem a renderização no navegador.
- **A imagem Docker tem 913 MB,** por causa do pandas, do plotly e do streamlit.

## Como rodar

```bash
pip install -r requirements-dev.txt
streamlit run app.py                 # usuários abaixo
pytest -q                            # 65 testes
python -m experimentos.falhas        # relatorio/falhas.csv
python -m experimentos.tempo         # relatorio/tempo.csv
python -m cockpit.contratos baixar   # baixa de novo as releases e confere o hash
docker build -t cockpit . && docker run -p 8501:8501 cockpit
```

Usuários de **demonstração**, com dados sintéticos:

| Usuário | Senha | Vê |
| --- | --- | --- |
| `diretoria` | `demo-diretoria` | a empresa toda |
| `gerente.norte` | `demo-gerente` | a região Norte: 5 vendedores e 30 oportunidades |
| `vendedor.lunna` | `demo-vendedor` | a carteira de Lunna Sampaio, no Sul |

O arquivo `config/usuarios_demo.toml` guarda só os hashes. Para usuários reais, veja o [runbook](docs/runbook.md).

---

## English

Revenue cockpit for NovaTech. It brings together, on one screen, the quarterly forecast, the pipeline, hot leads, at-risk customers and cross-sell, all from the pinned releases of 4 portfolio models. Each person sees only their own data: leadership sees the whole company, a manager sees their region, and a rep sees their book. The protocol was committed before the code, and 7 failures were provoked and measured.

### Problem

- The 4 models already exist, each with its own repository and CSV. Answering "how much will we bill, and where is the risk?" meant opening 4 files and joining them by hand.
- A dashboard built on models inherits their errors. A swapped or broken file can become a wrong number in front of leadership, with no warning.
- A rep must not see a colleague's book, and a manager must not see another region. A UI filter is not enough, because it can be changed through the URL.

### Solution

- **Sources.** The v1.0.0 releases of the forecasting (16), lead scoring (14), churn (15) and cross-sell (18) projects, plus the pipeline and owners from the data generator, without personal data.
- **Data contracts.** Each release file is checked against its SHA-256 hash, columns and value ranges. A file that fails is kept out, and its panel says why.
- **Row-level access, in the data layer.** Scope is applied before any screen. Sidebar filters and the `?vendedor=` URL parameter can only narrow it.
- **Login.** Passwords are stored only as bcrypt hashes. 5 failures in a row lock the user for 15 minutes, counted per server process rather than per tab.
- **Honest panels.** Every panel shows the model version and date, what it guarantees and what it does not, and a yellow badge after 45 days.
- **Observability.** One JSON line per login and per page view, with timing, and no passwords or table data.
- **Deploy.**
  - Streamlit Community Cloud.
  - A non-root Dockerfile with a healthcheck, tested in CI.
  - Terraform for App Runner with a budget alarm, validated but not applied, because the series' AWS account has no card.

### Results

Data as of 2026-11-30:

| Leadership question | Answer |
| --- | --- |
| Next-quarter revenue? | **R$ 2.91M**, 80% interval R$ 2.82M to R$ 3.08M |
| Open pipeline, and how much will close? | **R$ 2.29M** in 94 deals; **R$ 1.29M** at each stage's historical win rate |
| Stalled hot leads? | **89** hot leads, **21** open for more than 60 days |
| Monthly revenue at risk? | **R$ 263k** MRR across 64 customers flagged for contact |
| Upsell potential? | **R$ 457k/month** if 385 customers accept, 194 backed by a confirmed rule |
| Who needs attention? | two reps with 3 stalled hot leads each |

| Requirement | Measured |
| --- | --- |
| Contracts | 4 of 4 files pass, and a single changed byte is rejected |
| Access | 0 rows from another owner, across 15 reps, 4 regions and 4 tables |
| Filter and URL | another rep's id returns 0 rows |
| Speed | worst p95 of **0.58 s** (target 1.5 s) |

There are 65 tests in CI.

### Provoked failures

Seven scenarios were run: a missing file, a renamed column, an altered value, a truncated file, all four files missing, and a release 60 days old.

- **0 exceptions.** The affected panels show a warning, and the others keep working.
- **The first run found a bug.** Without the lead-score file, the overview showed "Hot leads: 0" instead of a warning. It was fixed and is now covered by a test (see commit `eba08be` and the one after it).

### Limits

- **Not live data:** each release has its own date, which the app shows.
- **Company-level forecast only.**
- **Each model's own limits apply,** and each panel states them.
- **Login lockout lives in process memory.**
- **On Streamlit Community Cloud, logs are lost on restart.**
- **Timing is measured server-side.**
- **The Docker image is 913 MB.**

### Run it

```bash
pip install -r requirements-dev.txt && streamlit run app.py
```

Demo users (synthetic data): `diretoria` / `demo-diretoria`, `gerente.norte` / `demo-gerente`, `vendedor.lunna` / `demo-vendedor`.
