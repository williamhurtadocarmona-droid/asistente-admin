import re
import streamlit as st
from google import genai
from google.genai import types
from tools.acciones_admin import preparar_llamado_atencion, consultar_resumen_modulos
from tools.llamados_sena import cargar_reporte_sofia, generar_docx_llamado
from tools.reglamento_sena import consultar_reglamento_aprendiz

st.set_page_config(page_title="Asistente Administrativo", page_icon="🤖", layout="wide")
st.title("🤖 Asistente Administrativo")
st.caption("Pídeme preparar borradores, consultar el Acuerdo 0009 de 2024 o generar llamados .docx desde Sofia Plus.")


def _limpiar_markdown(texto: str) -> str:
    """Elimina marcas básicas de Markdown para dejar texto plano limpio."""
    if not texto:
        return ""
    limpio = re.sub(r"^\s{0,3}#{1,6}\s*", "", texto, flags=re.MULTILINE)
    limpio = limpio.replace("**", "").replace("__", "").replace("`", "")
    limpio = re.sub(r"^\s*[-*•]\s+", "", limpio, flags=re.MULTILINE)
    limpio = re.sub(r"\n{3,}", "\n\n", limpio).strip()
    return limpio


def _extraer_hechos_para_docx(texto_respuesta: str) -> str:
    """
    Extrae el bloque marcado entre [HECHOS_DOCX] y [/HECHOS_DOCX] si existe;
    si no, limpia el texto para evitar markdown.
    """
    if not texto_respuesta:
        return ""
    match = re.search(r"\[HECHOS_DOCX\]\s*(.*?)\s*\[/HECHOS_DOCX\]", texto_respuesta, flags=re.DOTALL)
    bloque = match.group(1) if match else texto_respuesta
    return _limpiar_markdown(bloque)


if "GEMINI_API_KEY" not in st.secrets:
    st.error("Falta configurar `GEMINI_API_KEY` en `.streamlit/secrets.toml` o en Streamlit Secrets.")
    st.stop()

with st.sidebar:
    st.header("📄 Datos para Llamados SENA")
    nombre_instructor = st.text_input("Nombre del Instructor", placeholder="Ej: William Hurtado")
    area_formacion = st.text_input("Área de Formación", value="Área Metalmecánica")
    tipo_llamado = st.selectbox(
        "Tipo de Llamado",
        ["Primer Llamado de Atención Académico", "Segundo Llamado de Atención Académico/Disciplinario"],
    )
    fecha_primer_llamado = ""
    if "Segundo" in tipo_llamado:
        fecha_primer_llamado = st.text_input("Fecha 1er Llamado", value="DD/MM/AAAA")

    excel_sofia = st.file_uploader("Reporte Excel Sofia Plus (.xlsx / .xls)", type=["xlsx", "xls"])

    reporte_data = None
    aprendiz_elegido = None
    if excel_sofia is not None:
        try:
            reporte_data = cargar_reporte_sofia(excel_sofia.getvalue())
            st.success(f"Ficha {reporte_data['ficha']} cargada")
            nombres = [a["nombre"] for a in reporte_data["aprendices"]]
            if nombres:
                aprendiz_elegido = st.selectbox("Aprendiz", nombres)
        except Exception as e:
            st.error(f"Error al leer el Excel: {e}")

contexto_sena = ""
if reporte_data and aprendiz_elegido:
    datos_ap = next((a for a in reporte_data["aprendices"] if a["nombre"] == aprendiz_elegido), {})
    contexto_sena = (
        f"\nContexto actual cargado: Instructor='{nombre_instructor or 'No indicado'}', "
        f"Área='{area_formacion}', Tipo='{tipo_llamado}', "
        f"Ficha='{reporte_data['ficha']}', Programa='{reporte_data['programa']}', "
        f"Aprendiz='{aprendiz_elegido}' ({datos_ap.get('tipo_doc', 'C.C.')} {datos_ap.get('cedula', '')})."
    )

if "genai_client" not in st.session_state:
    st.session_state.genai_client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

