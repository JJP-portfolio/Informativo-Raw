#!/usr/bin/env python3
"""Helper para /pasquin y /disponibles: filtra, clasifica y estructura artículos.

Usage:
  python3 pasquin_data.py --limit 15                         # Últimas 15
  python3 pasquin_data.py --ids 4509,4507                    # IDs específicos
  python3 pasquin_data.py --limit 15 --json                  # JSON para agente
  python3 pasquin_data.py --limit 15 --enrich                # + enriquecer previews
  python3 pasquin_data.py --limit 15 --section-names generic # LOCALES en vez de ZONA OESTE
"""

import argparse
import json
import os
import re
import sqlite3
import sys
import unicodedata
from datetime import datetime

from informativo_raw.classifier.geo_data import GEO_AR
from informativo_raw.config import DB_PATH, SOURCES, USER_AGENT
from informativo_raw.storage.sqlite_store import SqliteStore
from informativo_raw.pasquin_sections import (
    armar_sections as _armar_sections,
    nombre_seccion as _resolver_nombre_seccion,
    resumir_para_cadena as _resumir_para_cadena,
)
from informativo_raw.filter_engine import (
    es_farandula, es_lifestyle, es_soft_news, es_publinota, es_clickbait,
    es_autoayuda, es_guia_compra_seo, es_policial_domestico,
    es_deporte_importante, es_geopolitica,
    es_femicidio, tiene_cobertura_suficiente, es_agenda,
    cobertura_multifuente,
    es_evento_cultural_relevante, es_junk_title, es_horoscopo, es_clima_forecast,
    es_posible_ia, es_propaganda,
    score_noticiabilidad_comunitaria,
    CABLES_REF_ES, COMUNITARIAS_AR, MAINSTREAM_CONTRASTE,
    SUR_GLOBAL_SOURCES, ZO_OTHER, ZO_STRICT,
    update_source_confidence,
    _extraer_terminos_clave, DEPORTE_ARG_PATTERNS,
    tier_de_fuente, max_por_fuente,
    grupo_economico, max_por_grupo,
    TIER_CABLES, TIER_CABLES_ES, TIER_CABLES_EN,
    TIER_COMUNITARIAS, TIER_ZO, TIER_MAINSTREAM,
    TIER_INFOBAE, TIER_SECUNDARIAS, TIER_FACTCHECK,
    NON_ARGENTINE_SOURCES,
    SQL_URL_EXCLUDE, MIN_PREVIEW_LEN,
    JUNK_LIST_PATTERN,
    detectar_blindspots,
)

# ── Constantes ──────────────────────────────────────────────────────────────

FUENTES_LOCALES = TIER_ZO | TIER_COMUNITARIAS

ZONA_OESTE_SOURCES = TIER_ZO

WEEKDAYS_ES = [
    "lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo",
]
MONTHS_ES = [
    "", "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]

# CLIMA se obtiene del SMN via clima_smn.py, no de noticias.
# Los artículos meteorológicos que sean noticia (ej. "alerta en Córdoba")
# se clasifican como NACIONALES o GENERAL según contexto.

RELIGION_PATTERNS = re.compile(
    r"(beatificación|vaticano|"
    r"pontífice|arzobispo|cardenal|basílica|"
    r"iglesia\s+católica|santoral|"
    r"león\s+1[4x]|papa\s+león|"
    r"\bpapa\b(?!\s+león))",
    re.I,
)

ZONA_OESTE_PARTIDOS = {
    "Moron", "Ituzaingo", "Merlo", "Hurlingham", "Castelar", "Haedo",
    "Villa Tesei", "Libertad", "El Palomar", "Ramos Mejia", "San Justo",
    "La Tablada", "Lomas del Mirador", "Villa Luzuriaga", "Rafael Castillo",
    "Gonzalez Catan", "Isidro Casanova", "Ciudad Evita", "Tapiales",
    "Aldo Bonzi",
}

PAISES_RELEVANTES = re.compile(
    r"(argentina|brasil|chile|uruguay|per[úu]|bolivia|paraguay|"
    r"venezuela|colombia|ecuador|m[ée]xico|cuba|francia|france|"
    r"españa|espana|spain|irlanda|ireland|alemania|italia|reino unido|"
    r"eeuu|estados unidos|united states|\busa\b|"
    r"rusia|russia|ucrania|ukraine|china|jap[óo]n|taiw[áa]n|corea del (?:sur|norte)|"
    r"\biran\b|ir[áa]n|irak|iraq|bagdad|kurdist[áa]n|siria|l[íi]bano|yemen|"
    r"israel|palestina|\bgaza\b|medio oriente|oriente medio|sud[áa]n|"
    r"europa|europe|uni[óo]n europea|european union|otan|\bnato\b|"
    r"latinoam[ée]rica|am[ée]rica latina|latin america|"
    r"\bonu\b|united nations|\bfmi\b|banco mundial|world bank)",
    re.I,
)

ZONA_OESTE_KEYWORDS = re.compile(
    r"(mor[óo]n|ituzaing[óo]|merlo|hurlingham|"
    r"castelar|haedo|villa sarmiento|el palomar|"
    r"villa tesei|william c\. morris|(?:localidad|barrio|estaci[óo]n)\s+de\s+libertad|"
    r"ramos mej[ií]a|san justo|la tablada|"
    r"lomas del mirador|villa luzuriaga|"
    r"rafael castillo|gonz[áa]lez cat[áa]n|"
    r"isidro casanova|ciudad evita|tapiales|aldo bonzi|"
    r"moreno|paso del rey|la reja|"
    r"tres de febrero|caseros|ciudadela|"
    r"general rodr[ií]guez|marcos paz|"
    r"pontevedra|san antonio de padua|"
    r"la matanza|hospital posadas|unlam|"
    r"zona oeste|conurbano oeste)",
    re.I,
)

PROVINCIAL_AMBA_KEYWORDS = re.compile(
    r"(provincia de buenos aires|gobierno bonaerense|"
    r"\bkicillof\b|amba|conurbano|"
    r"la plata|ruta provincial|"
    r"ezpeleta|quilmes|berazategui|florencio varela|avellaneda|"
    r"lomas de zamora|almirante brown|esteban echeverr[íi]a|ezeiza|"
    r"san isidro|vicente l[óo]pez|san fernando|pilar|escobar|z[áa]rate|campana|"
    r"luj[áa]n|mercedes|mar del plata|bah[íi]a blanca|tornquist|olavarr[íi]a|"
    r"tandil|necochea|jun[íi]n|pergamino|san nicol[áa]s|chivilcoy|chascom[úu]s|"
    r"colectivo|tren\b(?!\s+de\s+aragua)|subte|"
    r"general paz|riccheri|panamericana|"
    r"au7|avenida|transporte público|"
    r"administraci[óo]n general de puertos|"
    r"ceamse|absa|aysa|"
    r"\bprovincia\b(?!\s+unidos)|provincial|bonaerense)",
    re.I,
)


def _sin_tildes(texto: str) -> str:
    """Normaliza un texto quitando marcas diacríticas para matching geográfico."""
    if not texto:
        return ""
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", texto)
        if not unicodedata.combining(ch)
    )


_ZONA_OESTE_PARTIDOS_NORM = {_sin_tildes(p).lower() for p in ZONA_OESTE_PARTIDOS}


