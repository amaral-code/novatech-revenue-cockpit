# Decisões de arquitetura

## 1. O cockpit consome releases, não treina modelos

**Contexto.** Cada modelo já tem repositório, protocolo, testes e uma release com o arquivo de entrega (fixadas na v1.0.0 e, desde 11/12/2026, na v1.1.0).

**Decisão.** O cockpit baixa o arquivo de uma versão fixa (`cockpit/contratos.py`), confere o hash SHA-256 e o formato, e só então usa. Trocar de versão é um PR que muda a versão e o hash, e passa pelos testes de contrato.

**Custo.** O dado não é ao vivo: vale a data da release, que o app mostra. **Ganho:** um modelo novo só chega à diretoria depois de passar pelo próprio projeto e pelo contrato daqui.

## 2. Streamlit, e não Dash

Streamlit tem login e navegação de várias páginas, testes de interface (`AppTest`) e deploy gratuito no Community Cloud. Dash daria mais controle de layout, mas pediria um servidor próprio e callbacks para cada filtro. Para 6 páginas de leitura, Streamlit sai com menos código.

## 3. Quem vê o quê é decidido na camada de dados

**Contexto.** Um filtro de tela pode ser trocado pela URL ou por um bug.

**Decisão.** Toda consulta passa por `aplicar_escopo(df, usuario)` antes de chegar à tela: a diretoria vê tudo, o gerente vê a sua região, o vendedor vê as suas contas e leads. Os filtros da barra lateral só **estreitam** o escopo, nunca o alargam. Os testes conferem os 15 vendedores e as 4 regiões.

## 4. Login próprio com bcrypt

**Contexto.** O login do Streamlit (`st.login`) precisa de um provedor OIDC configurado, como Google ou Microsoft. Para uma demonstração pública, isso obrigaria quem visita a ter conta num provedor liberado.

**Decisão.** Os usuários ficam nos secrets do app, com a senha em hash bcrypt. 5 erros seguidos bloqueiam o usuário por 15 minutos, contados no processo do servidor, e não na sessão, para que abrir outra aba não zere a contagem.

**Quando trocar.** Em produção de verdade, usar `st.login` com o provedor da empresa (SSO) e tirar as senhas do app.

## 5. Deploy no Streamlit Community Cloud; App Runner pronto e não aplicado

**Contexto.** O PDF pede AWS App Runner ou ECS. A conta AWS da série não tem cartão de crédito.

**Decisão.** O app publicado roda no Streamlit Community Cloud, que é de graça e sem cartão. Para a AWS ficam prontos:
- o `Dockerfile`, que o CI constrói, sobe e testa pelo healthcheck;
- o Terraform do App Runner em `infra/`, com um alarme de orçamento, validado no CI.

**Custo.** O Community Cloud hiberna o app sem uso, e a primeira abertura depois disso demora.