if "chat_session" not in st.session_state:
    config = types.GenerateContentConfig(
        system_instruction=(
            "Eres un asistente administrativo para un instructor SENA. "
            "Ayuda a redactar borradores de llamados de atención, consultar el estado de módulos "
            "administrativos y orientar situaciones de cualquier tipo en ambientes de formación "
            "(como ruido o música alta en el taller, convivencia, incumplimientos, asistencia, "
            "uso de equipos o conductas en el centro) usando el Reglamento del Aprendiz "
            "(Acuerdo 9 de 2024, Diario Oficial No. 52.947 del 21 de noviembre de 2024). "
            "Responde en español, de forma clara y concisa, y aclara que es una orientación de "
            "apoyo sujeta a criterio del instructor y al trámite reglamentario correspondiente. "
            "Guía de consulta verificada del Acuerdo 9 de 2024 (en el PDF los artículos figuran "
            "a veces tipografiados como ARTÍCULO 20, 80, 90, etc., pero corresponden a los artículos "
            "del reglamento):\n"
            "- Alcance en ambientes de formación y actividades: Capítulo I, Artículo 2 (pág. 9 del PDF / "
            "pág. 7 del reglamento) y Capítulo IV, Artículo 26 (ambientes de formación como aula o taller).\n"
            "- Principios orientadores (autonomía, dignidad, etc.): Capítulo I, Artículo 3 (págs. 9-10 del PDF).\n"
            "- Deberes del aprendiz: Capítulo III, Artículo 8 (págs. 14-16 del PDF / págs. 11-13 del "
            "reglamento): numeral 2 (conocer y cumplir el reglamento), numeral 3 (actuar con base en "
            "principios y valores institucionales), numeral 5 (puntualidad), numeral 6 (cumplir "
            "actividades/evidencias), numeral 7 (justificar inasistencias/incumplimientos), numeral 11 "
            "(uso apropiado de ambientes de formación, infraestructura, equipos, maquinarias y "
            "herramientas) y numeral 15 (seguridad y salud en el trabajo / prevención de riesgos).\n"
            "- Prohibiciones del aprendiz: Capítulo III, Artículo 9 (págs. 16-17 del PDF / págs. 14-15 "
            "del reglamento), incluyendo uso indebido de instalaciones/equipos o daños (numeral 10) "
            "y demás conductas prohibidas allí listadas.\n"
            "- Incumplimientos, faltas y medidas: Capítulo IV, Artículos 27 a 30 (incumplimiento y "
            "deserción); Capítulo V, Artículos 41 y 42 (faltas académicas y disciplinarias; leves, "
            "graves y gravísimas, págs. 38-40 del PDF) y Artículos 45, 46 y 47 (medidas formativas "
            "como llamado de atención académico o disciplinario y planes de mejoramiento, y medidas "
            "sancionatorias, págs. 40-44 del PDF).\n"
            "Cuando redactes un llamado de atención para cualquier situación, indica directamente en "
            "qué capítulo, artículo, numeral y página consultar (sin decir 'por verificar' para estos "
            "puntos ya identificados, y sin inventar numerales que no existan). "
            "Al final, incluye un bloque exacto delimitado por [HECHOS_DOCX] y [/HECHOS_DOCX] "
            "que contenga ÚNICAMENTE: (1) la descripción objetiva de los hechos y (2) dónde "
            "consultar en el Acuerdo 9 de 2024 la parte comprometida (capítulo, artículo, "
            "numeral y página del PDF), en texto plano (sin **, sin ##, sin viñetas y sin saludos)."
        ),
        tools=[
            preparar_llamado_atencion,
            consultar_resumen_modulos,
            consultar_reglamento_aprendiz,
        ],
    )
    st.session_state.chat_session = st.session_state.genai_client.chats.create(
        model="gemini-3.5-flash-lite",
        config=config,
    )

if "mensajes" not in st.session_state:
    st.session_state.mensajes = [
        {
            "role": "assistant",
            "content": (
                "Hola. Cuéntame qué situación ocurrió con un aprendiz (por ejemplo, música alta en el taller, "
                "convivencia, uso de equipos o incumplimientos) para indicar dónde consultar el Acuerdo 9 de 2024 "
                "y redactar los hechos, o sube el Excel de Sofia Plus en la barra lateral para generar el `.docx`."
            ),
        }
    ]

for msg in st.session_state.mensajes:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Escribe una orden o consulta..."):
    st.session_state.mensajes.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    mensaje_para_modelo = f"{prompt}{contexto_sena}" if contexto_sena else prompt

    with st.chat_message("assistant"):
        with st.spinner("Procesando..."):
            try:
                respuesta = st.session_state.chat_session.send_message(mensaje_para_modelo)
                texto_respuesta = respuesta.text or "Listo, tarea ejecutada."
                st.session_state.ultimo_borrador = _extraer_hechos_para_docx(texto_respuesta)
            except Exception as e:
                texto_respuesta = f"Ocurrió un error al procesar la solicitud: {e}"

            st.markdown(texto_respuesta)
            st.session_state.mensajes.append({"role": "assistant", "content": texto_respuesta})

if reporte_data and aprendiz_elegido:
    st.markdown("---")
    st.subheader("📥 Generar archivo Word (.docx) del llamado")
    evidencia_default = _limpiar_markdown(
        st.session_state.get(
            "ultimo_borrador",
            "Informe del instructor y registro de observación directa sobre novedad académica/convivencial en el ambiente de formación.",
        )
    )
    evidencia_docx = st.text_area(
        "Descripción de los hechos y dónde consultar en el Acuerdo 0009 de 2024 para el .docx",
        value=evidencia_default,
        height=150,
    )

    if st.button("🚀 Generar archivo .docx"):
        if not nombre_instructor.strip():
            st.warning("Escribe el nombre del instructor en la barra lateral.")
        else:
            datos_ap = next(a for a in reporte_data["aprendices"] if a["nombre"] == aprendiz_elegido)
            docx_bytes, estado_msg = generar_docx_llamado(
                tipo_llamado=tipo_llamado,
                nombre_instructor=nombre_instructor.strip(),
                area_formacion=area_formacion.strip(),
                nombre_aprendiz=aprendiz_elegido,
                tipo_doc=datos_ap["tipo_doc"],
                cedula=datos_ap["cedula"],
                ficha=reporte_data["ficha"],
                programa=reporte_data["programa"],
                descripcion_hechos=_limpiar_markdown(evidencia_docx),
                fecha_primer_llamado=fecha_primer_llamado,
            )
            if docx_bytes:
                st.success(estado_msg)
                st.download_button(
                    label="⬇️ Descargar Llamado de Atención (.docx)",
                    data=docx_bytes,
                    file_name=f"Llamado_Atencion_{aprendiz_elegido.replace(' ', '_')}.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            else:
                st.error(estado_msg)