_PROVINCIAS_INTERIOR = sorted(
    (
        _sin_tildes(nombre)
        for nombre in GEO_AR["provincias"]
        if nombre not in {"Buenos Aires", "CABA"}
    ),
    key=len,
    reverse=True,
)
PROVINCIAS_INTERIOR_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(p) for p in _PROVINCIAS_INTERIOR) + r")\b",
    re.I,
)
_CALLE_PREFIX_END_RE = re.compile(
    r"\b(?:av\.?|avenida|calle|boulevard|blvd\.?|bv\.?|diag\.?|diagonal|"
    r"pje\.?|pasaje|plaza|parque|paseo)\s+$",
    re.I,
)
_PBA_ANCHOR_RE = re.compile(
    r"(provincia de buenos aires|gobierno bonaerense|\bkicillof\b|\bamba\b|"
    r"\bconurbano\b|\bla plata\b|\bbonaerense\b|\bceamse\b|\babsa\b|\baysa\b|"
    r"quilmes|berazategui|florencio varela|avellaneda|lomas de zamora|"
    r"almirante brown|esteban echeverria|ezeiza|san isidro|vicente lopez|"
    r"san fernando|pilar|escobar|zarate|campana|lujan|mar del plata|"
    r"bahia blanca|olavarria|tandil|necochea|junin|pergamino|san nicolas|"
    r"chivilcoy|chascomus|tornquist|ezpeleta|general paz|riccheri|panamericana)",
    re.I,
)
_SENALES_VECINALES_ZO_RE = re.compile(
    r"\b(?:comedor(?:es)?|escuela(?:s)?|hospital(?:es)?|cooperativa(?:s)?|"
    r"asamblea(?:s)?|vecin[oa]s|trabajador(?:es|as)|paro(?:s)?|protesta(?:s)?|"
    r"tarifa(?:s)?|aumento(?:s)?|concejo\s+deliberante|obras?|tren(?:es)?|"
    r"colectivo(?:s)?|seguridad\s+vial|inundaci[óo]n(?:es)?|barrio(?:s)?|"
    r"municipio(?:s)?|salud|educaci[óo]n)\b",
    re.I,
)


def _menciona_provincia_interior(texto: str) -> bool:
    """Detecta provincias del interior evitando calles/avenidas homónimas."""
    norm = _sin_tildes(texto)
    for match in PROVINCIAS_INTERIOR_RE.finditer(norm):
        prefijo = norm[max(0, match.start() - 24):match.start()]
        if _CALLE_PREFIX_END_RE.search(prefijo):
            continue
        return True
    return False


def _es_provincial_amba(texto: str) -> bool:
    """True si refiere a PBA/AMBA y no a otra provincia sin ancla bonaerense."""
    if not PROVINCIAL_AMBA_KEYWORDS.search(texto):
        return False
    norm = _sin_tildes(texto)
    if _menciona_provincia_interior(texto) and not _PBA_ANCHOR_RE.search(norm):
        return False
    return True

CIENCIA_DUDOSA_PATTERNS = re.compile(
    r"(spacex|nasa|bitcoin|cripto|blockchain|"
    r"inteligencia\s+artificial.*\b(nueva|revolucion|increíble|inesperado)\b)",
    re.I,
)

from informativo_raw.publisher.formatear_utils import SECTION_ORDER, SECTION_EMOJIS
from informativo_raw.publisher.formatear_utils import (
    _limpiar_preview,
    _normalizar_texto,
    _normalizar_titulo,
    _truncar_preview,
)
from informativo_raw.hitl import HitlStore

SECTION_NAMES_MAP = {
    "specific": {
        "NACIONALES": "NACIONALES",
        "PROVINCIAL_AMBA": "PROVINCIAL / AMBA",
        "INTERNACIONALES": "INTERNACIONALES",
        "ZONA OESTE": "ZONA OESTE",
        "DEPORTES": "DEPORTES",
        "VERIFICACION": "VERIFICACION",
        "GENERAL": "GENERAL",
    },
    "generic": {
        "NACIONALES": "NACIONALES",
        "PROVINCIAL_AMBA": "PROVINCIAL",
        "INTERNACIONALES": "INTERNACIONALES",
        "ZONA OESTE": "LOCALES",
        "DEPORTES": "DEPORTES",
        "VERIFICACION": "VERIFICACION",
        "GENERAL": "GENERAL",
    },
}

# ── Funciones de filtrado y clasificación ───────────────────────────────────

def formato_fecha_es(dt: datetime) -> str:
    wd = WEEKDAYS_ES[dt.weekday()]
    return f"{wd}, {dt.day} de {MONTHS_ES[dt.month]} de {dt.year}"


def _texto_articulo(articulo: dict) -> str:
    t = _normalizar_titulo(articulo.get("title") or "")
    p = _normalizar_texto(articulo.get("preview") or "").strip()
    return f"{t} {p}"


def es_religion(articulo: dict) -> bool:
    return bool(RELIGION_PATTERNS.search(_texto_articulo(articulo)))


def es_ciencia_dudosa(articulo: dict) -> bool:
    if not CIENCIA_DUDOSA_PATTERNS.search(_texto_articulo(articulo)):
        return False
    source = articulo.get("source", "").upper()
    if source in TIER_CABLES or source in TIER_MAINSTREAM:
        return False
    if source in TIER_COMUNITARIAS:
        return False
    return True


def _cruzar_con_factchecks(articulo: dict) -> list[dict]:
    """Busca fact-checks de Chequeado que matcheen con este artículo.
    Requiere al menos 2 keywords coincidentes para reducir falsos positivos."""
    terminos = _extraer_terminos_clave(articulo.get("title", ""))
    if len(terminos) < 2:
        return []

    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            # CASE WHEN suma explícitamente 1 por cada término que matchea
            casos = " + ".join(
                "(CASE WHEN title LIKE ? OR claim LIKE ? THEN 1 ELSE 0 END)"
                for _ in terminos
            )
            params = []
            for t in terminos:
                params.extend([f"%{t}%", f"%{t}%"])
            cur = conn.execute(
                f"SELECT * FROM factchecks WHERE ({casos}) >= 2 ORDER BY scraped_at DESC LIMIT 3",
                params,
            )
            return [dict(row) for row in cur.fetchall()]
    except Exception:
        return []


