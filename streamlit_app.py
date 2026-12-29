"""App ao vivo da mesa de decisão: roda os quatro agentes com a decisão de quem usa.

A chave vem de st.secrets (ou do .env, no computador local).
"""

import json
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import anthropic
import pandas as pd
import streamlit as st
from dotenv import dotenv_values

import mesa

PASTA = Path(__file__).resolve().parent
MIN_CARACTERES = 40
MAX_CARACTERES = 2000  # entrada curta mantém baixo o custo de cada execução
LIMITE_DIARIO = 3  # análises por dia, somando todos os usuários
BRASILIA = timezone(timedelta(hours=-3))


def chave_da_api():
    """st.secrets primeiro; sem ele, o .env local."""
    try:
        chave = st.secrets["ANTHROPIC_API_KEY"]
    except (KeyError, FileNotFoundError):
        chave = dotenv_values(PASTA / ".env").get("ANTHROPIC_API_KEY")
    return (chave or "").strip()


@st.cache_resource
def contador():
    """Compartilhado por todas as sessões; zera se o app reiniciar."""
    return {"dia": None, "usos": 0, "trava": threading.Lock()}


def reservar_analise():
    """Conta mais uma análise hoje. Devolve False se o limite já foi atingido."""
    uso, hoje = contador(), datetime.now(BRASILIA).date()
    with uso["trava"]:
        if uso["dia"] != hoje:
            uso["dia"], uso["usos"] = hoje, 0
        if uso["usos"] >= LIMITE_DIARIO:
            return False
        uso["usos"] += 1
        return True


def carregar_exemplo():
    st.session_state["decisao"] = mesa.EXEMPLO.strip()


def rodar(decisao):
    """Roda a mesa real com o texto do usuário. Devolve o resultado ou None."""
    chave = chave_da_api()
    if not chave:
        st.error("App sem chave da API: ANTHROPIC_API_KEY não foi configurada.")
        return None
    # Conta antes de chamar a API: uma análise que falha no meio também pode ter custo.
    if not reservar_analise():
        st.error(f"O app atingiu o limite de {LIMITE_DIARIO} análises de hoje. Volte amanhã.")
        return None
    with st.status("A mesa está analisando. Costuma levar cerca de 1 minuto.", expanded=True) as andamento:
        try:
            cliente = anthropic.Anthropic(api_key=chave)
            analises, parecer = mesa.deliberar(cliente, decisao, informar=st.text)
            andamento.update(label="Análise pronta", state="complete", expanded=False)
            return {"decisao": decisao, "analises": analises, "parecer": parecer}
        except anthropic.AuthenticationError:
            erro = "A API recusou a chave do app. Avise quem administra a página."
        except anthropic.RateLimitError:
            erro = "Muitas análises ao mesmo tempo. Tente de novo em um minuto."
        except anthropic.APIStatusError as x:
            print(f"Erro da API: {x.status_code} {x.message}", flush=True)  # detalhe só no log
            erro = "A API não aceitou o pedido; pode ser falta de saldo ou limite de uso. Tente mais tarde."
        except anthropic.APIConnectionError:
            erro = "Sem conexão com a API. Tente de novo."
        except RuntimeError as x:
            print(f"Resposta incompleta: {x}", flush=True)
            erro = "A IA não concluiu a análise. Tente de novo ou reescreva a decisão."
        andamento.update(label="A análise não terminou", state="error")
    st.error(erro)
    return None


def tabela_pontos(analises, parecer):
    """Todos os pontos dos agentes e onde cada um aparece na síntese."""
    usos = [(f"Razão {n}", i) for n, i in enumerate(parecer["razoes"], 1)]
    usos += [(f"Condição {n}", i) for n, i in enumerate(parecer["condicoes"], 1)]
    problemas = {}
    for i in parecer["inconsistencias"]:
        problemas.setdefault(i["ponto"], []).append(i["problema"])
    return pd.DataFrame([
        {
            "ID": p["id"],
            "Agente": a["nome"],
            "Ponto": p["titulo"],
            "Detalhe": p["detalhe"],
            "Usado na síntese": ", ".join(onde for onde, i in usos if p["id"] in i["fontes"]),
            "Inconsistência apontada": " ".join(problemas.get(p["id"], [])),
        }
        for a in analises
        for p in a["pontos"]
    ])


