import streamlit as st
from google import genai
from google.genai import types
from tools.acciones_admin import preparar_llamado_atencion, consultar_resumen_modulos

st.set_page_config(page_title="Asistente Administrativo", page_icon="🤖", layout="wide")
st.title("🤖 Asistente Administrativo")
st.caption("Pídeme preparar borradores, consultar módulos o resumir tareas de tus apps.")

if "GEMINI_API_KEY" not in st.secrets:
    st.error("Falta configurar `GEMINI_API_KEY` en `.streamlit/secrets.toml` o en Streamlit Secrets.")
    st.stop()

# Guardar el cliente y el chat juntos en session_state para que no se cierre la conexión
if "genai_client" not in st.session_state:
    st.session_state.genai_client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

if "chat_session" not in st.session_state:
    config = types.GenerateContentConfig(
        system_instruction=(
            "Eres un asistente administrativo para un instructor. "
            "Ayuda a redactar borradores (como llamados de atención o reportes) y a consultar el estado "
            "de los módulos administrativos usando las herramientas disponibles. "
            "Responde en español, de forma clara y concisa, y nunca des por aprobados trámites oficiales "
            "sin revisión humana."
        ),
        tools=[preparar_llamado_atencion, consultar_resumen_modulos],
        temperature=0.3,
    )
    st.session_state.chat_session = st.session_state.genai_client.chats.create(
        model="gemini-2.5-flash",
        config=config,
    )

if "mensajes" not in st.session_state:
    st.session_state.mensajes = [
        {
            "role": "assistant",
            "content": "Hola. ¿Qué tarea quieres adelantar hoy? Por ejemplo: *'Prepara un borrador de llamado de atención para Ana Gómez de la ficha 3380734 por 3 inasistencias injustificadas'*."
        }
    ]

for msg in st.session_state.mensajes:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Escribe una orden o consulta..."):
    st.session_state.mensajes.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Procesando..."):
            try:
                respuesta = st.session_state.chat_session.send_message(prompt)
                texto_respuesta = respuesta.text or "Listo, tarea ejecutada."
            except Exception as e:
                texto_respuesta = f"Ocurrió un error al procesar la solicitud: {e}"

            st.markdown(texto_respuesta)
            st.session_state.mensajes.append({"role": "assistant", "content": texto_respuesta})
