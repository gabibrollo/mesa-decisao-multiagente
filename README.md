# Mesa de decisão multiagente

App que analisa uma decisão de negócio com quatro agentes de IA:

| Agente | Papel |
|---|---|
| Defensor | Oportunidades e melhor caso |
| Cético | Riscos e pior caso |
| Financeiro | Viabilidade e condições para dar certo |
| Síntese | Consolida as três análises em um parecer |

Os três primeiros rodam em paralelo e não veem as respostas uns dos outros. A síntese recomenda
prosseguir, ajustar ou não, com as 3 razões mais fortes e as condições críticas. Cada item cita os
pontos de origem (D1, C2, F3...).

## Como testar com a sua decisão

1. Abra o app e descreva a decisão em até 2.000 caracteres: o que está sendo decidido, a situação
   atual, preços, custos, volumes e o objetivo.
2. Clique em **Analisar**. Costuma levar cerca de 1 minuto.
3. Veja a mesa, a tabela de pontos e, se quiser, baixe o resultado em HTML ou JSON.

Para só ver funcionando, clique em **Carregar exemplo** e depois em **Analisar**.

## Rodar no seu computador

```
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Copie `.env.example` para `.env` e preencha `ANTHROPIC_API_KEY`. No Streamlit Community Cloud, defina
`ANTHROPIC_API_KEY` em *Settings > Secrets*. A chave nunca vai para o repositório.

`mesa.py` também roda sozinho com o exemplo e gera uma imagem em `evidencias/`. Para isso, instale
também o Playwright: `pip install playwright` e `playwright install chromium`.

## Limites

- O app faz até 3 análises por dia, somando todos os usuários (`LIMITE_DIARIO` em
  `streamlit_app.py`). Análises que falham também contam, e a contagem zera se o app reiniciar. Por
  isso, defina também um limite de gasto no Console da Anthropic.
- É uma análise de IA, a validar. Ela pode errar contas, e duas execuções podem divergir.
- Os quatro agentes usam o mesmo modelo (Claude Haiku): há diversidade de foco, não de conhecimento.
- A citação mostra a origem de cada item, mas não garante que o texto seja fiel ao ponto citado.
- Não há busca na web: a IA só conhece o que você escrever.

## Dados

O exemplo é fictício. O texto digitado é enviado à API da Anthropic, então não cole dados
confidenciais ou pessoais. O app não grava as análises em disco.
