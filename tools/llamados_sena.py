import io
import os
from datetime import datetime
from docx import Document
import pandas as pd


def cargar_reporte_sofia(excel_bytes: bytes) -> dict:
    """Lee un reporte Excel de Sofia Plus y devuelve ficha, programa y aprendices sin repetir."""
    bio = io.BytesIO(excel_bytes)
    df_encabezado = pd.read_excel(bio, nrows=12, header=None)

    ficha = (
        str(df_encabezado.iloc[2, 2]).strip()
        if len(df_encabezado) > 2 and pd.notna(df_encabezado.iloc[2, 2])
        else "N/A"
    )
    programa = (
        str(df_encabezado.iloc[5, 2]).strip()
        if len(df_encabezado) > 5 and pd.notna(df_encabezado.iloc[5, 2])
        else "N/A"
    )

    bio.seek(0)
    df = pd.read_excel(bio, skiprows=12)
    df.columns = [str(c).strip() for c in df.columns]

    col_tipo_doc = next(
        (c for c in df.columns if "tipo" in c.lower()),
        df.columns[0] if len(df.columns) > 0 else "",
    )
    col_cedula = next(
        (
            c
            for c in df.columns
            if any(k in c.lower() for k in ["número", "documento", "identificación", "cedula"])
            and c != col_tipo_doc
        ),
        df.columns[1] if len(df.columns) > 1 else df.columns[0],
    )
    col_nombre = next(
        (c for c in df.columns if "nombre" in c.lower() and "apellido" not in c.lower()),
        df.columns[2] if len(df.columns) > 2 else df.columns[0],
    )
    col_apellido = next(
        (c for c in df.columns if "apellido" in c.lower()),
        df.columns[3] if len(df.columns) > 3 else df.columns[0],
    )

    aprendices_unicos = {}
    for _, fila in df.iterrows():
        nombre_val = "" if pd.isna(fila[col_nombre]) else str(fila[col_nombre]).strip()
        apellido_val = "" if pd.isna(fila[col_apellido]) else str(fila[col_apellido]).strip()
        nombre_completo = " ".join(f"{nombre_val} {apellido_val}".split())

        if not nombre_completo:
            continue

        tipo_doc = (
            str(fila[col_tipo_doc]).strip()
            if col_tipo_doc in df.columns and pd.notna(fila[col_tipo_doc])
            else "C.C."
        )
        cedula = str(fila[col_cedula]).strip() if pd.notna(fila[col_cedula]) else ""

        clave = cedula if cedula else nombre_completo.upper()
        if clave not in aprendices_unicos:
            aprendices_unicos[clave] = {
                "nombre": nombre_completo,
                "tipo_doc": tipo_doc,
                "cedula": cedula,
            }

    aprendices = sorted(aprendices_unicos.values(), key=lambda x: x["nombre"])

    return {
        "ficha": ficha,
        "programa": programa,
        "aprendices": aprendices,
    }


def _resolver_plantilla(tipo_llamado: str) -> str | None:
    """Busca la plantilla .docx correspondiente en el directorio actual."""
    es_segundo = "segundo" in tipo_llamado.lower()
    candidatos = (
        ["2do LLAMADO DE ATENCION.docx", "2do LLAMADO DE ATENCION ACADEMICO.docx", "plantilla.docx"]
        if es_segundo
        else ["1er LLAMADO DE ATENCION ACADEMICO.docx", "1er LLAMADO DE ATENCION.docx", "plantilla.docx"]
    )
    for nombre in candidatos:
        if os.path.exists(nombre):
            return nombre

    archivos_docx = [f for f in os.listdir() if f.endswith(".docx")]
    return archivos_docx[0] if archivos_docx else None


def generar_docx_llamado(
    tipo_llamado: str,
    nombre_instructor: str,
    area_formacion: str,
    nombre_aprendiz: str,
    tipo_doc: str,
    cedula: str,
    ficha: str,
    programa: str,
    descripcion_hechos: str,
    fecha_primer_llamado: str = "",
    ciudad: str = "Barranquilla",
) -> tuple[bytes | None, str]:
    """Genera el archivo .docx con los reemplazos aplicados y devuelve (bytes, mensaje)."""
    plantilla_path = _resolver_plantilla(tipo_llamado)
    if not plantilla_path:
        return None, "No se encontró ninguna plantilla .docx en el repositorio."

    doc = Document(plantilla_path)
    fecha_hoy = datetime.now().strftime("%d/%m/%Y")
    instructor_texto = f"{nombre_instructor} ({area_formacion})" if area_formacion else nombre_instructor

    reemplazos = {
        "{{PROGRAMA}}": programa,
        "{{NOMBRE DEL PROGRAMA}}": programa,
        "{{CIUDAD}}": ciudad,
        "{{FECHA}}": fecha_hoy,
        "{{NOMBRE DEL APRENDIZ}}": nombre_aprendiz,
        "{{TIPO DE DOCUEMNTO}}": tipo_doc,
        "{{TIPO DE DOCUMENTO}}": tipo_doc,
        "{{NUMERO}}": cedula,
        "{{NUMERO DE FICHA}}": ficha,
        "{{FICHA}}": ficha,
        "{{Nombre del instructor}}": instructor_texto,
        "{{NOMBRE DEL INSTRUCTOR}}": instructor_texto,
        "{{FECHA DEL PRIMER LLAMADO}}": fecha_primer_llamado,
        "{{Ingresar aquí lo ocurrido}}": descripcion_hechos,
        "{{DESCRIPCION DE LOS HECHOS}}": descripcion_hechos,
    }

    for p in doc.paragraphs:
        for tag, valor in reemplazos.items():
            if tag in p.text:
                p.text = p.text.replace(tag, valor)

    for tabla in doc.tables:
        for fila_tabla in tabla.rows:
            for celda in fila_tabla.cells:
                for tag, valor in reemplazos.items():
                    if tag in celda.text:
                        for p in celda.paragraphs:
                            if tag in p.text:
                                p.text = p.text.replace(tag, valor)

    salida = io.BytesIO()
    doc.save(salida)
    salida.seek(0)
    return salida.getvalue(), f"Documento generado con la plantilla `{plantilla_path}`."
