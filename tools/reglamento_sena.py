import os
import re
from pypdf import PdfReader

_CACHE_REGLAMENTO: dict[str, str] = {}


def _extraer_texto_pdf(ruta_pdf: str) -> tuple[str, str]:
    """Extrae y cachea el texto de un PDF. Devuelve (texto, error)."""
    if ruta_pdf in _CACHE_REGLAMENTO:
        return _CACHE_REGLAMENTO[ruta_pdf], ""

    try:
        reader = PdfReader(ruta_pdf)
        partes = []
        for idx, pagina in enumerate(reader.pages, start=1):
            texto_pag = pagina.extract_text() or ""
            if texto_pag.strip():
                partes.append(f"=== Página {idx} ===\n{texto_pag}")
        texto_completo = "\n\n".join(partes)
        _CACHE_REGLAMENTO[ruta_pdf] = texto_completo
        return texto_completo, ""
    except Exception as e_pypdf:
        # Intento alternativo con pdfplumber si está instalado
        try:
            import pdfplumber

            partes = []
            with pdfplumber.open(ruta_pdf) as pdf:
                for idx, pag in enumerate(pdf.pages, start=1):
                    texto_pag = pag.extract_text() or ""
                    if texto_pag.strip():
                        partes.append(f"=== Página {idx} ===\n{texto_pag}")
            texto_completo = "\n\n".join(partes)
            _CACHE_REGLAMENTO[ruta_pdf] = texto_completo
            return texto_completo, ""
        except Exception:
            return "", f"Fallo al abrir/leer '{ruta_pdf}' con pypdf: {e_pypdf}"


def _cargar_texto_reglamento() -> tuple[str, str, str]:
    """
    Busca y carga el reglamento desde docs/ o la raíz.
    Prioriza .txt/.md si existen, luego .pdf. Devuelve (texto, fuente, error).
    """
    prioritarios = [
        os.path.join("docs", "reglamento_aprendiz.txt"),
        os.path.join("docs", "reglamento_aprendiz.md"),
        os.path.join("docs", "acuerdo_0009_2024.txt"),
        os.path.join("docs", "acuerdo_sena_0009_2024.pdf"),
        os.path.join("docs", "reglamento_aprendiz.pdf"),
        "acuerdo_sena_0009_2024.pdf",
    ]

    for ruta in prioritarios:
        if os.path.exists(ruta):
            if ruta.lower().endswith((".txt", ".md")):
                try:
                    with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
                        return f.read(), ruta, ""
                except Exception as e:
                    return "", ruta, f"Error leyendo '{ruta}': {e}"
            if ruta.lower().endswith(".pdf"):
                texto, err = _extraer_texto_pdf(ruta)
                return texto, ruta, err

    for carpeta in ("docs", "."):
        if os.path.isdir(carpeta):
            for nombre in sorted(os.listdir(carpeta)):
                ruta = os.path.join(carpeta, nombre)
                if not os.path.isfile(ruta):
                    continue
                baja = nombre.lower()
                if baja.endswith((".txt", ".md")) and ("acuerdo" in baja or "reglamento" in baja or "0009" in baja):
                    try:
                        with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
                            return f.read(), ruta, ""
                    except Exception as e:
                        return "", ruta, f"Error leyendo '{ruta}': {e}"
                if baja.endswith(".pdf") and ("acuerdo" in baja or "reglamento" in baja or "0009" in baja):
                    texto, err = _extraer_texto_pdf(ruta)
                    return texto, ruta, err

    return "", "", "No se encontró ningún archivo del reglamento (.pdf, .txt o .md) en `docs/` ni en la raíz."