def _motivo_descarte(articulo: dict, check_femicidio: bool = True) -> str | None:
    """Devuelve el motivo de descarte editorial o None si el artículo es válido.

    Anota flags laterales (_posible_ia, _propaganda, _desmentido, _chequeado_ref,
    _cobertura_extra, _femicidio, _deporte) sobre `articulo`.
    """
    titulo = _normalizar_titulo(articulo.get("title") or "")
    preview = _normalizar_texto(articulo.get("preview") or "").strip()
    source = articulo.get("source", "").upper()

    # ── Filtros de título ──
    if es_junk_title(articulo):
        return "titulo_invalido_o_truncado"
    if re.search(r"(?:\.\.\.|…|\[\.\.\.\]|\[\u2026\]|The post\b)", titulo, re.I):
        return "titulo_invalido_o_truncado"
    if re.search(r"no disponible sin conexión", titulo, re.I):
        return "titulo_invalido_o_truncado"
    if re.search(
        r"^(?:declaraci[oó]n del justicialismo|conflicto en medio oriente|"
        r"conferencia de prensa|comunicado oficial)$",
        titulo.strip(),
        re.I,
    ):
        return "titulo_invalido_o_truncado"
    # Extractores que pegan volanta+titular ("DonetskRusia ...", "gestiónEn medio ...").
    if re.search(r"[a-záéíóúñ]{3,}[A-ZÁÉÍÓÚÑ][a-záéíóúñ]{2,}", titulo):
        return "titulo_invalido_o_truncado"
    if re.search(r"[a-záéíóúñ]{4,}(?:En|El|La|Los|Las|Un|Una|De|Del|Por|Con|Sin)\s", titulo):
        return "titulo_invalido_o_truncado"
    if re.search(r"\b(?:en|de)\s+\d+(?:\s+años?)?$", titulo, re.I):
        return "titulo_invalido_o_truncado"

    if es_horoscopo(articulo) or es_clima_forecast(articulo):
        return "horoscopo_o_clima"

    if not preview and JUNK_LIST_PATTERN.search(titulo):
        return "titulo_invalido_o_truncado"
    # Columna de opinión autoral pura ("Autor: 'Cita' — En su editorial...")
    if re.match(
        r"^[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+){1,3}:\s*[“\"«]",
        titulo,
    ) and re.search(r"\b(?:en su editorial|columna de opini[óo]n|en su columna)\b", preview, re.I):
        return "otros_filtros_editoriales"
    if re.search(r"no disponible sin conexión", preview, re.I):
        return "sin_preview"
    # Validar post-limpieza (quita pie Yoast, datelines y firmas vacías) para feeds WordPress legítimos.
    preview_limpio = _limpiar_preview(preview)
    if not preview_limpio:
        return "sin_preview"
    if re.search(r"(?:The post\b|\[\.\.\.\]|\[\u2026\])", preview_limpio, re.I):
        return "otros_filtros_editoriales"
    # 60+ chars sin oración completa = preview truncado o cabecera sin punto.
    if len(preview_limpio) >= 60 and not _truncar_preview(preview_limpio, 1100):
        return "otros_filtros_editoriales"
    preview = preview_limpio
    # Dateline suelto sin copete
    if re.fullmatch(
        r"[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ .,'-]{1,40}\s+\d{1,2}\s+\w+\.?"
        r"\s+\([A-ZÁÉÍÓÚÑa-záéíóúñ\s.]{2,25}\)\s*[-–—]?",
        preview.strip(),
        re.I,
    ):
        return "sin_preview"
    # Firma aislada sin copete
    if re.fullmatch(
        r"(?:[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ'’-]+(?:\s+|$)){2,4}",
        preview.strip(),
    ):
        return "sin_preview"
    if re.search(
        r"(?:enjoy the videos and music you love|share original content|"
        r"subscribe to our channel|watch the latest videos)",
        preview,
        re.I,
    ):
        return "otros_filtros_editoriales"

    # Descartar cables que llegan íntegramente en inglés.
    if re.search(
        r"\b(?:explains|responsibility|humanitarian situation|"
        r"backed the|intention to help|safety of|vital supplies)\b",
        f"{titulo} {preview}",
        re.I,
    ) and not re.search(
        r"\b(?:el|la|los|las|de|del|que|con|para|por|una|un|"
        r"presidente|gobierno|rusia|ucrania|argentina)\b",
        f"{titulo} {preview}",
        re.I,
    ):
        return "otros_filtros_editoriales"

    if source not in ZONA_OESTE_SOURCES and source not in TIER_FACTCHECK \
       and source not in TIER_CABLES_ES:
        texto = f"{titulo} {preview}"
        if not re.search(
            r"[ñáéíóúü¿¡]|"
            r"\b(?:del|los|las|con|para|por|que|como|pero|"
            r"más|sin|entre|sobre|tras|durante|mediante|"
            r"gobierno|presidente|ministr[oa]|aumento|jubilad[oa]|"
            r"argentina|argentino|naci[óo]n|pa[ií]s|buenos\s+aires|"
            r"\w+ción\b|\w+dad\b|\w+miento\b|\w+mente\b)\b",
            texto, re.I):
            return "otros_filtros_editoriales"

    if source in (TIER_CABLES - {"NA"}) | TIER_SECUNDARIAS:
        texto = f"{titulo} {preview}"
        if not PAISES_RELEVANTES.search(texto) and not es_geopolitica(articulo):
            return "otros_filtros_editoriales"

    # Europa Press: solo política/conflicto (fallback por contenido sin IPTC).
    if source == "EUROPAPRESS":
        cls = _parse_classification(articulo)
        categoria = _sin_tildes(cls.get("topic", {}).get("categoria") or "").lower()
        if not any(k in categoria for k in ["politica", "geopolitica", "conflicto"]):
            if not PAISES_RELEVANTES.search(texto) and not es_geopolitica(articulo):
                return "otros_filtros_editoriales"

    # ── Filtros editoriales por categoría ──
    if es_autoayuda(articulo):
        return "autoayuda"
    if es_guia_compra_seo(articulo):
        return "guia_compra_seo"
    if es_policial_domestico(articulo):
        return "policial_domestico"
    # Lifestyle: ZO pasa solo con señal vecinal.
    if es_lifestyle(articulo):
        if source not in TIER_ZO or not _SENALES_VECINALES_ZO_RE.search(f"{titulo} {preview}"):
            return "farandula_o_lifestyle"
    if es_soft_news(articulo):
        return "soft_news"
    if es_publinota(articulo):
        return "publinota"
    if es_agenda(articulo):
        return "agenda_promocional"
    if es_clickbait(articulo) and source not in TIER_CABLES \
       and source not in TIER_MAINSTREAM:
        return "clickbait"
    if es_farandula(articulo):
        return "farandula_o_lifestyle"
    if es_religion(articulo) and source not in TIER_CABLES \
       and source not in TIER_MAINSTREAM:
        return "otros_filtros_editoriales"
    if es_ciencia_dudosa(articulo):
        return "otros_filtros_editoriales"

    # ── IA y propaganda (propaganda marca, no descarta) ──
    if source not in TIER_ZO:
        ia_score = es_posible_ia(articulo)
        if ia_score >= 0.6 and source not in (TIER_CABLES | TIER_MAINSTREAM | TIER_COMUNITARIAS | TIER_FACTCHECK):
            return "otros_filtros_editoriales"
        if ia_score >= 0.4:
            articulo["_posible_ia"] = ia_score

    tecnicas = es_propaganda(articulo)
    if tecnicas:
        articulo["_propaganda"] = tecnicas

    # ── Cruce con fact-checks de Chequeado ──
    factchecks = _cruzar_con_factchecks(articulo)
    for fc in factchecks:
        verdict = (fc.get("verdict") or "").lower()
        if verdict in ("falso", "insostenible"):
            articulo["_desmentido"] = fc
            break
        articulo["_chequeado_ref"] = fc

    # ── Cobertura multi-fuente (fuentes de baja confianza) ──
    pasa_cobertura, fuentes_extra = cobertura_multifuente(articulo)
    if not pasa_cobertura:
        return "otros_filtros_editoriales"
    if fuentes_extra:
        articulo["_cobertura_extra"] = fuentes_extra

    # ── Femicidio: requiere cobertura suficiente (≥4 medios) ──
    if es_femicidio(articulo) and check_femicidio:
        if not tiene_cobertura_suficiente(articulo, min_medios=4):
            return "otros_filtros_editoriales"
        articulo["_femicidio"] = True

    # ── Eventos culturales: solo artistas relevantes (excepto ZO) ──
    texto = _texto_articulo(articulo)
    if source not in TIER_ZO:
        es_cultural = any(k in texto for k in [
            "concierto", "show", "recital", "festival", "toca", "banda",
            "música", "artista", "cantante",
        ])
        if es_cultural and not es_evento_cultural_relevante(articulo):
            return "otros_filtros_editoriales"

    # ── Deportes: solo con importancia argentina (excepto ZO) ──
    cls_topic = (_parse_classification(articulo).get("topic", {}).get("categoria") or "").lower()
    url_str = (articulo.get("url") or "").lower()
    texto_low = texto.lower()
    es_contexto_deportivo = (
        any(k in texto_low for k in [
            "fútbol", "futbol", "deporte", "partido", "campeón", "gol",
            "tenis", "atp finals", "grand slam", "liga de naciones",
            "seleccionador", "champions league", "premier league",
            "bundesliga", "serie a", "nba", "nfl", "motogp",
        ])
        or bool(re.search(r"/(?:deportes?|sports?|tenis|futbol)/", url_str))
        or "deporte" in cls_topic
        or "deporte" in (articulo.get("category") or "").lower()
        or bool(DEPORTE_ARG_PATTERNS.search(texto))
    )
    if source not in TIER_ZO and es_contexto_deportivo:
        if not es_deporte_importante(articulo):
            return "otros_filtros_editoriales"
        articulo["_deporte"] = True
        articulo.pop("_propaganda", None)

    # ── Preview mínimo obligatorio ──
    if preview != "Contenido pendiente de enriquecimiento." and len(preview) < 50:
        return "sin_preview"
    if source not in TIER_FACTCHECK \
       and source not in TIER_CABLES \
       and source not in TIER_MAINSTREAM and source not in TIER_ZO \
       and source not in TIER_COMUNITARIAS:
        if len(preview) < MIN_PREVIEW_LEN:
            return "sin_preview"

    return None


def es_articulo_valido(articulo: dict, check_femicidio: bool = True) -> bool:
    return _motivo_descarte(articulo, check_femicidio=check_femicidio) is None


def _parse_classification(articulo: dict) -> dict:
    raw = articulo.get("classification", "{}")
    if isinstance(raw, dict):
        return raw
    if not raw or raw.strip() == "{}":
        return {}
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return {}