def para_json(r):
    """Só o conteúdo da análise, sem prompts nem dados de uso."""
    p = r["parecer"]
    return json.dumps(
        {
            "decisao": r["decisao"],
            "analises": [
                {c: a[c] for c in ("nome", "pontos", "veredito", "justificativa")} for a in r["analises"]
            ],
            "sintese": {
                c: p[c] for c in ("recomendacao", "resumo", "razoes", "condicoes", "inconsistencias")
            },
        },
        ensure_ascii=False,
        indent=2,
    )


def mostrar(r):
    pagina = mesa.montar_html(r["decisao"], r["analises"], r["parecer"])
    aba_mesa, aba_tabela = st.tabs(["Mesa de decisão", "Tabela de pontos"])
    with aba_mesa:
        st.iframe(pagina, height="content", alt="As três análises lado a lado e a síntese")
    with aba_tabela:
        st.caption("Cada ponto dos agentes e onde a síntese o usou.")
        st.dataframe(tabela_pontos(r["analises"], r["parecer"]), hide_index=True, row_height=110)
    coluna_html, coluna_json, _ = st.columns([1, 1, 3])
    coluna_html.download_button("Baixar página (HTML)", pagina, "mesa.html", "text/html", on_click="ignore")
    coluna_json.download_button(
        "Baixar dados (JSON)", para_json(r), "mesa.json", "application/json", on_click="ignore"
    )


st.set_page_config(page_title="Mesa de decisão multiagente", layout="wide")
st.title("Mesa de decisão multiagente")
st.write(
    "Descreva uma decisão de negócio. Três agentes de IA a analisam em papéis diferentes "
    "e um quarto consolida tudo em um parecer."
)

with st.expander("Como funciona"):
    st.markdown(f"""
**Método**
1. **Defensor**, **Cético** e **Financeiro** analisam a decisão em paralelo. Cada um é uma chamada separada, com seu próprio papel, e não vê a resposta dos outros.
2. A **Síntese** recebe as três análises, aponta contas erradas ou contradições e dá a recomendação: prosseguir, ajustar ou não.
3. Cada razão e condição cita os pontos de origem (D1, C2, F3...). O formato só aceita pontos que existem.

**Limites**
- O app faz até {LIMITE_DIARIO} análises por dia, somando todos os usuários.
- É uma análise de IA, a validar. Ela pode errar contas, e duas execuções podem divergir.
- Os quatro agentes usam o mesmo modelo ({mesa.MODELO}): há diversidade de foco, não de conhecimento.
- A citação mostra de onde veio cada item, mas não garante que o texto seja fiel ao ponto.
- As inconsistências apontadas também podem estar erradas. Trate-as como pontos a verificar.
- Não há busca na web: a IA só conhece o que você escrever. Quanto mais números, melhor a análise financeira.

**Dados**
- O exemplo é fictício.
- O texto digitado é enviado à API da Anthropic. Não cole dados confidenciais ou pessoais.
- O app não grava a análise em disco; ela some ao fechar a página.
""")

st.button("Carregar exemplo", on_click=carregar_exemplo)
decisao = st.text_area(
    "Decisão a analisar",
    key="decisao",
    height=190,
    max_chars=MAX_CARACTERES,
    placeholder="O que está sendo decidido, a situação atual, preços, custos, volumes e o objetivo.",
).strip()

if st.button("Analisar", type="primary"):
    if len(decisao) < MIN_CARACTERES:
        st.warning(f"Descreva a decisão com pelo menos {MIN_CARACTERES} caracteres ou carregue o exemplo.")
    else:
        novo = rodar(decisao)
        if novo:
            st.session_state["resultado"] = novo

resultado = st.session_state.get("resultado")
if resultado:
    if resultado["decisao"] != decisao:
        st.info("O resultado abaixo é da última análise. O texto mudou: clique em Analisar para atualizar.")
    mostrar(resultado)
