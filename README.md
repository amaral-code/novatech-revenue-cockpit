# Cockpit de receita · NovaTech

[![CI](https://github.com/amaral-code/novatech-revenue-cockpit/actions/workflows/ci.yml/badge.svg)](https://github.com/amaral-code/novatech-revenue-cockpit/actions/workflows/ci.yml) [![Release](https://img.shields.io/github/v/release/amaral-code/novatech-revenue-cockpit)](https://github.com/amaral-code/novatech-revenue-cockpit/releases)

[English](README.en.md)

Cockpit de receita da NovaTech. Ele junta, numa tela, a previsão do trimestre, o pipeline, os leads quentes, os clientes em risco e o cross-sell, a partir das releases de 4 modelos do portfólio. Cada pessoa vê só o que é seu: a diretoria vê a empresa toda, o gerente vê a sua região e o vendedor vê a sua carteira. O protocolo foi escrito antes do código, e 7 falhas foram provocadas e medidas. É o projeto 29 da série: o lugar onde os modelos dos projetos 14, 15, 16 e 18 chegam a quem decide.

![Visão geral da diretoria](imagens/1-visao-geral.jpg)

*Captura feita com os modelos na v1.0.0; os números atuais estão em Resultado.*

## Como explicar em 1 minuto

1. **Problema:** a diretoria pergunta "quanto vamos faturar e onde está o risco?", e a resposta está espalhada em 4 modelos, cada um com o seu CSV. Um painel que junta modelos herda os erros deles, sem aviso.
2. **Decisão:** o cockpit não treina nada; ele fixa a versão de cada modelo com o hash do arquivo, mostra o limite de cada um, e decide quem vê o quê na camada de dados, antes de qualquer tela. Alternativas em [docs/decisoes.md](docs/decisoes.md).
3. **Engenharia:** contratos SHA-256 com colunas e faixas; escopo testado com os 15 vendedores e as 4 regiões; login bcrypt com bloqueio; Docker sem root com healthcheck; Terraform do App Runner validado; 66 testes e duas barreiras no CI (falhas e tempo).
4. **Prova:** 0 linhas de outro dono, em 4 tabelas; 7 falhas provocadas, 0 exceções; pior p95 de 0,58 s, com meta de 1,5 s.
5. **O que deu errado:** sem o arquivo do score, o card mostrava "Leads quentes: 0", um zero falso. Depois, ao subir os modelos para a v1.1.0, a ordem "quem precisa de atenção" perdeu a 1ª chave: nenhum Quente fica mais parado, e a coluna era 0 para os 15 vendedores.

## Onde ele entra

```mermaid
flowchart LR
    G["01 gerador<br/>CRM e donos"] --> C["29 cockpit"]
    P16["16 previsão v1.1.0"] --> C
    P14["14 lead scoring v1.1.0"] --> C
    P15["15 churn v1.1.0"] --> C
    P18["18 cross-sell v1.1.0"] --> C
    C --> D["diretoria"]
    C --> R["gerente da região"]
    C --> V["vendedor"]
```

## O que rodou e onde

| Peça | Ferramenta | Onde roda | Por quê |
| --- | --- | --- | --- |
| App | Streamlit, pandas e plotly | Streamlit Community Cloud e local | grátis, sem cartão |
| Contratos | SHA-256, colunas e faixas | no carregamento | arquivo trocado não vira número |
| Acesso | `aplicar_escopo` na camada de dados | antes de toda tela | o filtro da URL só estreita |
| Login | bcrypt, bloqueio de 15 min | no processo | sem SSO na demonstração |
| Container | Docker sem root, healthcheck | CI | pronto para a AWS |
| Infra | Terraform do App Runner com alarme de orçamento | validado no CI, **não aplicado** | a conta AWS da série não tem cartão |
| Testes | pytest e AppTest do Streamlit | GitHub Actions | as 6 páginas para os 3 papéis |

## Problema

- Os 4 modelos já existem, cada um com o seu repositório e o seu CSV. Para responder "quanto vamos faturar e onde está o risco?", alguém abre 4 arquivos e cruza tudo na mão.
- Um painel que junta modelos herda os erros deles. Um arquivo trocado ou quebrado pode virar um número errado na frente da diretoria, sem aviso.
- O vendedor não pode ver a carteira do colega, e o gerente não pode ver outra região. Esconder com um filtro de tela não basta: o filtro pode ser trocado pela URL.

## Solução

| Peça | O que foi feito | Por quê ([decisões](docs/decisoes.md)) |
| --- | --- | --- |
| Fontes | as releases **v1.1.0** de [previsão](https://github.com/amaral-code/sales-forecasting) (16), [lead scoring](https://github.com/amaral-code/lead-scoring-ml) (14), [churn](https://github.com/amaral-code/churn-prediction) (15) e [cross-sell](https://github.com/amaral-code/cross-sell-recommender) (18), mais o pipeline e os donos do [gerador](https://github.com/amaral-code/novatech-data-generator), sem dado pessoal | o cockpit não treina modelo: só mostra o que passou pelo projeto de origem |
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
| Quanto vamos faturar no trimestre? | **R$ 2,91 mi** de dez/2026 a fev/2027; intervalo de 80% de R$ 2,80 mi a R$ 3,13 mi | previsão (16) |
| Quanto há no pipeline, e quanto fecha? | **R$ 2,29 mi** em 94 oportunidades; **R$ 1,29 mi** pela taxa histórica de cada etapa | CRM e oportunidades fechadas |
| Quantos leads quentes há na fila? | **20** quentes de 697 abertos; o score já desconta o tempo parado | lead scoring (14) |
| Quanto de receita mensal está em risco? | **R$ 539 mil** de MRR em 165 clientes que a lista manda contatar | churn (15) |
| Quanto dá para vender a mais? | **R$ 510 mil por mês** se 385 clientes aceitarem as ofertas; 121 delas com regra confirmada | cross-sell (18) |
| Quem precisa de atenção? | José Campos (Centro-Oeste), com 3 leads quentes na fila e o menor pipeline ponderado entre os que têm 3 | tabela por vendedor |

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

**66 testes** no CI, mais o experimento de falhas e o de tempo, cada um com uma barreira.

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

### Subir os modelos para a v1.1.0

Os 4 projetos de origem publicaram consertos medidos. A troca seguiu o [runbook](docs/runbook.md): tag, hash, data, resultado e limite de cada fonte.

| Card | v1.0.0 | v1.1.0 | Por quê |
| --- | --- | --- | --- |
| Leads quentes | 89, 21 parados | 20, 0 parados | o score é a chance de hoje, e não a da entrada |
| MRR em risco | R$ 263 mil em 64 | R$ 539 mil em 165 | o cliente salvo fica 28 meses, e não 12 |
| Cross-sell com regra | 194 | 121 | as regras só no sentido em que valem |

**Achado da troca.** A tabela "quem precisa de atenção" ordenava primeiro por "quentes parados", que passou a ser 0 para os 15 vendedores. Um teste xfail estrito registrou o achado ([`c24ebc9`](https://github.com/amaral-code/novatech-revenue-cockpit/commit/c24ebc9)); o commit seguinte troca a chave pelos Quentes na fila.

## Falhas e achados

| O que aconteceu | Como apareceu | O que mudou |
| --- | --- | --- |
| Sem o score, "Leads quentes: 0" | experimento de falhas | o card vira aviso; teste novo |
| Coluna renomeada e valor alterado barrados pelo hash, antes das colunas | experimento de falhas | as regras de coluna e faixa testadas à parte, com hash recalculado |
| A 1ª chave da ordem de atenção ficou 0 para todos | troca para a v1.1.0; teste xfail | a ordem passa a ser os Quentes na fila |
| "Leads sem dono" daria sempre 0 | o gerador dá dono a todo lead | a pergunta 3 virou leads quentes |

## Limites

- **O dado não é ao vivo.** Vale a data de cada release, que o app mostra. O pipeline é um retrato do gerador em 30/11/2026.
- **A previsão é só da empresa toda.** O projeto 16 não prevê por região nem por vendedor, então o gerente e o vendedor veem o mesmo número da diretoria.
- **Os modelos herdam os seus próprios limites,** e cada painel diz qual é. A previsão ficou abaixo do real em 10 de 12 meses; o churn tem AUC de 0,685 e supõe que o contato segura 20%; no teste real, o cross-sell não se separou da popularidade.
- **O bloqueio do login fica na memória do processo.** Com mais de uma instância, cada uma conta os seus erros; reiniciar o app zera a contagem.
- **No Streamlit Community Cloud o registro some quando o app reinicia,** e o app hiberna sem uso.
- **O tempo medido é o do servidor,** sem a rede e sem a renderização no navegador.
- **A imagem Docker tem 913 MB,** por causa do pandas, do plotly e do streamlit.

## Como rodar

```bash
pip install -r requirements-dev.txt
streamlit run app.py                 # usuários abaixo
pytest -q                            # 66 testes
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

## CI/CD

| Workflow | Quando | O que faz |
| --- | --- | --- |
| ci | push e pull request | ruff, 66 testes, falhas provocadas sem exceção, p95 abaixo de 1,5 s, container até o healthcheck e Terraform validado |
| release | tag `v*` | refaz testes, falhas e tempo, e publica app, infra, relatórios, contratos e docs |
| Dependabot | todo mês | actions, pip, Docker e Terraform |

## Licença

MIT