def clasificar_articulo(articulo: dict) -> str:
    raw_source = articulo.get("source", "").upper()
    source = raw_source.split(",")[0].strip()
    texto = _texto_articulo(articulo)
    titulo = _normalizar_titulo(articulo.get("title") or "")

    # ── 1. Flags de contenido directo (universales) ──
    if articulo.get("_deporte"):
        return "DEPORTES"

    if source in TIER_FACTCHECK:
        return "VERIFICACION"

    # ── 2. Contenido: clasificar por texto, no por fuente ──

    # 2. Zona Oeste: fuentes argentinas que mencionen municipios de Zona Oeste
    if source not in NON_ARGENTINE_SOURCES and (
        ZONA_OESTE_KEYWORDS.search(titulo)
        or (source in ZONA_OESTE_SOURCES and ZONA_OESTE_KEYWORDS.search(texto))
    ):
        return "ZONA OESTE"

    if source == "NA" and re.search(r"\bargentin", titulo, re.I):
        return "NACIONALES"

    # Una noticia cuyo titular está centrado en otro país no debe caer en
    # NACIONALES solo porque el copete mencione a una figura argentina.
    _MARCADORES_NACIONALES = (
        r"\b(argentina|argentino|gobierno nacional|casa rosada|"
        r"congreso de la naci[óo]n|presupuesto nacional|ley de bases|"
        r"dnu\b|banco central|indec\b|paro nacional|\buba\b|"
        r"ministerio de (?:capital humano|econom[íi]a|salud|seguridad|defensa|justicia)|"
        r"villarruel|kicillof|caputo|bullrich|francos|adorni|quirno|"
        r"sturzenegger|petri|c[úu]neo libarona|canciller[íi]a|"
        r"corte suprema|comodoro py|cgt\b|cta\b|ate\b|anses\b|afip\b|arca\b|pami\b)\b"
    )
    if (
        PAISES_RELEVANTES.search(titulo)
        and not re.search(_MARCADORES_NACIONALES, titulo, re.I)
        and not _menciona_provincia_interior(titulo)
    ):
        return "INTERNACIONALES"

    # 2b. Nacional: menciones a entidades argentinas específicas o provincias del interior
    if (
        re.search(
            r"\b(argentina|argentino|gobierno nacional|casa rosada|"
            r"congreso de la naci[óo]n|presupuesto nacional|"
            r"ley de bases|dnu\b|banco central|"
            r"indec\b|paro nacional|\buba\b|"
            r"ministerio de (?:capital humano|econom[íi]a|salud|seguridad|defensa|justicia)|"
            r"presidente\s+argentino|presidente\s+de\s+argentina|"
            r"inflaci[óo]n|d[óo]lar|tipo de cambio|"
            r"milei|villarruel|caputo|bullrich|francos|adorni|quirno|"
            r"sturzenegger|petri|c[úu]neo libarona|canciller[íi]a|"
            r"corte suprema|comodoro py|cgt\b|cta\b|anses\b|afip\b|arca\b|pami\b|"
            r"universidad(?:es)?\s+(?:públicas|nacionales)|"
            r"marcha federal|ley de financiamiento universitario)\b",
            texto,
            re.I,
        )
        or (
            _menciona_provincia_interior(texto)
            and not (
                _PBA_ANCHOR_RE.search(_sin_tildes(titulo))
                and not _menciona_provincia_interior(titulo)
            )
        )
    ):
        return "NACIONALES"

    # 2c. Provincial / AMBA (antes de internacional en cuerpo para que notas
    # del Conurbano no caigan en INTERNACIONALES por menciones secundarias)
    if _es_provincial_amba(texto) and not PAISES_RELEVANTES.search(titulo):
        return "PROVINCIAL_AMBA"

    # 2d. Internacional (incluye geopolítica y secciones /mundo/ de diarios)
    url_low = (articulo.get("url") or "").lower()
    if (
        PAISES_RELEVANTES.search(texto)
        or es_geopolitica(articulo)
        or any(seg in url_low for seg in ("/mundo/", "/internacional/", "/new-york-times-international"))
    ):
        return "INTERNACIONALES"

    if _es_provincial_amba(texto):
        return "PROVINCIAL_AMBA"

    if source == "NA":
        return "NACIONALES"

    # ── 3. Clasificación por IPTC / geodatos (fallback) ──
    cls = _parse_classification(articulo)
    categoria = (cls.get("topic", {}).get("categoria") or "").lower()

    if "geopolítica" in categoria and es_geopolitica(articulo):
        return "INTERNACIONALES"

    geo = cls.get("geo", {})
    partido = _sin_tildes((geo.get("partido") or geo.get("localidad") or "").strip()).lower()

    if partido in _ZONA_OESTE_PARTIDOS_NORM:
        return "ZONA OESTE"

    # ── 4. Fallback por fuente (solo si el contenido no clasificó) ──
    if source in ZONA_OESTE_SOURCES:
        if ZONA_OESTE_KEYWORDS.search(texto):
            return "ZONA OESTE"
        # Fuente ZO sin contenido ZO → PROVINCIAL_AMBA
        if _es_provincial_amba(texto):
            return "PROVINCIAL_AMBA"

    if source in TIER_CABLES:
        return "INTERNACIONALES"

    if source in NON_ARGENTINE_SOURCES:
        return "INTERNACIONALES"

    if source in SOURCES:
        return "NACIONALES"

    return "GENERAL"


# ── Enriquecimiento de previews ────────────────────────────────────────────

def _needs_preview_enrichment(a: dict) -> bool:
    raw = (a.get("preview") or "").strip()
    cleaned = _limpiar_preview(raw)
    if not cleaned or len(cleaned) < 100:
        return True
    if not _truncar_preview(cleaned, 1100):
        return True
    if len(raw) >= 490 and not raw.endswith((".", "!", "?", "…")):
        return True
    return False


def enrich_articles_previews(articles: list[dict], timeout: int = 15) -> list[dict]:
    """Enriquece previews vacíos, cortos o truncados (HTTP + fallback Fuentes de Fuentes)."""
    needs_enrich = [a for a in articles if _needs_preview_enrichment(a)]
    if not needs_enrich:
        return articles

    ids_to_enrich = [a["id"] for a in needs_enrich]
    enriched_map: dict[int, str] = {}

    try:
        import informativo_raw.preview_enricher as preview_enricher
        preview_enricher.DB_PATH = DB_PATH
        enriched = preview_enricher.enrich_articles(
            ids_to_enrich, timeout=timeout, force_incomplete=True,
        )
        enriched_map = {aid: text for aid, text in enriched.items()}
    except Exception as e:
        print(f"  ⚠ Enrichment HTTP falló: {e}", file=sys.stderr)

    ok = 0
    fail = 0
    still_missing: list[dict] = []
    for a in articles:
        aid = a["id"]
        if aid in enriched_map and enriched_map[aid]:
            preview = _limpiar_preview_enriquecido(
                a.get("title", ""), enriched_map[aid],
            )
            if preview and _truncar_preview(preview, 1100):
                a["preview"] = preview
                ok += 1
            else:
                still_missing.append(a)
        elif aid in ids_to_enrich:
            still_missing.append(a)

    # Nivel 2: Fallback cross-source ("Fuentes de Fuentes" — preview_matcher.py)
    if still_missing:
        try:
            from informativo_raw.sources.preview_matcher import buscar_match_en_db
            with sqlite3.connect(DB_PATH) as conn:
                cur = conn.cursor()
                for a in still_missing:
                    matched = buscar_match_en_db(
                        cur,
                        a.get("title", ""),
                        a["id"],
                        a.get("source", ""),
                        days_window=3,
                        min_preview_len=100,
                        min_score=0.30,
                    )
                    if matched:
                        cleaned_match = _limpiar_preview_enriquecido(a.get("title", ""), matched)
                        if cleaned_match and _truncar_preview(cleaned_match, 1100):
                            a["preview"] = cleaned_match
                            ok += 1
                            continue
                    fail += 1
        except Exception as e:
            print(f"  ⚠ Cross-source preview matcher falló: {e}", file=sys.stderr)
            fail += len(still_missing)

    if needs_enrich:
        print(f"  ℹ Enrich: {ok}/{len(ids_to_enrich)} ok, {fail} fallaron", file=sys.stderr)
        if fail > 0:
            fallaron = [
                f"ID {a['id']} ({a.get('source','?')})"
                for a in needs_enrich
                if _needs_preview_enrichment(a)
            ]
            if fallaron:
                print(f"     Sin preview válido: {', '.join(fallaron)}", file=sys.stderr)

    return articles