def _construir_ventanas_texto(texto: str, tamano_ventana: int = 7) -> list[str]:
    lineas_crudas = [ln.strip() for ln in texto.splitlines() if ln.strip()]
    items = []
    pagina_actual = "Página no identificada"

    for ln in lineas_crudas:
        match_pag = re.match(r"^===\s*Página\s+(\d+)\s*===$", ln)
        if match_pag:
            pagina_actual = f"Página {match_pag.group(1)}"
            continue
        items.append((pagina_actual, ln))

    if not items:
        return []

    ventanas = []
    paso = max(1, tamano_ventana // 2)
    for i in range(0, len(items), paso):
        trozo = items[i : i + tamano_ventana]
        if not trozo:
            continue
        paginas = sorted(
            {p for p, _ in trozo if p != "Página no identificada"},
            key=lambda x: int(re.search(r"\d+", x).group()),
        )
        encabezado_pag = ", ".join(paginas) if paginas else "Página no identificada"
        cuerpo = " ".join(txt for _, txt in trozo)
        ventanas.append(f"[{encabezado_pag}] {cuerpo}")

    return ventanas


def consultar_reglamento_aprendiz(situacion: str, max_fragmentos: int = 6) -> str:
    """Busca en el Acuerdo 0009 de 2024 los fragmentos más relevantes según la situación."""
    texto, fuente, error = _cargar_texto_reglamento()
    if error:
        return f"Detalle técnico: {error}"
    if not texto.strip():
        return (
            f"El archivo '{fuente}' se abrió, pero no devolvió texto (puede ser un PDF escaneado "
            "sin texto seleccionable). Si es así, guarda su texto en `docs/reglamento_aprendiz.txt`."
        )

    ventanas = _construir_ventanas_texto(texto, tamano_ventana=7)
    stopwords = {
        "para", "como", "tiene", "tenia", "tenía", "aprendiz", "estaba", "estaban",
        "donde", "mucho", "mucha", "sobre", "desde", "hasta", "entre", "este", "esta",
        "estos", "estas", "del", "las", "los", "una", "uno", "unos", "unas", "que",
        "por", "con", "sin", "sus", "ese", "esa", "ellos", "ellas", "taller", "clase",
    }
    palabras_clave = [
        p.lower()
        for p in re.findall(r"[a-záéíóúñ]{3,}", situacion.lower())
        if p.lower() not in stopwords
    ]

    expansiones = {
        "parlante": ["sonido", "ruido", "volumen", "dispositivo", "equipo", "convivencia", "respeto", "ambiente", "prohibiciones", "deberes", "alterar"],
        "musica": ["música", "sonido", "ruido", "volumen", "ambiente", "convivencia", "respeto", "alterar"],
        "volumen": ["ruido", "sonido", "alterar", "convivencia", "respeto", "ambiente"],
        "ruido": ["sonido", "volumen", "convivencia", "respeto", "ambiente", "alterar"],
        "convivencia": ["respeto", "deberes", "prohibiciones", "disciplinaria", "falta", "ambiente", "comunidad"],
        "respeto": ["convivencia", "deberes", "prohibiciones", "dignidad", "comunidad", "instructor"],
        "ambiente": ["formación", "formacion", "instalaciones", "seguridad", "equipos", "deberes", "prohibiciones"],
        "inasistencia": ["inasistencias", "asistencia", "faltas", "justificación", "justificacion", "falla"],
        "falta": ["faltas", "disciplinaria", "académica", "academica", "leve", "grave", "gravísima", "gravisima", "medida", "sanción", "sancion"],
        "llamado": ["atención", "atencion", "falta", "medida", "formativa", "disciplinaria", "comité", "comite"],
    }

    terminos_busqueda = set(palabras_clave)
    for palabra in list(palabras_clave):
        if palabra in expansions:
            terminos_busqueda.update(expansiones[palabra])

    puntuados = []
    for ventana in ventanas:
        v_lower = ventana.lower()
        score = sum(1 for term in terminos_busqueda if term in v_lower)
        if score > 0:
            puntuados.append((score, ventana))

    puntuados.sort(key=lambda item: item[0], reverse=True)
    mejores = [v for _, v in puntuados[:max_fragmentos]]

    if not mejores:
        return (
            f"Archivo leído: '{fuente}' ({len(texto)} caracteres), pero no hubo coincidencias para '{situacion}'. "
            "Prueba con palabras como: deberes, prohibiciones, convivencia, faltas o asistencia."
        )

    return f"Fuente consultada: {fuente}\n\n" + "\n\n---\n\n".join(mejores)
