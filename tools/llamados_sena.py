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

        # Clave única por cédula (si existe) o por nombre completo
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