def _limpiar_preview_enriquecido(titulo: str, preview: str) -> str:
    """Quita artefactos conocidos del extractor antes de validar/publicar."""
    texto = _limpiar_preview(_normalizar_texto(preview or "")).strip()
    texto = re.sub(r"\s*No disponible sin conexión\.?\s*$", "", texto, flags=re.I)
    titulo_limpio = _normalizar_titulo(titulo or "").strip()
    if titulo_limpio and texto.casefold().startswith(titulo_limpio.casefold()):
        resto = texto[len(titulo_limpio):].lstrip(" \t:;,-—–.")
        if resto:
            texto = resto
    return texto.strip()


def diagnosticar_descartes(articles: list[dict]) -> dict[str, int]:
    """Contabiliza el motivo principal de descarte para artículos inválidos."""
    counts: dict[str, int] = {}
    for articulo in articles:
        reason = _motivo_descarte(dict(articulo))
        if reason is not None:
            counts[reason] = counts.get(reason, 0) + 1
    return counts


# ── Dry-run / Expand / Review ──────────────────────────────────────────

SECCION_NOMBRES = {
    "NACIONALES": "NACIONALES",
    "PROVINCIAL_AMBA": "PROVINCIAL / AMBA",
    "INTERNACIONALES": "INTERNACIONALES",
    "ZONA OESTE": "ZONA OESTE",
    "DEPORTES": "DEPORTES",
    "VERIFICACION": "VERIFICACION",
    "GENERAL": "GENERAL",
}


def _do_expand(aid: int):
    """Muestra detalle completo de un artículo: DB + fetch URL para el body."""
    arts = fetch_articles_by_ids([aid])
    if not arts:
        print(f"❌ Artículo ID {aid} no encontrado.", file=sys.stderr)
        sys.exit(1)
    a = arts[0]
    sec = clasificar_articulo(a)
    cls = _parse_classification(a)
    categoria = cls.get("topic", {}).get("categoria", "")
    subcategoria = cls.get("topic", {}).get("subcategoria", "")

    print(f"{'─' * 56}")
    print(f"📖 EXPANDIR — Artículo ID {aid}")
    print(f"{'─' * 56}")
    print(f"  ID:       {a['id']}")
    print(f"  Fuente:   {a.get('source', '?')}")
    print(f"  Fecha:    {a.get('published_at') or a.get('scraped_at', '?')}")
    print(f"  URL:      {a.get('url', '?')}")
    print(f"  IPTC:     {categoria}{' > ' + subcategoria if subcategoria else ''}")
    print(f"  Sección:  {SECTION_EMOJIS.get(sec, '')} {sec}")
    print(f"  Título:   {a.get('title', '').strip()}")
    preview = (a.get("preview") or "").strip()
    if preview:
        print(f"{'─' * 56}")
        print(f"  COPETE:")
        print(f"  {preview}")
    print(f"{'─' * 56}")
    print(f"  CUERPO COMPLETO (fetch desde URL):")

    try:
        import requests

        headers = {
            "User-Agent": USER_AGENT
        }
        resp = requests.get(a["url"], headers=headers, timeout=15)
        resp.raise_for_status()
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        body = soup.find("article") or soup.find("main") or soup.find("body")
        if body:
            textos = body.get_text(separator="\n", strip=True)
        else:
            textos = soup.get_text(separator="\n", strip=True)
        lineas = [l.strip() for l in textos.split("\n") if l.strip()]
        print(f"  {lineas[0][:200]}" if lineas else "  (sin contenido)")
        if len(lineas) > 1:
            print(f"  {lineas[1][:200]}" if len(lineas) > 1 else "")
        if len(lineas) > 2:
            print(f"  {lineas[2][:200]}" if len(lineas) > 2 else "")
        if len(lineas) > 3:
            print(f"  … ({len(lineas)} líneas totales)")
    except Exception as e:
        print(f"  ⚠ No se pudo obtener el cuerpo: {e}")

    print(f"{'─' * 56}")


def _do_dry_run(articles: list[dict], raw_count: int):
    """Muestra lista de candidatos agrupada por sección."""
    agrupados: dict[str, list[dict]] = {}
    for a in articles:
        sec = clasificar_articulo(a)
        agrupados.setdefault(sec, []).append(a)

    total_filtrados = len(articles)
    print(f"{'─' * 50}")
    print(f"📋 DRY RUN — {total_filtrados} artículos candidatos (de {raw_count} raw)")
    print(f"{'─' * 50}")

    for sec in SECTION_ORDER:
        if sec not in agrupados:
            continue
        arts = agrupados[sec]
        emoji = SECTION_EMOJIS.get(sec, "")
        nombre = SECCION_NOMBRES.get(sec, sec)
        print(f"\n{emoji} {nombre} ({len(arts)})")
        print(f"{'─' * 40}")
        for a in arts:
            aid = a["id"]
            source = a.get("source", "?")
            cls = _parse_classification(a)
            cat = cls.get("topic", {}).get("categoria", "")
            titulo = (a.get("title") or "").strip()[:95]
            preview = (a.get("preview") or "").strip()
            advertencias = []
            if not preview or len(preview) < 30:
                advertencias.append("⚠ preview_corto")
            print(f"  ID {aid:<5} {source:<12} {cat:<14} {titulo}")
            if preview:
                print(f"        ↓ {preview[:120]}")
            if advertencias:
                print(f"        {' '.join(advertencias)}")
        print()

    print(f"{'─' * 50}")
    ids_str = ",".join(str(a["id"]) for a in articles)
    print(f"📝 Para generar con selección manual:")
    print(f"   python3 pasquin_data.py --ids {ids_str} --enrich | formatear_pasquin.py")
    print(f"\n📝 Para expandir un artículo:")
    print(f"   python3 pasquin_data.py --expand ID")
    print(f"\n📝 Para modo interactivo:")
    print(f"   python3 pasquin_data.py --review --limit {len(articles)}")
    print(f"{'─' * 50}")


