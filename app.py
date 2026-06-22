import streamlit as st
import firebase_admin
from firebase_admin import credentials, firestore
import json
from datetime import datetime, timedelta

# Inicialização do Firebase usando as Secrets do Streamlit Cloud
if not firebase_admin._apps:
    # Lê a string JSON que você colou no campo FIREBASE_JSON do seu Secrets
    firebase_json = st.secrets["FIREBASE_JSON"]
    cred_dict = json.loads(firebase_json)

    cred = credentials.Certificate(cred_dict)
    firebase_admin.initialize_app(cred)

db = firestore.client()

st.set_page_config(layout="wide")
st.title("GeoPlanner 2026 - Gestão Escolar")

# Carrega hierarquia do Firebase
dados = {}
for m in db.collection("municipios").stream():
    dados[m.id] = {}
    for e in db.collection("municipios").document(m.id).collection("escolas").stream():
        turmas_docs = [
            t.to_dict()
            for t in db.collection("municipios")
            .document(m.id)
            .collection("escolas")
            .document(e.id)
            .collection("turmas")
            .stream()
        ]
        dados[m.id][e.id] = turmas_docs

if dados:
    # Seleção de Município e Escola
    mun_p = st.selectbox("Município", list(dados.keys()))
    esc_p = st.selectbox("Escola", list(dados[mun_p].keys()))

    turmas_list = dados[mun_p][esc_p]

    # Filtro para garantir que apenas turmas com 'nome' apareçam
    turma_opcoes = {
        f"{t.get('nome', 'Sem nome')} - {t.get('disciplina', 'Sem disc.')}": t
        for t in turmas_list
        if t.get("nome")
    }

    sel = st.selectbox("Selecione a Turma", list(turma_opcoes.keys()))
    turma_sel = turma_opcoes[sel]

    # Normaliza a lista de dias (aceita lista ou string única)
    lista_dias = turma_sel.get("dia", [])
    lista_dias = lista_dias if isinstance(lista_dias, list) else [lista_dias]

    disciplina_atual = turma_sel.get("disciplina", "Sem disc.")
    st.write(
        f"### Planejando: {turma_sel.get('nome')} | Disciplina: {disciplina_atual}"
    )

    # Identifica turmas irmãs (mesma disciplina)
    grupo_irmas = [
        t.get("nome")
        for t in turmas_list
        if t.get("disciplina") == disciplina_atual and t.get("nome")
    ]

    # Mapeamento para o calendário
    dias_map = {
        "Segunda-feira": 0,
        "Terça-feira": 1,
        "Quarta-feira": 2,
        "Quinta-feira": 3,
        "Sexta-feira": 4,
    }
    indices_aula = [dias_map.get(d) for d in lista_dias if d in dias_map]

    # Calendário de julho
    hoje = datetime(2026, 7, 1)
    for i in range(31):
        data = hoje + timedelta(days=i)
        if data.weekday() in indices_aula:
            doc_id = f"{turma_sel.get('nome')}_{data.strftime('%Y-%m-%d')}"
            doc_ref = db.collection("planejamento").document(doc_id).get()
            conteudo_salvo = (
                doc_ref.to_dict().get("conteudo", "") if doc_ref.exists else ""
            )

            with st.expander(f"Aula - {data.strftime('%d/%m/%Y')}"):
                conteudo = st.text_area(
                    "Conteúdo BNCC:", value=conteudo_salvo, key=f"txt_{doc_id}"
                )

                col1, col2 = st.columns([1, 2])
                with col1:
                    if st.button(
                        f"Salvar {data.strftime('%d/%m')}", key=f"btn_s_{doc_id}"
                    ):
                        db.collection("planejamento").document(doc_id).set(
                            {"turma": turma_sel.get("nome"), "conteudo": conteudo}
                        )
                        st.success("✅ Salvo!")
                with col2:
                    if grupo_irmas:
                        if st.button(
                            f"🚀 Replicar para: {', '.join(grupo_irmas)}",
                            key=f"btn_r_{doc_id}",
                        ):
                            for t_nome in grupo_irmas:
                                db.collection("planejamento").document(
                                    f"{t_nome}_{data.strftime('%Y-%m-%d')}"
                                ).set({"turma": t_nome, "conteudo": conteudo})
                            st.warning(f"✅ Replicado para: {', '.join(grupo_irmas)}")
