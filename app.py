"""Interfaz Streamlit del prototipo de auditoría estática de código Python."""

from __future__ import annotations

import logging

import pandas as pd
import streamlit as st

from core.analyzer import run_analysis
from core.file_manager import (
    InputValidationError,
    source_from_editor,
    sources_from_uploads,
)
from core.models import AnalysisResult, Finding
from core.result_manager import filter_findings
from ml.classifier import load_classifier
from services.report_service import build_csv_report, build_json_report

logger = logging.getLogger(__name__)

MODULES: dict[str, str] = {
    "ai": "Detección de IA",
    "errors": "Detección de errores",
    "bad_practices": "Malas prácticas",
}

SEVERITY_LABELS: dict[str, str] = {
    "critical": "Crítico",
    "high": "Alto",
    "medium": "Medio",
    "low": "Bajo",
    "info": "Informativo",
}

SEVERITY_COLORS: dict[str, str] = {
    "critical": "red",
    "high": "red",
    "medium": "orange",
    "low": "yellow",
    "info": "blue",
}

SEVERITY_ICONS: dict[str, str] = {
    "critical": ":material/emergency:",
    "high": ":material/warning:",
}


def _clear_editor() -> None:
    """Vacía el editor integrado."""
    st.session_state["code_editor"] = ""


@st.cache_resource(show_spinner=False)
def _cached_model_info() -> tuple[str, str, str]:
    """Devuelve el estado del modelo una sola vez por sesión."""
    bundle = load_classifier()
    if bundle is None:
        return (
            "Análisis heurístico activo",
            "gray",
            "Sin modelo validado; se muestran solo indicadores explicables.",
        )
    metrics = bundle.metadata.get("metrics", {})
    detail = (
        f"{bundle.metadata.get('classifier', 'modelo')} · "
        f"F1 macro {metrics.get('f1_macro', 'n/d')} · "
        f"ROC-AUC {metrics.get('roc_auc', 'n/d')}"
    )
    return "Clasificador ML activo", "green", detail


def _editor_css() -> None:
    """Aplica tipografía monoespaciada al editor nativo."""
    st.html(
        """
        <style>
          .st-key-code_editor textarea {
            font-family: 'Cascadia Code', 'Consolas', 'Courier New', monospace !important;
            font-size: 0.875rem !important;
            line-height: 1.55 !important;
          }
        </style>
        """
    )


def _render_header() -> None:
    """Muestra la cabecera y los indicadores de funcionalidad."""
    st.title("Auditor de código Python")
    st.caption(
        "Análisis estático local de código fuente: indicios de generación por IA, "
        "errores detectables y malas prácticas. El código proporcionado nunca se ejecuta."
    )
    columns = st.columns(3)
    with columns[0], st.container(border=True):
        st.markdown("**:material/psychology: Indicios de IA**")
        st.caption("Heurísticas reproducibles y clasificador ML local.")
    with columns[1], st.container(border=True):
        st.markdown("**:material/bug_report: Errores**")
        st.caption("AST, Ruff y Bandit sobre el código fuente.")
    with columns[2], st.container(border=True):
        st.markdown("**:material/verified: Malas prácticas**")
        st.caption("Radon, Ruff y reglas propias de mantenibilidad.")


