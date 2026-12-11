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
        texto_pag = pagina.extract_text() or ""
        if texto_pag.strip():
            partes.append(f"=== Página {idx} ===\n{texto_pag}")

    texto_completo = "\n\n".join(partes)
    _CACHE_REGLAMENTO[ruta_pdf] = texto_completo
    return texto_completo


def _cargar_texto_reglamento() -> str:
    """Busca y carga el texto del reglamento desde docs/ o la raíz."""
    candidatos_pdf = [
        os.path.join("docs", "acuerdo_sena_0009_2024.pdf"),
        os.path.join("docs", "reglamento_aprendiz.pdf"),
        "acuerdo_sena_0009_2024.pdf",
    ]
    for ruta in candidatos_pdf:
        if os.path.exists(ruta):
            return _extraer_texto_pdf(ruta)

    if os.path.isdir("docs"):
        for nombre in sorted(os.listdir("docs")):
            ruta = os.path.join("docs", nombre)
            if nombre.lower().endswith(".pdf"):
                return _extraer_texto_pdf(ruta)
            if nombre.lower().endswith((".txt", ".md")):
                with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
                    return f.read()

    return ""


def consultar_reglamento_aprendiz(situacion: str, max_fragmentos: int = 6) -> str:
    """
    Busca en el Acuerdo 0009 de 2024 (Reglamento del Aprendiz SENA) los fragmentos
    más relevantes junto con su página/sección para ubicarlos fácilmente.
    """
    texto = _cargar_texto_reglamento()
    if not texto.strip():
        return (
            "No se encontró `docs/acuerdo_sena_0009_2024.pdf` en el repositorio. "
            "Súbelo a la carpeta `docs/` para poder consultar el reglamento."
        )

    bloques_crudos = [b.strip() for b in re.split(r"\n\s*\n+", texto) if len(b.strip()) > 25]
    bloques = []
    pagina_actual = "Página no identificada"

    for bloque in bloques_crudos:
        match_pag = re.search(r"===\s*Página\s+(\d+)\s*===", bloque)
        if match_pag:
            pagina_actual = f"Página {match_pag.group(1)}"
            bloque_limpio = re.sub(r"===\s*Página\s+\d+\s*===\s*", "", bloque).strip()
            if len(bloque_limpio) > 25:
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
        "parlante": ["sonido", "ruido", "volumen", "dispositivo", "equipo", "convivencia", "respeto", "ambiente"],
        "musica": ["música", "sonido", "ruido", "volumen", "ambiente", "convivencia"],
        "volumen": ["ruido", "sonido", "alterar", "convivencia", "respeto", "ambiente"],
        "taller": ["ambiente", "formacion", "formación", "instalaciones", "seguridad", "equipos"],
        "inasistencia": ["inasistencias", "asistencia", "faltas", "justificacion", "justificación", "falla"],
        "llamado": ["atencion", "atención", "falta", "medida", "formativa", "disciplinaria", "comite", "comité"],
    }

    terminos_busqueda = set(palabras_clave)
    for palabra in list(palabras_clave):
        if palabra in expansions:
            terminos_busqueda.update(expansiones[palabra])

    puntuados = []
    for bloque in bloques:
        b_lower = bloque.lower()
        score = sum(1 for term in terminos_busqueda if term in b_lower)
        if score > 0:
            puntuados.append((score, bloque))

    puntuados.sort(key=lambda item: item[0], reverse=True)
    mejores = [bloque for _, bloque in puntuados[:max_fragmentos]]

    if not mejores:
        return (
            f"No se encontraron fragmentos coincidentes en el PDF para '{situacion}'. "
            "Intenta describir la conducta mencionando deberes, prohibiciones, convivencia, "
            "ambiente de formación, inasistencias o faltas."
        )

    return "\n\n---\n\n".join(mejores)
