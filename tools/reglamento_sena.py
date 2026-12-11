import os
import re
from pypdf import PdfReader

_CACHE_REGLAMENTO: dict[str, str] = {}


def _extraer_texto_pdf(ruta_pdf: str) -> tuple[str, str]:
    """Extrae y cachea el texto de un PDF página por página. Devuelve (texto, error)."""
    if ruta_pdf in _CACHE_REGLAMENTO:
        return _CACHE_REGLAMENTO[ruta_pdf], ""

    try:
        reader = PdfReader(ruta_pdf)
        partes = []
        for idx, pagina in enumerate(reader.pages, start=1):
            try:
                texto_pag = pagina.extract_text() or ""
            except Exception:
                texto_pag = ""
            if texto_pag.strip():
                partes.append(f"=== Página PDF {idx} ===\n{texto_pag}")
        texto_completo = "\n\n".join(partes)
        _CACHE_REGLAMENTO[ruta_pdf] = texto_completo
        return texto_completo, ""
    except Exception as e:
        return "", f"Error al abrir/leer el PDF '{ruta_pdf}': {e}"


def _cargar_texto_reglamento() -> tuple[str, str, str]:
    """
    Busca y carga el reglamento desde docs/ o la raíz.
    Devuelve (texto, fuente, error).
    """
    prioritarios = [
        os.path.join("docs", "acuerdo_sena_0009_2024.pdf"),
        os.path.join("docs", "reglamento_aprendiz.pdf"),
        os.path.join("docs", "reglamento_aprendiz.txt"),
        os.path.join("docs", "reglamento_aprendiz.md"),
        "acuerdo_sena_0009_2024.pdf",
        "reglamento_aprendiz.pdf",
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
                return _extraer_texto_pdf(ruta)[0], ruta, _extraer_texto_pdf(ruta)[1]

    for carpeta in ("docs", "."):
        if os.path.isdir(carpeta):
            for nombre in sorted(os.listdir(carpeta)):
                ruta = os.path.join(carpeta, nombre)
                if not os.path.isfile(ruta):
                    continue
                baja = nombre.lower()
                if baja.endswith((".pdf", ".txt", ".md")) and (
                    "acuerdo" in baja or "reglamento" in baja or "0009" in baja or baja.endswith(".pdf")
                ):
                    if baja.endswith(".pdf"):
                        texto, err = _extraer_texto_pdf(ruta)
                        return texto, ruta, err
                    try:
                        with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
                            return f.read(), ruta, ""
                    except Exception as e:
                        return "", ruta, f"Error leyendo '{ruta}': {e}"

    return "", "", "No se encontró el archivo del Acuerdo 0009 de 2024 en `docs/` ni en la raíz."


def _construir_ventanas_con_estructura(texto: str, tamano_ventana: int = 8) -> list[str]:
    """
    Crea ventanas de texto manteniendo rastreo de Página PDF, último CAPÍTULO
    y último ARTÍCULO detectado para saber exactamente dónde consultar.
    """
    lineas = [ln.strip() for ln in texto.splitlines() if ln.strip()]
    pagina_actual = "Página PDF no identificada"
    capitulo_actual = "Capítulo no identificado"
    articulo_actual = "Artículo no identificado"

    registros = []
    for ln in lineas:
        m_pag = re.match(r"^===\s*Página PDF\s+(\d+)\s*===$", ln)
        if m_pag:
            pagina_actual = f"Página PDF {m_pag.group(1)}"
            continue

        if re.match(r"^CAP[IÍ]TULO\b", ln, flags=re.IGNORECASE):
            capitulo_actual = ln
        elif re.match(r"^ART[IÍ]CULO\b", ln, flags=re.IGNORECASE):
            articulo_actual = ln

        registros.append((pagina_actual, capitulo_actual, articulo_actual, ln))

    if not registros:
        return []

    ventanas = []
    paso = max(1, tamano_ventana // 2)
    for i in range(0, len(registros), paso):
        trozo = registros[i : i + tamano_ventana]
        if not trozo:
            continue
        pags = []
        for p, _, _, _ in trozo:
            if p not in pags and p != "Página PDF no identificada":
                pags.append(p)
        caps = []
        for _, c, _, _ in trozo:
            if c not in caps and c != "Capítulo no identificado":
                caps.append(c)
        arts = []
        for _, _, a, _ in trozo:
            if a not in arts and a != "Artículo no identificado":
                arts.append(a)

        cuerpo = " ".join(txt for _, _, _, txt in trozo)
        meta = (
            f"[{', '.join(pags) if pags else 'Página PDF no identificada'} | "
            f"{caps[-1] if caps else 'Capítulo no identificado'} | "
            f"{arts[-1] if arts else 'Artículo no identificado'}]"
        )
        ventanas.append(f"{meta}\n{cuerpo}")

    return ventanas


def consultar_reglamento_aprendiz(situacion: str, max_fragmentos: int = 7) -> str:
    """
    Busca en el Acuerdo 0009 de 2024 los fragmentos más relevantes indicando
    página del PDF, capítulo y artículo para facilitar su consulta directa.
    """
    texto, fuente, error = _cargar_texto_reglamento()
    if error:
        return f"Aviso de lectura: {error}"
    if not texto.strip():
        return (
            f"El archivo '{fuente}' no contiene texto extraíble. "
            "Verifica que el PDF tenga capa de texto seleccionable o súbelo en .txt."
        )

    ventanas = _construir_ventanas_con_estructura(texto, tamano_ventana=8)
    stopwords = {
        "para", "como", "tiene", "tenia", "tenía", "aprendiz", "estaba", "estaban",
        "donde", "mucho", "mucha", "sobre", "desde", "hasta", "entre", "este", "esta",
        "estos", "estas", "del", "las", "los", "una", "uno", "unos", "unas", "que",
        "por", "con", "sin", "sus", "ese", "esa", "ellos", "ellas", "taller", "clase",
        "centro", "formacion", "formación", "instalaciones",
    }
    palabras_clave = [
        p.lower()
        for p in re.findall(r"[a-záéíóúñ]{3,}", situacion.lower())
        if p.lower() not in stopwords
    ]

    expansiones = {
        "parlante": ["sonido", "ruido", "volumen", "dispositivo", "equipo", "convivencia", "respeto", "ambiente", "prohibiciones", "deberes"],
        "musica": ["música", "sonido", "ruido", "volumen", "ambiente", "convivencia", "respeto"],
        "volumen": ["ruido", "sonido", "convivencia", "respeto", "ambiente"],
        "ruido": ["sonido", "volumen", "convivencia", "respeto", "ambiente"],
        "convivencia": ["respeto", "deberes", "prohibiciones", "disciplinaria", "falta", "ambiente", "comunidad", "principios"],
        "respeto": ["convivencia", "deberes", "prohibiciones", "dignidad", "comunidad", "valores"],
        "ambiente": ["ambientes", "formación", "formacion", "instalaciones", "seguridad", "equipos", "deberes", "prohibiciones"],
        "inasistencia": ["inasistencias", "asistencia", "faltas", "justificación", "justificacion", "incumplimiento"],
        "falta": ["faltas", "disciplinaria", "académica", "academica", "leves", "graves", "gravísimas", "medida", "sanción"],
        "llamado": ["atención", "atencion", "falta", "medida", "formativa", "disciplinaria", "comité", "comite"],
        "conducta": ["convivencia", "deberes", "prohibiciones", "disciplinaria", "faltas", "valores", "principios"],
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
            f"Fuente consultada: {fuente}. No se encontraron coincidencias directas para '{situacion}'. "
            "Intenta describirlo incluyendo términos como convivencia, deberes, prohibiciones, ambiente o faltas."
        )

    return f"Fuente consultada: {fuente}\n\n" + "\n\n---\n\n".join(mejores)
