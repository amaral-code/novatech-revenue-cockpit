# Protocolo do projeto 29

Escrito e commitado **antes** do código do app. Mudanças vão para **Desvios**, no fim.

## O que é

O cockpit não treina modelo. Ele junta, numa tela para a diretoria e numa tela por vendedor, o que 4 projetos já publicaram, sempre numa versão fixa:

| Painel | Projeto | Release | Arquivo |
| --- | --- | --- | --- |
| Previsão do trimestre | [sales-forecasting](https://github.com/amaral-code/sales-forecasting) (16) | v1.1.0 | `proximo_trimestre.csv` |
| Leads quentes | [lead-scoring-ml](https://github.com/amaral-code/lead-scoring-ml) (14) | v1.1.0 | `score_dos_leads.csv` |
| Clientes em risco | [churn-prediction](https://github.com/amaral-code/churn-prediction) (15) | v1.1.0 | `lista_de_retencao.csv` |
| Cross-sell | [cross-sell-recommender](https://github.com/amaral-code/cross-sell-recommender) (18) | v1.1.0 | `ofertas_por_cliente.csv` |

O pipeline e os donos de cada conta e de cada lead vêm do gerador (projeto 01), sem dado pessoal (`cockpit/crm.py`): 94 oportunidades abertas, 1.653 contas, 697 leads abertos e 15 vendedores.

## Requisitos e como cada um é verificado

| Requisito | Verificação |
| --- | --- |
| **Contrato com cada modelo:** colunas, tipos, faixas e hash do arquivo da release | um teste por arquivo; um arquivo que não bate não entra no app |
| **Cada um vê só o que é seu:** diretoria vê tudo, gerente vê a sua região, vendedor vê as suas contas e leads | o filtro é aplicado na camada de dados, antes de qualquer tela; teste com os 15 vendedores e as 4 regiões: nenhuma linha de outro dono |
| **O filtro da tela não abre o que o papel fecha** | um vendedor que escolhe outro vendedor no filtro, ou passa outro id na URL, recebe 0 linhas |
| **Login:** senha guardada só como hash bcrypt; 5 erros seguidos bloqueiam por 15 minutos | teste |
| **Falha de um modelo não derruba o cockpit** | arquivo ausente, coluna renomeada ou hash diferente: o painel daquele modelo mostra o aviso e os outros continuam |
| **Dado velho é avisado** | release com mais de 45 dias mostra um selo de "dados de dd/mm" em amarelo |
| **Cada painel diz o limite do seu modelo**, tirado do README do projeto | revisão |
| **Rápido para quem decide** | tempo de abrir cada página no AppTest: mediana e p95 em 20 aberturas; meta abaixo de 1,5 s |
| **Perguntas da diretoria respondidas na primeira tela** | as 6 abaixo, cada uma com um número na visão geral |

## As 6 perguntas da primeira tela

1. Quanto vamos faturar no trimestre, e com que margem de erro?
2. Quanto há no pipeline aberto, e quanto disso fecha pela taxa histórica?
3. Quantos leads quentes estão sem dono ou parados?
4. Quanto de receita mensal está em risco de cancelar?
5. Quanto dá para vender a mais para quem já é cliente?
6. Qual vendedor ou região precisa de atenção?

## Deploy

- **Streamlit Community Cloud,** a partir deste repositório, com os usuários de demonstração nos secrets do app. É de graça e não pede cartão.
- **Dockerfile** com healthcheck, construído e testado no CI.
- **Terraform para AWS App Runner,** validado no CI e **não aplicado**: a conta AWS da série não tem cartão.

## Desvios

1. **Pergunta 3, "leads sem dono".** Os 697 leads abertos têm dono no gerador, então "sem dono" daria sempre 0. O card mostrava os leads quentes e quantos estão **parados** há mais de 60 dias (21 de 89, com o lead scoring v1.0.0). Na v1.1.0 o score desconta o tempo aberto: são 20 Quentes, nenhum parado, e o card mostra os Quentes de todos os abertos.
2. **Falha "coluna renomeada" e "valor alterado".** No experimento, os dois são barrados pelo hash, antes de o app olhar as colunas. A checagem de colunas e de faixas é testada à parte, com o hash recalculado (`tests/test_contratos.py`), para provar que ela também segura o erro.
3. **Achado do experimento de falhas, corrigido.** Com o arquivo do score estragado, a visão geral mostrava **"Leads quentes: 0"** em vez de avisar. O commit `eba08be` registra o achado; o seguinte troca o card por um aviso e acrescenta um teste. Depois disso, nenhum dos 7 cenários mostra número falso.
4. **Usuários por variável de ambiente.** O protocolo previa só `st.secrets`. O Streamlit não lê secrets do ambiente, e no container eles chegam pelo Secrets Manager. Por isso o app aceita também `COCKPIT_USUARIOS`, no mesmo formato.
5. **O tempo medido é o do servidor.** O AppTest roda o script inteiro, mas não mede a rede nem a renderização no navegador. No uso real, a tela demora mais do que os 0,58 s do pior p95.
5. **Troca para a v1.1.0 dos 4 modelos.** A ordem de atenção usava "quentes parados" como 1ª chave, e ela ficou 0 para os 15 vendedores. Um teste xfail estrito registrou o achado (`c24ebc9`); a chave passou a ser os Quentes na fila (`1cc4a8c`).