def _do_review(
    articles: list[dict], hitl: HitlStore, run_id: str, batch: bool = False,
) -> list[int]:
    """Modo interactivo: pregunta artículo por artículo. Lee de stdin, escribe a stderr."""
    agrupados: dict[str, list[dict]] = {}
    for a in articles:
        sec = clasificar_articulo(a)
        agrupados.setdefault(sec, []).append(a)

    seleccionados: list[int] = []
    decisiones = hitl.decisions(run_id)

    print("", file=sys.stderr)
    print("📋 REVISIÓN — Seleccioná los artículos a incluir:", file=sys.stderr)
    print("   [y] sí    [N] no    [q] salir", file=sys.stderr)
    print("", file=sys.stderr)

    if batch:
        pendientes = []
        for sec in SECTION_ORDER:
            if sec not in agrupados:
                continue
            emoji = SECTION_EMOJIS.get(sec, "")
            nombre = SECCION_NOMBRES.get(sec, sec)
            print(f"{emoji} {nombre}", file=sys.stderr)
            for a in agrupados[sec]:
                aid = a["id"]
                if aid in decisiones:
                    estado = decisiones[aid]["decision"]
                    print(f"  [{estado}] ID {aid} | {a.get('title', '').strip()[:90]}", file=sys.stderr)
                    continue
                pendientes.append(a)
                preview = (a.get("preview") or "").strip()
                print(f"  [?] ID {aid} | {a.get('title', '').strip()[:90]}", file=sys.stderr)
                if preview:
                    print(f"      ↓ {preview[:120]}", file=sys.stderr)
        if pendientes:
            print(
                "\nDecisiones en el orden mostrado (ej: y,n,y): ",
                end="", file=sys.stderr, flush=True,
            )
            respuestas = input().strip().lower().replace(" ", "").split(",")
            if len(respuestas) == 1 and len(respuestas[0]) == len(pendientes):
                respuestas = list(respuestas[0])
            if len(respuestas) != len(pendientes):
                print(
                    f"  → Se esperaban {len(pendientes)} decisiones.",
                    file=sys.stderr,
                )
                return []
            for article, respuesta in zip(pendientes, respuestas):
                if respuesta == "q":
                    print("  → Revisión cancelada.", file=sys.stderr)
                    return []
                decision = "include" if respuesta == "y" else "omit"
                hitl.record_decision(run_id, article["id"], decision)
                if decision == "include":
                    seleccionados.append(article["id"])
        seleccionados.extend(
            aid for aid, item in decisiones.items()
            if item["decision"] == "include" and aid not in seleccionados
        )
        print(f"\n✓ Seleccionados: {len(seleccionados)} artículos", file=sys.stderr)
        return seleccionados

    for sec in SECTION_ORDER:
        if sec not in agrupados:
            continue
        arts = agrupados[sec]
        emoji = SECTION_EMOJIS.get(sec, "")
        nombre = SECCION_NOMBRES.get(sec, sec)
        print(f"\n{emoji} {nombre} ({len(arts)})", file=sys.stderr)

        for a in arts:
            aid = a["id"]
            if aid in decisiones:
                if decisiones[aid]["decision"] == "include":
                    seleccionados.append(aid)
                continue
            source = a.get("source", "?")
            titulo = (a.get("title") or "").strip()[:90]
            preview = (a.get("preview") or "").strip()
            print(f"\n  ID {aid} | {source} | {titulo}", file=sys.stderr)
            if preview:
                print(f"  ↓ {preview[:150]}", file=sys.stderr)
            print("  ¿Incluir? [y/N/q] ", end="", file=sys.stderr, flush=True)
            respuesta = input().strip().lower()
            if respuesta == "q":
                print("  → Revisión cancelada.", file=sys.stderr)
                break
            if respuesta == "y":
                seleccionados.append(aid)
                hitl.record_decision(run_id, aid, "include")
                print("  → ✓ Incluido", file=sys.stderr)
            else:
                hitl.record_decision(run_id, aid, "omit")
                print("  → ✗ Omitido", file=sys.stderr)
        else:
            continue
        break

    print(f"\n✓ Seleccionados: {len(seleccionados)} artículos", file=sys.stderr)
    return seleccionados


# ── Acceso a datos ──────────────────────────────────────────────────────────

def fetch_articles_by_ids(ids: list[int]) -> list[dict]:
    placeholders = ",".join("?" * len(ids))
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            f"SELECT * FROM articles WHERE id IN ({placeholders}) ORDER BY scraped_at DESC",
            ids,
        )
        return [dict(row) for row in cur.fetchall()]


COMMUNITY_SOURCES = TIER_COMUNITARIAS | TIER_ZO


def _seleccion_diversa(articles: list[dict], cupo: int) -> list[dict]:
    from informativo_raw.pasquin_selection import _seleccion_diversa as select
    return select(articles, cupo)


def fetch_latest_articles(limit: int, exclude_ids: set[int] | None = None,
                          ref_date: str | None = None,
                          alt_first: bool = False,
                          allow_enrichment_candidates: bool = False,
                          perfil: str = "comunitario",
                          days: int | None = None) -> list[dict]:
    from informativo_raw.pasquin_selection import fetch_latest_articles as fetch
    return fetch(
        limit, exclude_ids=exclude_ids, ref_date=ref_date, alt_first=alt_first,
        article_validator=es_articulo_valido,
        allow_enrichment_candidates=allow_enrichment_candidates,
        perfil=perfil,
        days=days,
    )



# ── Marcado de transparencia (tier label) ─────────────────────────────────────

TIER_LABELS = {
    1: "🏛️ Cable",
    2: "✅ Fact-check",
    3: "📢 Comunitaria",
    4: "📰 Mainstream",
    5: "🔹 Infobae",
    6: "🔸 Secundaria",
    9: "📌 General",
}


def get_tier_label(source_key: str) -> str:
    """Devuelve la etiqueta de transparencia para una fuente (o cluster de fuentes)."""
    primary = (source_key or "").split(",")[0].strip()
    tier = tier_de_fuente(primary)
    return TIER_LABELS.get(tier, "")


# ── Armado de estructura ────────────────────────────────────────────────────

def armar_sections(articles: list[dict], section_mode: str = "generic",
                   section_override: dict[str, str] | None = None) -> dict:
    return _armar_sections(
        articles,
        section_mode,
        section_override,
        section_order=SECTION_ORDER,
        classifier=clasificar_articulo,
    )


def resumir_para_cadena(sections: dict) -> list[str]:
    return _resumir_para_cadena(sections)


def _do_coverage_report(articles: list[dict], as_json: bool = False):
    from informativo_raw.pasquin_reports import _do_coverage_report as report
    return report(articles, as_json=as_json)


def _do_quality_report(store: SqliteStore, hours: int = 72, as_json: bool = False):
    from informativo_raw.pasquin_reports import _do_quality_report as report
    return report(store, hours=hours, as_json=as_json)



def _nombre_seccion(sec: str, section_mode: str) -> str:
    return _resolver_nombre_seccion(sec, section_mode, SECTION_NAMES_MAP)


# ── Output (compatibility facade) ────────────────────────────────────────────

from informativo_raw.pasquin_output import (
    articulo_to_dict as _serialize_articulo,
    output_human as _render_human,
    output_json as _render_json,
)


def _articulo_to_dict(a: dict) -> dict:
    return _serialize_articulo(a, get_tier_label)


def output_json(sections: dict, articles: list[dict], raw_count: int,
                filtered_count: int, date_str: str, section_mode: str = "generic",
                blindspots: list | None = None, alt_first: bool = False,
                hitl: dict | None = None,
                selection_profile: str = "comunitario"):
    return _render_json(
        sections, articles, raw_count, filtered_count, date_str, section_mode,
        blindspots, alt_first, hitl, selection_profile=selection_profile,
        section_order=SECTION_ORDER,
        section_namer=_nombre_seccion, tier_labeler=get_tier_label,
    )


def output_human(sections: dict, articles: list[dict], raw_count: int,
                 filtered_count: int, date_str: str, section_mode: str = "generic",
                 blindspots: list | None = None):
    return _render_human(
        sections, articles, raw_count, filtered_count, date_str, section_mode,
        blindspots, section_order=SECTION_ORDER, section_namer=_nombre_seccion,
    )