def _render_input() -> list:
    """Renderiza las modalidades de entrada y devuelve las fuentes válidas."""
    st.subheader("Entrada de código")
    mode = st.segmented_control(
        "Modalidad de entrada",
        options=["Editor", "Archivos"],
        default="Editor",
        key="input_mode",
    )
    sources: list = []
    if mode == "Editor":
        with st.container(border=True):
            st.markdown("**Pegar o escribir código**")
            st.text_area(
                "Código Python",
                height=340,
                placeholder="# Pegue aquí su código Python\n",
                key="code_editor",
                label_visibility="collapsed",
            )
            st.caption(
                "Lenguaje admitido: Python. Se analizará como `codigo_ingresado.py`."
            )
            st.button(
                "Limpiar contenido",
                icon=":material/delete:",
                on_click=_clear_editor,
                width="content",
            )
        code = st.session_state.get("code_editor", "")
        if code.strip():
            try:
                sources = source_from_editor(code)
            except InputValidationError as exc:
                st.error(str(exc))
    elif mode == "Archivos":
        with st.container(border=True):
            st.markdown("**Subir archivos o proyecto**")
            uploads = st.file_uploader(
                "Archivos `.py` o proyecto `.zip`",
                type=["py", "zip"],
                accept_multiple_files=True,
                key="code_uploads",
            )
            st.caption(
                "Se ignoran dependencias y carpetas de compilación. "
                "Los archivos se procesan en memoria o en directorios temporales."
            )
        if uploads:
            try:
                sources = sources_from_uploads(uploads)
            except InputValidationError as exc:
                st.error(str(exc))
            else:
                with st.expander(f"Archivos detectados ({len(sources)})", expanded=True):
                    st.dataframe(
                        pd.DataFrame(
                            [
                                {"Ruta lógica": item.path, "Bytes": len(item.content.encode("utf-8"))}
                                for item in sources
                            ]
                        ),
                        hide_index=True,
                        alt="Listado de archivos Python que serán analizados",
                    )
        else:
            st.info("Seleccione al menos un archivo `.py` o un `.zip` con código Python.")
    return sources


def _render_module_selection() -> list[str]:
    """Renderiza la selección de motores de análisis."""
    st.subheader("Funcionalidades")
    with st.container(border=True):
        run_all = st.toggle("Ejecutar los tres análisis", value=True, key="run_all_modules")
        if run_all:
            selected = list(MODULES)
            st.caption("Se ejecutarán los tres motores de forma conjunta.")
        else:
            selected = list(
                st.pills(
                    "Seleccione los análisis",
                    options=list(MODULES),
                    format_func=lambda key: MODULES[key],
                    selection_mode="multi",
                    default=list(MODULES),
                    key="selected_modules",
                )
            )
    return selected


def _render_metric(label: str, value: object) -> None:
    """Muestra un indicador en la rejilla de resumen."""
    st.metric(label, value)


def _summary_rows(result: AnalysisResult) -> pd.DataFrame:
    """Construye la tabla resumen por módulo y severidad."""
    data = []
    for module_key, module_label in MODULES.items():
        module_findings = [f for f in result.findings if f.module == module_key]
        data.append(
            {
                "Módulo": module_label,
                "Hallazgos": len(module_findings),
                "Crítico/alto": sum(f.severity in {"critical", "high"} for f in module_findings),
                "Medio": sum(f.severity == "medium" for f in module_findings),
                "Informativo": sum(f.severity == "info" for f in module_findings),
            }
        )
    return pd.DataFrame(data)


def _findings_frame(findings: list[Finding], view: str) -> pd.DataFrame:
    """Convierte hallazgos en una tabla legible según la vista elegida."""
    if view == "errors":
        rows = [
            {
                "Archivo": item.file,
                "Línea": str(item.line) if item.line is not None else "-",
                "Error": item.title,
                "Severidad": SEVERITY_LABELS.get(item.severity, item.severity),
                "Herramienta": item.source_tool,
                "Recomendación": item.recommendation,
            }
            for item in findings
        ]
    elif view == "practices":
        rows = [
            {
                "Regla": item.rule_id,
                "Elemento": item.title,
                "Archivo": item.file,
                "Línea": str(item.line) if item.line is not None else "-",
                "Métrica/evidencia": item.evidence,
                "Recomendación": item.recommendation,
            }
            for item in findings
        ]
    else:
        rows = [
            {
                "Archivo": item.file,
                "Línea": str(item.line) if item.line is not None else "-",
                "Módulo": MODULES.get(item.module, item.module),
                "Severidad": SEVERITY_LABELS.get(item.severity, item.severity),
                "Categoría": item.category,
                "Hallazgo": item.title,
                "Herramienta": item.source_tool,
                "Recomendación": item.recommendation,
            }
            for item in findings
        ]
    return pd.DataFrame(rows)


def _render_finding_detail(finding: Finding) -> None:
    """Muestra la explicación detallada de un hallazgo seleccionado."""
    with st.container(border=True):
        st.markdown(f"**{finding.title}**")
        st.badge(
            SEVERITY_LABELS.get(finding.severity, finding.severity),
            color=SEVERITY_COLORS.get(finding.severity, "blue"),
            icon=SEVERITY_ICONS.get(finding.severity),
        )
        st.write(finding.description)
        if finding.evidence:
            st.code(finding.evidence[:1200], language="python")
        st.markdown(f"**Recomendación:** {finding.recommendation}")
        st.caption(
            f"{finding.file}:{finding.line or '-'} · {finding.rule_id} · "
            f"{finding.source_tool} · categoría: {finding.category}"
        )


