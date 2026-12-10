# Runbook

## Painel mostra "Painel indisponível"

O arquivo daquele modelo não passou no contrato. Os outros painéis continuam funcionando.

1. O motivo está no próprio aviso: arquivo não encontrado, hash diferente, coluna faltando ou valor fora da faixa.
2. Baixe de novo as releases fixadas e confira o hash: `python -m cockpit.contratos baixar`.
3. Se o hash continuar diferente, a release foi trocada no repositório de origem. **Não atualize o hash no escuro:** abra a release, veja o que mudou e siga "Trocar a versão de um modelo".

## Selo amarelo "Dados de dd/mm, há N dias"

A release tem mais de 45 dias. O cockpit continua mostrando os números, mas eles envelheceram. Peça ao dono do modelo uma release nova, ou retreine o modelo no projeto de origem.

## Trocar a versão de um modelo

1. No projeto de origem, publique a release nova (por exemplo `v1.1.0`) com o mesmo arquivo de entrega.
2. Em `cockpit/contratos.py`, mude `tag`, `sha256`, `publicado`, `resultado` e `limite` da fonte. Calcule o hash com `sha256sum arquivo.csv`.
3. Rode `python -m cockpit.contratos baixar` e `pytest`.
4. Abra um PR. O CI roda os contratos, as falhas provocadas e o tempo de abertura.

## Criar ou remover um usuário

Gere o hash sem deixar a senha no histórico do terminal:

```bash
python -c "import getpass; from cockpit.auth import hash_de; print(hash_de(getpass.getpass()))"
```

Inclua o usuário nos secrets do app (Streamlit Cloud: *Settings → Secrets*; container: variável `COCKPIT_USUARIOS`):

```toml
[usuarios."ana.souza"]
nome = "Ana Souza"
papel = "gerente"        # diretoria, gerente ou vendedor
regiao = "Sul"           # gerente e vendedor
rep_id = "REP-000004"    # só vendedor
senha_hash = "$2b$12$..."
```

Para remover, apague o bloco. A sessão aberta dura até a pessoa sair ou fechar a aba.

## Usuário bloqueado

5 senhas erradas seguidas bloqueiam por 15 minutos. Espere o prazo ou reinicie o app (*Reboot* no Streamlit Cloud): a contagem fica na memória do processo. Muitos bloqueios do mesmo usuário em pouco tempo são tentativa de adivinhar a senha; troque a senha dele.

## Ler o registro de eventos

Cada login (com resultado) e cada página aberta (com o tempo em ms) viram uma linha em `logs/eventos.jsonl`. Nenhuma senha e nenhum dado das tabelas vão para o registro.

```bash
# logins recusados por usuário
jq -r 'select(.evento=="login" and .resultado!="ok") | .usuario' logs/eventos.jsonl | sort | uniq -c
# páginas mais lentas
jq -r 'select(.evento=="pagina") | [.ms, .pagina] | @tsv' logs/eventos.jsonl | sort -rn | head
```

No Streamlit Community Cloud o disco não é permanente: o registro some quando o app reinicia. Para guardar, use o container (App Runner manda a saída para o CloudWatch).

## Deploy no Streamlit Community Cloud

1. Entre em [share.streamlit.io](https://share.streamlit.io) com a conta do GitHub.
2. *Create app → Deploy a public app from GitHub*: repositório `amaral-code/novatech-revenue-cockpit`, branch `main`, arquivo `app.py`, Python 3.11.
3. Sem secrets, o app usa os usuários de demonstração de `config/usuarios_demo.toml`. Para usuários reais, cole o bloco `[usuarios.*]` em *Advanced settings → Secrets*.
4. Depois de hibernar por falta de uso, a primeira abertura demora; é o comportamento do plano gratuito.

## Deploy na AWS (App Runner)

Não aplicado nesta série. Para aplicar, numa conta com cartão:

```bash
cd infra
terraform init
terraform apply -var versao_da_imagem=<tag> -var arn_dos_usuarios=<arn> -var email_do_alerta=<email>
# envie a imagem para o ECR que o apply criou, e então:
terraform destroy   # ao terminar: 1 instância ligada custa perto de 50 dólares por mês
```
