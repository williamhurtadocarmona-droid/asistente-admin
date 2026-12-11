from datetime import date


def preparar_llamado_atencion(aprendiz: str, ficha: str, motivo: str, observaciones: str = "") -> str:
    """Prepara un borrador estructurado de llamado de atención para revisión del instructor."""
    return (
        f"BORRADOR DE LLAMADO DE ATENCIÓN\n"
        f"Fecha: {date.today().isoformat()}\n"
        f"Ficha: {ficha}\n"
        f"Aprendiz: {aprendiz}\n"
        f"Motivo: {motivo}\n"
        f"Observaciones: {observaciones or 'Sin observaciones adicionales.'}\n"
        f"Estado: Pendiente de revisión y firma."
    )


def consultar_resumen_modulos(modulo: str) -> str:
    """Consulta el estado o recordatorio rápido de un módulo administrativo existente."""
    modulos_validos = {
        "alternativas": "Revisión de alternativas y novedades registradas.",
        "evidencias": "Control de evidencias cargadas y pendientes por aprendiz/ficha.",
        "informe_mensual": "Consolidación mensual de actividades, asistencias y novedades.",
        "movimientos": "Registro de traslados, retiros, aplazamientos o novedades.",
        "plan_concertado": "Seguimiento del plan concertado con el grupo.",
        "reporte_diario": "Generación y control del reporte diario de ambiente.",
    }
    clave = modulo.strip().lower().replace("-", "_").replace(" ", "_")
    if clave not in modulos_validos:
        return f"Módulo no reconocido. Opciones disponibles: {', '.join(modulos_validos.keys())}"
    return f"Módulo [{clave}]: {modulos_validos[clave]}"