def _select_finding(findings: list[Finding], view: str, key: str, alt: str) -> None:
    """Dibuja una tabla de hallazgos y su detalle cuando se selecciona una fila."""
    if not findings:
        st.success("No se encontraron hallazgos con los filtros aplicados.")
        return
    selection = st.dataframe(
        _findings_frame(findings, view),
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        key=key,
        alt=alt,
    )
    rows = selection.selection.rows
    if rows:
        _render_finding_detail(findings[rows[0]])


def _render_summary(result: AnalysisResult) -> None:
    """Muestra el resumen general, filtros y descargas."""
    first_row = st.columns(3)
    with first_row[0]:
        _render_metric("Archivos analizados", len(result.files))
    with first_row[1]:
        _render_metric("Módulos ejecutados", len(result.modules))
    with first_row[2]:
        _render_metric("Hallazgos", len(result.findings))
    second_row = st.columns(3)
    with second_row[0]:
        _render_metric(
            "Severidad alta",
            sum(item.severity in {"critical", "high"} for item in result.findings),
        )
    with second_row[1]:
        _render_metric(
            "Severidad media",
            sum(item.severity == "medium" for item in result.findings),
        )
    with second_row[2]:
        _render_metric(
            "Informativos",
            sum(item.severity == "info" for item in result.findings),
        )

    st.markdown("**Resumen por módulo**")
    st.dataframe(
        _summary_rows(result),
        hide_index=True,
        alt="Resumen de hallazgos agrupados por módulo analizado",
    )
    st.caption(
        f"Archivos: {', '.join(result.files)} · Módulos: "
        f"{', '.join(MODULES.get(m, m) for m in result.modules)}"
    )

    st.markdown("**Explorador de hallazgos**")
    with st.container(border=True):
        cols = st.columns(4, wrap=True)
        file_options = ["Todos"] + sorted({item.file for item in result.findings})
        category_options = ["Todas"] + sorted({item.category for item in result.findings})
        with cols[0]:
            module_filter = st.selectbox(
                "Módulo",
                options=["Todos", *MODULES],
                format_func=lambda key: MODULES.get(key, key),
                key="filter_module",
            )
        with cols[1]:
            file_filter = st.selectbox("Archivo", options=file_options, key="filter_file")
        with cols[2]:
            severity_filter = st.selectbox(
                "Severidad",
                options=["Todas", *SEVERITY_LABELS],
                format_func=lambda key: SEVERITY_LABELS.get(key, key),
                key="filter_severity",
            )
        with cols[3]:
            category_filter = st.selectbox(
                "Categoría", options=category_options, key="filter_category"
            )
        filtered = filter_findings(
            result.findings,
            module=None if module_filter == "Todos" else module_filter,
            file=None if file_filter == "Todos" else file_filter,
            severity=None if severity_filter == "Todas" else severity_filter,
            category=None if category_filter == "Todas" else category_filter,
        )
        _select_finding(filtered, "all", "all_findings_table", "Hallazgos filtrados del análisis")

    st.markdown("**Descargas**")
    stamp = result.generated_at.strftime("%Y%m%d_%H%M%S")
    json_data = build_json_report(result)
    csv_data = build_csv_report(result)
    with st.container(horizontal=True):
        st.download_button(
            "Descargar informe JSON",
            data=json_data.encode("utf-8"),
            file_name=f"informe_auditoria_{stamp}.json",
            mime="application/json",
            icon=":material/download:",
            width="content",
        )
        st.download_button(
            "Descargar informe CSV",
            data=csv_data.encode("utf-8-sig"),
            file_name=f"informe_auditoria_{stamp}.csv",
            mime="text/csv",
            icon=":material/download:",
            width="content",
        )
    st.warning(
        "El análisis es estático: no detecta todos los errores lógicos ni de ejecución."
    )