# ── Main ────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Helper de datos para pasquin")
    parser.add_argument("--limit", type=int, default=0,
                        help="Cantidad de artículos")
    parser.add_argument("--ids", type=str, default="",
                        help="IDs separados por coma")
    parser.add_argument("--json", action="store_true",
                        help="Output JSON estructurado")
    parser.add_argument("--enrich", action="store_true",
                        help="Enriquecer previews vacíos o cortos")
    parser.add_argument("--enrich-timeout", type=int, default=15,
                        help="Timeout por URL en enrichment (default: 15s)")
    parser.add_argument("--section-names", choices=["generic", "specific"],
                        default="specific",
                        help="'specific'=ZONA OESTE, 'generic'=LOCALES / PROVINCIAL")
    parser.add_argument("--exclude", type=str, default="",
                        help="IDs a excluir, separados por coma")
    parser.add_argument("--add", type=str, default="",
                        help="IDs a agregar además de la selección automática")
    parser.add_argument("--blindspot", action="store_true",
                        help="Detectar blindspots: temas en alternativas que mainstream ignora")
    parser.add_argument("--coverage", action="store_true",
                        help="Reporte de cobertura cross-source (muestra qué temas tienen más fuentes)")
    parser.add_argument("--coverage-hours", type=int, default=72,
                        help="Horas hacia atrás para el reporte de cobertura (default: 72)")
    parser.add_argument("--quality", action="store_true",
                        help="Reporte de calidad de datos (previews, clasificación, fuentes)")
    parser.add_argument("--quality-hours", type=int, default=72,
                        help="Horas hacia atrás para el reporte de calidad (default: 72)")
    parser.add_argument("--note", type=str, default="",
                        help="Nota editorial para insertar como item GENERAL")
    parser.add_argument("--feedback", choices=["discard", "keep", ""], default="",
                        help="Registra feedback para el sistema de confianza: discard=malo, keep=bueno")
    parser.add_argument("--dry-run", action="store_true",
                        help="Muestra lista de candidatos agrupada por sección sin generar output final")
    parser.add_argument("--expand", type=int, default=0,
                        help="Muestra detalle completo de un artículo por ID (DB + fetch URL)")
    parser.add_argument("--review", action="store_true",
                        help="Modo interactivo: pregunta artículo por artículo antes de incluir")
    parser.add_argument("--review-batch", action="store_true",
                        help="Modo HITL por tanda: muestra candidatos y recibe y/n en una línea")
    parser.add_argument("--create-run", action="store_true",
                        help="Crea un HITL run en estado 'review' con los candidatos y devuelve run_id en _hitl")
    parser.add_argument("--resume-run", type=str, default="",
                        help="Reanudar un HITL run existente por su ID")
    parser.add_argument("--approve-ids", type=str, default="",
                        help="Aprobar explícitamente una lista de IDs sobre --resume-run (para HITL conversacional)")
    parser.add_argument("--date", type=str, default="today",
                        help="Fecha en formato YYYY-MM-DD o 'today' (default: today)")
    parser.add_argument("--no-dedup", action="store_true",
                        help="Desactivar deduplicación: no agrupar artículos del mismo tema")
    parser.add_argument("--alt-first", action="store_true",
                        help="Alias compatible: fuerza --perfil comunitario")
    parser.add_argument("--perfil", choices=["comunitario", "equilibrado", "cables"],
                        default="comunitario",
                        help="Perfil de selección editorial (default: comunitario)")
    parser.add_argument("--days", type=int, default=0,
                        help="Si > 0, fija ambas ventanas temporales en days * 24 horas")
    parser.add_argument("--diagnose", action="store_true",
                        help="Imprimir desglose de motivos de descarte en stderr")
    parser.add_argument("--section-override", type=str, default="",
                        help="Override manual de secciones. JSON: {\"id\": \"SECCION\", ...}. "
                             "Ej: '{\"58411\": \"NACIONALES\", \"58398\": \"NACIONALES\"}'")
    args = parser.parse_args()
    if args.feedback and not args.ids:
        parser.error("--feedback requiere --ids")
    if args.review_batch:
        args.review = True
    perfil_efectivo = "comunitario" if args.alt_first else args.perfil
    days_override = args.days if args.days and args.days > 0 else None

    if args.date == "today":
        now = datetime.now()
    else:
        try:
            now = datetime.strptime(args.date, "%Y-%m-%d")
        except ValueError:
            print("❌ Fecha inválida. Usá el formato YYYY-MM-DD o 'today' para la fecha actual.", file=sys.stderr)
            sys.exit(1)
    date_str = formato_fecha_es(now)

    raw_articles = []
    hitl = HitlStore(DB_PATH)
    hitl_context = None

    exclude_set: set[int] = set()
    if args.exclude:
        exclude_set = {int(x.strip()) for x in args.exclude.split(",") if x.strip()}
        excluded_articles = fetch_articles_by_ids(list(exclude_set))
        for a in excluded_articles:
            source = a.get("source", "").upper()
            update_source_confidence(source, was_discarded=True)
            print(f"  📉 Confianza: {source} perdió un punto (artículo {a['id']} descartado)", file=sys.stderr)

    if args.resume_run:
        run = hitl.get_run(args.resume_run)
        if not run:
            print(f"❌ HITL run inexistente: {args.resume_run}", file=sys.stderr)
            sys.exit(1)
        candidate_ids = list(run["candidate_ids"])
        if args.approve_ids:
            extra_approved = [
                int(x.strip()) for x in args.approve_ids.split(",")
                if x.strip() and int(x.strip()) not in candidate_ids
            ]
            candidate_ids.extend(extra_approved)
        raw_articles = fetch_articles_by_ids(candidate_ids)
        if not args.approve_ids:
            args.review = True
    elif args.feedback in ("keep", "discard"):
        feedback_ids = [int(x.strip()) for x in args.ids.split(",") if x.strip()]
        feedback_articles = fetch_articles_by_ids(feedback_ids)
        was_discarded = args.feedback == "discard"
        for a in feedback_articles:
            source = a.get("source", "").upper()
            update_source_confidence(source, was_discarded=was_discarded)
            if was_discarded:
                print(f"  📉 Confianza: {source} perdió un punto (artículo {a['id']} descartado)", file=sys.stderr)
            else:
                print(f"  📈 Confianza: {source} ganó un punto (artículo {a['id']} retenido)", file=sys.stderr)

    if args.expand:
        _do_expand(args.expand)
        return

    if args.coverage:
        store = SqliteStore(DB_PATH)
        all_articles = store.get_articles(limit=200, fields="full", hours=args.coverage_hours)
        if not all_articles:
            msg = "No hay artículos en las últimas %d horas." % args.coverage_hours
            if args.json:
                print(json.dumps({"report_type": "coverage", "error": msg}))
            else:
                print(msg)
            return
        _do_coverage_report(all_articles, as_json=args.json)
        return

    if args.quality:
        store = SqliteStore(DB_PATH)
        _do_quality_report(store, hours=args.quality_hours, as_json=args.json)
        return

    if args.resume_run:
        pass
    elif args.ids:
        ids = [int(x.strip()) for x in args.ids.split(",") if x.strip()]
        raw_articles = fetch_articles_by_ids(ids)
    elif args.limit > 0:
        limit = min(max(args.limit, 1), 30)
        raw_articles = fetch_latest_articles(limit, exclude_ids=exclude_set,
                                             ref_date=now.strftime("%Y-%m-%d"),
                                             alt_first=args.alt_first,
                                             allow_enrichment_candidates=args.enrich,
                                             perfil=perfil_efectivo,
                                             days=days_override)
    else:
        parser.print_help()
        sys.exit(1)

    raw_count = len(raw_articles)

    for article in raw_articles:
        article["title"] = _normalizar_titulo(article.get("title") or "")
        article["preview"] = _limpiar_preview(_normalizar_texto(article.get("preview") or ""))

    # Enriquecer previews ANTES de validar (para que preview vacío no mate artículos)
    if args.enrich and raw_articles:
        before = sum(1 for a in raw_articles if (a.get("preview") or "").strip() and len((a.get("preview") or "").strip()) >= 100)
        raw_articles = enrich_articles_previews(raw_articles, timeout=args.enrich_timeout)
        after = sum(1 for a in raw_articles if (a.get("preview") or "").strip() and len((a.get("preview") or "").strip()) >= 100)
        enriched_count = after - before
        if enriched_count > 0:
            print(f"  ✓ Previews enriquecidos: {enriched_count}", file=sys.stderr)

    if args.diagnose and raw_articles:
        desglose = diagnosticar_descartes(raw_articles)
        if desglose:
            resumen = ", ".join(f"{k}={v}" for k, v in sorted(desglose.items()))
            print(f"  📊 Diagnóstico de descartes: {resumen}", file=sys.stderr)

    articles = [a for a in raw_articles if es_articulo_valido(a)]
    # Excluir artículos de secciones no deseadas (DEPORTES con falsos positivos)
    articles = [a for a in articles if clasificar_articulo(a) in SECTION_ORDER]
    if args.limit > 0 and not args.ids:
        articles = articles[:min(args.limit, 30)]

    # Agregar IDs específicos si se pidió
    if args.add:
        extra_ids = [int(x.strip()) for x in args.add.split(",") if x.strip()]
        if extra_ids:
            extra = fetch_articles_by_ids(extra_ids)
            for a in extra:
                if es_articulo_valido(a) and a not in articles:
                    sec = clasificar_articulo(a)
                    if sec in SECTION_ORDER:
                        articles.append(a)

    # Recalcular score editorial final tras enriquecimiento/re-validación
    for a in articles:
        bd = score_noticiabilidad_comunitaria(
            a,
            is_blindspot=bool(a.get("_blindspot")),
            return_breakdown=True,
        )
        a["_score_editorial"] = bd["score"]
        a["_score_breakdown"] = bd
        a["_blindspot"] = bool(bd["is_blindspot"])
    if args.limit > 0 and not args.ids:
        articles.sort(
            key=lambda a: (a.get("_score_editorial", 0.0), a.get("scraped_at", "")),
            reverse=True,
        )

    if args.diagnose and articles:
        def _bucket_diag(art: dict) -> str:
            if art.get("_bucket"):
                return str(art["_bucket"])
            src = (art.get("source") or "").upper().split(",")[0].strip()
            if src in COMUNITARIAS_AR:
                return "comunitarias_ar"
            if src in SUR_GLOBAL_SOURCES:
                return "sur_global"
            if src in ZO_STRICT:
                return "zo_strict"
            if src in ZO_OTHER:
                return "zo_other"
            if src in TIER_FACTCHECK:
                return "factcheck"
            if src in CABLES_REF_ES:
                return "cables_es"
            if src in MAINSTREAM_CONTRASTE:
                return "mainstream"
            return "otros"

        buckets: dict[str, int] = {}
        scores: list[float] = []
        bs_count = 0
        for a in articles:
            b = _bucket_diag(a)
            buckets[b] = buckets.get(b, 0) + 1
            scores.append(float(a.get("_score_editorial", 0.0)))
            if a.get("_blindspot"):
                bs_count += 1
        bucket_str = ", ".join(f"{k}={v}" for k, v in sorted(buckets.items()))
        score_avg = sum(scores) / len(scores)
        print(
            f"  📊 Diagnóstico editorial (perfil={perfil_efectivo}): {bucket_str} | "
            f"score_medio={score_avg:.1f}, score_min={min(scores):.1f}, "
            f"score_max={max(scores):.1f}, blindspots={bs_count}",
            file=sys.stderr,
        )

    filtered_count = raw_count - len(articles)

    # Blindspot detection: temas cubiertos por alternativas pero no por mainstream
    blindspots = []
    if args.blindspot and raw_count > 0:
        try:
            blindspots = detectar_blindspots(raw_articles, horas=72)
            if blindspots:
                print(f"  🔍 Blindspots detectados: {len(blindspots)}", file=sys.stderr)
        except Exception as e:
            print(f"  ⚠ Blindspot detection falló: {e}", file=sys.stderr)

    if args.dry_run:
        _do_dry_run(articles, raw_count)
        return

    # Deduplicar antes de HITL para que la lista aprobada coincida con el
    # paquete que luego se renderiza.
    if articles and not args.no_dedup:
        try:
            from informativo_raw.dedup_engine import cluster_articles, merge_cluster
            antes = len(articles)
            articles = [merge_cluster(c) for c in cluster_articles(articles)]
            despues = len(articles)
            if antes != despues:
                print(
                    f"  🔗 Dedup previo a HITL: {antes} → {despues} artículos",
                    file=sys.stderr,
                )
        except Exception as e:
            print(f"  ⚠ Dedup falló: {e} (continuando sin agrupar)", file=sys.stderr)

    if args.create_run and articles:
        run = hitl.create_run([a["id"] for a in articles])
        print(f"  🛑 HITL run creado (status=review): {run['run_id']}", file=sys.stderr)
        hitl_context = {
            "run_id": run["run_id"],
            "candidate_hash": run["candidate_hash"],
            "status": run["status"],
        }
    elif args.resume_run and args.approve_ids:
        run = hitl.get_run(args.resume_run)
        approved_list = [int(x.strip()) for x in args.approve_ids.split(",") if x.strip()]
        approved_set = set(approved_list)
        if not approved_set:
            print("❌ --approve-ids no contiene IDs válidos.", file=sys.stderr)
            sys.exit(1)
        for cid in run["candidate_ids"]:
            decision = "include" if int(cid) in approved_set else "omit"
            hitl.record_decision(run["run_id"], int(cid), decision, actor="human_chat")
        for aid in approved_list:
            if aid not in run["candidate_ids"]:
                hitl.record_decision(run["run_id"], int(aid), "include", actor="human_chat")
        run = hitl.approve(run["run_id"], actor="human_chat")
        hitl_context = {
            "run_id": run["run_id"],
            "approval_hash": run["approval_hash"],
            "status": run["status"],
        }
        print(
            f"  ✅ HITL run aprobado ({len(approved_list)} artículos): {run['run_id']}",
            file=sys.stderr,
        )
        selected_map = {int(article["id"]): article for article in articles}
        # Si un artículo aprobado era parte de un cluster deduplicado o extra, buscarlo
        missing_ids = [aid for aid in approved_list if aid not in selected_map]
        if missing_ids:
            for extra_art in fetch_articles_by_ids(missing_ids):
                extra_art["title"] = _normalizar_titulo(extra_art.get("title") or "")
                extra_art["preview"] = _limpiar_preview(_normalizar_texto(extra_art.get("preview") or ""))
                selected_map[int(extra_art["id"])] = extra_art
        articles = [selected_map[aid] for aid in approved_list if aid in selected_map]
        raw_count = len(articles)
        filtered_count = 0
    elif args.review and not args.ids:
        if args.resume_run:
            run = hitl.get_run(args.resume_run)
        else:
            run = hitl.create_run([a["id"] for a in articles])
            print(f"  HITL run: {run['run_id']}", file=sys.stderr)
        selected_ids = _do_review(
            articles, hitl, run["run_id"], batch=args.review_batch,
        )
        if not selected_ids:
            print("❌ No se seleccionó ningún artículo.", file=sys.stderr)
            sys.exit(1)
        decisions = hitl.decisions(run["run_id"])
        if set(run["candidate_ids"]) <= set(decisions):
            run = hitl.approve(run["run_id"])
            hitl_context = {
                "run_id": run["run_id"],
                "approval_hash": run["approval_hash"],
                "status": run["status"],
            }
        else:
            print(
                "  HITL pausado: reanudar con --resume-run "
                f"{run['run_id']}",
                file=sys.stderr,
            )
            sys.exit(2)
        selected_map = {int(article["id"]): article for article in articles}
        articles = [
            selected_map[article_id]
            for article_id in selected_ids
            if article_id in selected_map
        ]
        if len(articles) != len(selected_ids):
            articles = fetch_articles_by_ids(selected_ids)
        for article in articles:
            article["title"] = _normalizar_titulo(article.get("title") or "")
            article["preview"] = _normalizar_texto(article.get("preview") or "")
        raw_count = len(articles)
        filtered_count = 0

    # Nota editorial: crear artículo virtual en GENERAL
    if args.note:
        articles.append({
            "id": 0,
            "title": args.note,
            "preview": args.note,
            "source": "EDITORIAL",
            "url": "",
            "category": "",
            "published_at": "",
            "_note": True,
        })

    # Parsear section-override
    section_override: dict[str, str] | None = None
    if args.section_override:
        try:
            section_override = json.loads(args.section_override)
            if not isinstance(section_override, dict):
                print("⚠ --section-override debe ser un dict JSON. Ignorando.", file=sys.stderr)
                section_override = None
        except json.JSONDecodeError:
            print("⚠ --section-override: JSON inválido. Ignorando.", file=sys.stderr)

    sections = armar_sections(articles, section_mode=args.section_names,
                              section_override=section_override)

    if args.json:
        output_json(sections, articles, raw_count, filtered_count, date_str,
                    section_mode=args.section_names, blindspots=blindspots,
                    alt_first=args.alt_first, hitl=hitl_context,
                    selection_profile=perfil_efectivo)
    else:
        if not articles:
            print("No se encontraron artículos válidos.")
            sys.exit(1)
        output_human(sections, articles, raw_count, filtered_count, date_str,
                     section_mode=args.section_names, blindspots=blindspots)


if __name__ == "__main__":
    main()
