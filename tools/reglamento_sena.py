import os
import re
from pypdf import PdfReader

_CACHE_REGLAMENTO: dict[str, str] = {}


def _extraer_texto_pdf(ruta_pdf: str) -> str:
    """Extrae y cachea el texto de un archivo PDF conservando el número de página."""
    if ruta_pdf in _CACHE_REGLAMENTO:
        return _CACHE_REGLAMENTO[ruta_pdf]

    reader = PdfReader(ruta_pdf)
    partes = []
    for idx, pagina in enumerate(reader.pages, start=1):
        try:
            texto_pag = pagina.extract_text() or ""
        except Exception:
            texto_pag = ""
        if texto_pag.strip():
            partes.append(f"=== Página {idx} ===\n{texto_pag}")

    texto_completo = "\n\n".join(partes)
    _CACHE_REGLAMENTO[ruta_pdf] = texto_completo
    return texto_completo


def _cargar_texto_reglamento() -> tuple[str, str]:
    """Busca y carga el texto del reglamento desde docs/ o la raíz. Devuelve (texto, error)."""
    candidatos_pdf = [
        os.path.join("docs", "acuerdo_sena_0009_2024.pdf"),
        os.path.join("docs", "reglamento_aprendiz.pdf"),
        "acuerdo_sena_0009_2024.pdf",
    ]
    for ruta in candidatos_pdf:
        if os.path.exists(ruta):
            try:
                return _extraer_texto_pdf(ruta), ""
            except Exception as e:
                return "", f"Error al leer el PDF '{ruta}': {e}"

    if os.path.isdir("docs"):
        for nombre in sorted(os.listdir("docs")):
            ruta = os.path.join("docs", nombre)
            if nombre.lower().endswith(".pdf"):
                try:
                    return _extraer_texto_pdf(ruta), ""
                except Exception as e:
                    return "", f"Error al leer el PDF '{ruta}': {e}"
            if nombre.lower().endswith((".txt", ".md")):
                try:
                    with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
                        return f.read(), ""
                except Exception as e:
                    return "", f"Error al leer '{ruta}': {e}"

    return "", "No se encontró `docs/acuerdo_sena_0009_2024.pdf` en el repositorio."


def consultar_reglamento_aprendiz(situacion: str, max_fragmentos: int = 6) -> str:
    """
    Busca en el Acuerdo 0009 de 2024 (Reglamento del Aprendiz SENA) los fragmentos
    más relevantes junto con su página y contexto previo para ubicarlos fácilmente.
    """
    texto, error = _cargar_texto_reglamento()
    if error:
        return error
    if not texto.strip():
        return (
            "El archivo del reglamento se encontró, pero no contiene texto extraíble "
            "(puede ser un PDF escaneado sin capa de texto)."
        )

    bloques_crudos = [b.strip() for b in re.split(r"\n\s*\n+", texto) if len(b.strip()) > 20]
    bloques = []
    pagina_actual = "Página no identificada"

    for bloque in bloques_crudos:
        match_pag = re.search(r"===\s*Página\s+(\d+)\s*===", bloque)
        if match_pag:
            pagina_actual = f"Página {match_pag.group(1)}"
            bloque_limpio = re.sub(r"===\s*Página\s+\d+\s*===\s*", "", bloque).strip()
            if len(bloque_limpio) > 20:
                bloques.append(f"[{pagina_actual}] {bloque_limpio}")
        else:
            bloques.append(f"[{pagina_actual}] {bloque}")

    stopwords = {
        "para", "como", "tiene", "tenia", "tenía", "aprendiz", "estaba",
        "donde", "mucho", "mucha", "sobre", "desde", "hasta", "entre", "este", "esta",
    }
    palabras_clave = [
        p.lower()
        for p in re.findall(r"[a-záéíóúñ]{4,}", situacion.lower())
        if p.lower() not in stopwords
    ]

    expansiones = {
        "parlante": ["sonido", "ruido", "volumen", "dispositivo", "equipo", "convivencia", "respeto", "ambiente", "prohibiciones", "deberes"],
        "musica": ["música", "sonido", "ruido", "volumen", "ambiente", "convivencia", "respeto"],
        "volumen": ["ruido", "sonido", "alterar", "convivencia", "respeto", "ambiente"],
        "taller": ["ambiente", "formacion", "formación", "instalaciones", "seguridad", "equipos", "deberes"],
        "inasistencia": ["inasistencias", "asistencia", "faltas", "justificacion", "justificación", "falla"],
        "llamado": ["atencion", "atención", "falta", "medida", "formativa", "disciplinaria", "comite", "comité"],
    }

    terminos_busqueda = set(palabras_clave)
    for palabra in list(palabras_clave):
        if palabra in expansions:
            terminos_busqueda.update(expansiones[palabra])

    puntuados = []
    for idx, bloque in enumerate(bloques):
        b_lower = bloque.lower()
        score = sum(1 for term in terminos_busqueda if term in b_lower)
        if score > 0:
            puntuados.append((score, idx))

    puntuados.sort(key=lambda item: item[0], reverse=True)

    seleccionados = []
    indices_incluidos = set()
    for _, idx in puntuados:
        for vecino in (idx - 1, idx):
            if 0 <= vecino < len(bloques) and vecino not in indices_incluidos:
                indices_incluidos.add(vecino)
                seleccionados.append((vecino, bloques[vecino]))
        if len(seleccionados) >= max_fragmentos:
            break

    seleccionados.sort(key=lambda item: item[0])
    mejores = [texto_bloque for _, texto_bloque in seleccionados]

    if not mejores:
        return (
            f"No se encontraron fragmentos coincidentes en el PDF para '{situacion}'. "
            "Intenta describir la conducta mencionando deberes, prohibiciones, convivencia, "
            "ambiente de formación, inasistencias o faltas."
        )

    return "\n\n---\n\n".join(mejores)