def _render_ai(result: AnalysisResult) -> None:
    """Muestra el apartado de detección de IA."""
    report = result.ai_report
    if report is None:
        st.info("Este análisis no fue seleccionado.")
        return
    state_label = {
        "indicios": "Indicios observados",
        "sin_indicios": "Sin indicios destacables",
        "insuficiente": "Información insuficiente",
    }.get(report.status, report.status)
    st.badge(state_label, color="blue")
    st.markdown("**Explicación del análisis**")
    st.write(report.explanation)
    st.markdown("**Disponibilidad del clasificador ML**")
    if report.model_available:
        st.badge("Clasificador ML activo", color="green", icon=":material/check_circle:")
    else:
        st.badge("Análisis heurístico activo", color="gray", icon=":material/psychology:")
    st.write(report.model_status)
    st.markdown("**Indicadores heurísticos**")
    if report.indicators:
        for indicator in report.indicators:
            with st.container(border=True):
                st.markdown(f"**{indicator.title}**")
                st.caption(indicator.rule_id)
                st.write(indicator.explanation)
                if indicator.evidence:
                    st.code(indicator.evidence, language="python")
    else:
        st.write("No se identificaron patrones destacables con los umbrales configurados.")
    if report.classification:
        st.info(f"Estimación del modelo: {report.classification}")
    else:
        st.info("No se muestra clasificación: no existe un modelo entrenado y validado.")
    st.warning(report.warning)


def _render_results(result: AnalysisResult) -> None:
    """Muestra los cuatro apartados de resultados."""
    st.subheader("Resultados del análisis")
    summary_tab, ai_tab, errors_tab, practices_tab = st.tabs(
        ["Resumen general", "Detección de IA", "Errores del código", "Malas prácticas"]
    )
    with summary_tab:
        _render_summary(result)
    with ai_tab:
        _render_ai(result)
    with errors_tab:
        filtered = filter_findings(result.findings, module="errors")
        _select_finding(filtered, "errors", "errors_table", "Hallazgos de errores estáticos")
    with practices_tab:
        filtered = filter_findings(result.findings, module="bad_practices")
        _select_finding(
            filtered,
            "practices",
            "practices_table",
            "Hallazgos de malas prácticas de programación",
        )


def main() -> None:
    """Punto de entrada de la interfaz."""
    st.set_page_config(
        page_title="Auditor de código Python",
        page_icon=":material/code:",
        layout="wide",
    )
    _editor_css()
    _render_header()
    with st.sidebar:
        st.markdown("**:material/shield: Auditor de código**")
        st.caption("Prototipo local para laboratorio de análisis estático.")
        model_label, model_color, model_detail = _cached_model_info()
        st.badge(model_label, color=model_color, icon=":material/smart_toy:")
        st.caption(model_detail)
        st.caption(
            "El código del usuario no se ejecuta, no se envía a servicios externos "
            "y se elimina al finalizar el análisis."
        )

    sources = _render_input()
    selected = _render_module_selection()

    analyze = st.button(
        "Analizar código fuente",
        type="primary",
        width="stretch",
        disabled=not sources or not selected,
        icon=":material/play_arrow:",
    )
    if analyze:
        with st.status("Analizando código fuente...", expanded=True) as progress:
            st.write(f"Fuente: {len(sources)} archivo(s)")
            st.write(f"Módulos: {', '.join(MODULES[m] for m in selected)}")
            try:
                result = run_analysis(
                    sources,
                    selected,
                    on_progress=lambda module: progress.write(
                        f"Ejecutando {MODULES[module]}..."
                    ),
                )
            except InputValidationError as exc:
                progress.update(label="Entrada no válida", state="error")
                st.error(str(exc))
                return
            except Exception:
                logger.exception("Error inesperado durante el análisis de código fuente")
                progress.update(label="Error de procesamiento", state="error")
                st.error(
                    "No se pudo completar el análisis. Revise la entrada e inténtelo de nuevo."
                )
                return
            progress.update(label="Análisis finalizado", state="complete")
        st.session_state["analysis_result"] = result

    result = st.session_state.get("analysis_result")
    if isinstance(result, AnalysisResult):
        _render_results(result)
    elif sources:
        st.caption("Seleccione los módulos y pulse «Analizar código fuente».")


if __name__ == "__main__":
    main()
