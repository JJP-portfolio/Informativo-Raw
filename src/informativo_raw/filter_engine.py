import re
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta

from informativo_raw.config import DB_PATH
from informativo_raw.domain.text import limpiar_preview as _limpiar_preview
from informativo_raw.source_policy import (
    CABLES_REF_EN as CABLES_REF_EN,
    CABLES_REF_ES as CABLES_REF_ES,
    COMUNITARIAS_AR as COMUNITARIAS_AR,
    ECONOMIC_GROUPS as ECONOMIC_GROUPS,
    MAINSTREAM_CONTRASTE as MAINSTREAM_CONTRASTE,
    NON_ARGENTINE_SOURCES as NON_ARGENTINE_SOURCES,
    SOURCE_CONFIDENCE as SOURCE_CONFIDENCE,
    SUR_GLOBAL_SOURCES as SUR_GLOBAL_SOURCES,
    TIER_CABLES as TIER_CABLES,
    TIER_CABLES_EN as TIER_CABLES_EN,
    TIER_CABLES_ES as TIER_CABLES_ES,
    TIER_COMUNITARIAS as TIER_COMUNITARIAS,
    TIER_FACTCHECK as TIER_FACTCHECK,
    TIER_INFOBAE as TIER_INFOBAE,
    TIER_MAINSTREAM as TIER_MAINSTREAM,
    TIER_ORDER as TIER_ORDER,
    TIER_SECUNDARIAS as TIER_SECUNDARIAS,
    TIER_ZO as TIER_ZO,
    ZO_OTHER as ZO_OTHER,
    ZO_STRICT as ZO_STRICT,
    get_credibility_threshold as get_credibility_threshold,
    get_scrape_frequency as get_scrape_frequency,
    get_source_confidence as get_source_confidence,
    grupo_economico as grupo_economico,
    max_por_fuente as max_por_fuente,
    max_por_grupo as max_por_grupo,
    penalizar_por_feedback as penalizar_por_feedback,
    tier_de_fuente as tier_de_fuente,
    update_source_confidence as update_source_confidence,
)

# ── Carga de keywords desde YAML (con fallback a hardcoded) ────────────

_KEYWORDS_CACHE = None


def cargar_keywords(ruta: str | None = None) -> dict:
    """Carga keywords desde filter_keywords.yaml con cache.

    Si no hay YAML o falla, devuelve dict vacío (se usan los hardcodeados).
    """
    global _KEYWORDS_CACHE
    use_default_cache = ruta is None
    if use_default_cache and _KEYWORDS_CACHE is not None:
        return _KEYWORDS_CACHE

    if ruta is None:
        from informativo_raw.config import FILTER_KEYWORDS_PATH
        ruta = FILTER_KEYWORDS_PATH

    try:
        import yaml
        with open(ruta) as f:
            loaded = yaml.safe_load(f) or {}
        if use_default_cache:
            _KEYWORDS_CACHE = loaded
        return loaded
    except Exception:
        if use_default_cache:
            _KEYWORDS_CACHE = {}
        return {}


def recargar_keywords():
    """Recarga keywords en caliente (para usar sin reiniciar)."""
    global _KEYWORDS_CACHE
    _KEYWORDS_CACHE = None
    return cargar_keywords()



# ── Patrones de URL para filtrado SQL (ahorro de tokens) ─────────────

SQL_URL_EXCLUDE = """
    url NOT LIKE '%/teleshow/%'
AND url NOT LIKE '%/fama/%'
AND url NOT LIKE '%exitoina%'
AND url NOT LIKE '%/ratingcero/%'
AND url NOT LIKE '%/chance/%'
AND url NOT LIKE '%/generacion-silver/%'
AND url NOT LIKE '%/tendencias/%'
AND url NOT LIKE '%/inhouse/%'
AND url NOT LIKE '%/lifestyle/%'
AND url NOT LIKE '%/propiedades/%'
AND url NOT LIKE '%/autos/%'
AND url NOT LIKE '%/cocina/%'
AND url NOT LIKE '%/moda/%'
AND url NOT LIKE '%/belleza/%'
"""

# ── Lifestyle / cocina / belleza / cuidado personal ──────────────────

LIFESTYLE_PATTERNS = re.compile(
    r"(\breceta\b|\bplato\s+del\s+d[íi]a\b|\b(?:receta|clase|tip|curso)s?\s+de\s+cocina\b|"
    r"\bcocina\s+(?:casera|f[áa]cil|gourmet|saludable)\b|\bchef\b|\bgastronom[íi]a\b|"
    r"\bbelleza\b|\bmaquillaje\b|\bcosm[ée]tica\b|\bskincare\b|cuidado de la piel|"
    r"\bmoda\b|tendencia.*(moda|look)|\boutfit\b|\blook\s+(?:de\s+|para\s+|ideal|verano|invierno)|"
    r"\bdecoraci[óo]n\b|d[ií]y\b|h[áa]galo usted mismo|"
    r"\bbienestar\b|\bwellness\b|\byoga\b|\bmeditaci[óo]n\b|\bmindfulness\b|"
    r"\bnutricionista\b|\bdieta\b|bajar de peso|\badelgazar\b|"
    r"mujer.*(cuidado|belleza|salud femenina)|"
    r"cuidado personal|"
    r"anti[-\s]?arrugas|crema.*(rostro|cara|piel)|"
    r"tratamiento.*(capilar|est[ée]tico))",
    re.I,
)

# ── Publi-notas / contenido patrocinado ──────────────────────────────

PUBLINOTA_PATTERNS = re.compile(
    r"(contenido patrocinado|sponsored|branded content|publinota|"
    r"en asociaci[óo]n con|en colaboraci[óo]n con|"
    r"presentado por|auspiciado por|patrocinado por|"
    r"beneficio.*exclusivo|oferta.*limitada|mejores\s+ofertas|black\s*friday|cyber\s*monday|"
    r"descuento.*especial|sorte[oa].*exclusivo|\bconcurso\s+para\s+ganar|"
    r"conoc[eé].*(producto|servicio|marca)|"
    r"revolucionario.*(producto|tratamiento|soluci[óo]n)|"
    r"promoci[óo]n.*(v[áa]lida|especial)|"
    r"(producto|servicio).*recomendado|"
    # ── Lotería / quinielas ──
    r"\bquini\s*6\b|\bquini\s*seis\b|\bloter[íi]a\b|"
    r"\bloto\b|\btelekino\b|pozo\s+(millonario|acumulado)|"
    r"n[uú]meros\s+de\s+la\s+(suerte|loter[íi]a)|"
    r"resultado\s+del\s+sorteo|sorte[oa]\s+de\s+(hoy|este)|"
    r"cu[aá]les\s+fueron\s+los\s+n[uú]meros\s+(de\s+)?la\s+suerte|"
    # ── Notipautas turísticas / comerciales ──
    r"present[óo].*(temporada|oferta).*(invierno|verano|tur[ií]stica|nieve)|"
    r"oferta.*(invierno|verano|tur[ií]stica|nieve).*(m[aá]s amplia|imperdible|exclusiva)|"
    r"temporada de (invierno|verano).*\d{4}|"
    r"ministr[oa].*turismo.*present[óo]|"
    r"present[óo].*(destino|producto|paquete).*tur[ií]stico|"
    r"propone\s+\d+\s+ciudades?\s+para\s+viajar|"
    r"\b(?:ciudades?|destinos?)\b.*\bviajar\b.*\b(?:halloween|puente|vacaciones)\b|"
    r"\bline\s*up\b.*\b(?:lollapalooza|festival)\b|"
    r"\blollapalooza\b.*\b(?:desinformaci[óo]n|campaña|iniciativa)\b|"
    r"\bnuevo\s+newsletter\b|"
    r"\bnewsletter\b.*\b(?:comunidad|suscrib|educativ[ao])\b|"
    r"\bdesembarca\s+en\s+(?:la\s+)?argentina\s+con\s+(?:\w+\s+)?aperturas\b|"
    # ── Promo / gacetilla disfrazada ──
    r"nueva\s*opci[óo]n\s*(para|low|econ[óo]mica|diferente)|"
    r"nuev[oa]\s*(servicio|producto|emprendimiento|hotel|alojamiento|negocio)\s*(para|en|que)|"
    r"low\s*.?\s*cost|"
    r"la\s*soluci[óo]n\s*(ideal|perfecta|definitiva|innovadora)|"
    r"conoce\s*(la\s*)?(propuesta|iniciativa|alternativa|opci[óo]n)|"
    r"se\s*viene\s*(el\s*)?nuev[oa]|"
    r"\bllega\s*a\s+(argentina|las\s*rutas|tu\s*ciudad|la\s*provincia|"
    r"la\s*regi[óo]n|los\s*hogares|el\s*mercado))",
    re.I,
)

# Agendas institucionales y convocatorias recreativas/promocionales.
AGENDA_PATTERNS = re.compile(
    r"(convocatoria abierta|inscripci[oó]n previa|"
    r"preinscripci[oó]n(?:es)?|"
    r"\binscripciones?\b[^.\n]{0,60}\b(?:abre|abiertas?|ciclo|curso|programa|jardines)\b|"
    r"\blanzamos?\s+(?:la|el)\s+(?:red|programa|iniciativa)\b|"
    r"charla gratuita|actividad gratuita|taller gratuito|"
    r"jornada gratuita|\bsumate\b|te esperamos|"
    r"abierta a toda la comunidad|cupos limitados|"
    r"se realizar[aá][^.\n]{0,60}(charla|taller|jornada|encuentro)|"
    r"\bjornada\s+especial\b[^.\n]{0,60}\b(?:bar|halloween|noche|show|cerveza)\b|"
    r"\b(?:finde|fin\s+de\s+semana)\b[^.\n]{0,50}\b(?:show|autos?\s+cl[áa]sicos|"
    r"miss\s+bolivia|opciones?\s+culturales)\b|"
    r"\becoturismo\b|\bavistaje\s+de\s+aves\b|"
    r"\bforo\b[^.\n]{0,60}\b(?:convoca|invita|debatir)\b|"
    r"\bmuestra\s+anual\b|"
    r"\bdesfile\s+y\s+m[úu]sica\s+en\s+vivo\b|"
    r"\bentrada\s+libre\s+y\s+gratuita\b|"
    r"\bnoches\s+capitales\b[^.\n]{0,60}\bhip[óo]dromo\b)",
    re.I,
)

# ── Interés humano blando / soft news (actos escolares, egresados, etc.) ───

SOFT_NEWS_PATTERNS = re.compile(
    r"\bbuzo\s+de\s+egresados\b|"
    r"recibieron\s+(su|el)\s+buzo|"
    r"reciben\s+(su|el)\s+buzo|"
    r"entrega\s+de\s+buzos|"
    r"acto\s+de\s+colación|"
    r"colación\s+de\s+grado|"
    r"fin\s+de\s+curso\b|"
    r"viaje\s+de\s+egresados|"
    r"fiesta\s+de\s+egresados|"
    r"último\s+día\s+de\s+(clases|escuela|secundaria)|"
    r"entrega\s+de\s+diplomas\b|"
    r"(?:sentido|profundo)\s+mensaje\b.*\b(?:desped\w*|condol\w*|fallec\w*)\b|"
    r"\b(?:mensaje|homenaje)\b.*\b(?:desped\w*|condol\w*|fallec\w*)\b|"
    r"\b(?:adoptar|adopci[óo]n)\b.*\b(?:perro|gato|mascota|animal)\b|"
    r"\b(?:perro|gato|mascota)\b.*\b(?:niños|familia|hogar)\b.*\b(?:adoptar|adopci[óo]n)\b|"
    r"\brecordatorios?\b.*\bdesaparecid(?:os|as)\b|"
    r"\b(?:desaparecid(?:os|as)|masacre)\b.*\baniversario\b|"
    r"inauguró\s+otra\s+etapa|"
    r"flamante\s+instrumento|"
    r"todos\s+los\s+nombres\s+y\s+d[óo]nde\s+viven\s+hoy|"
    r"qu[ée]\s+significa\s+y\s+cu[áa]l\s+es\s+su\s+origen|"
    r"gu[íi]a\s+definitiva\s+para\b|"
    r"casas?\s+gratis\s+para\s+quienes|"
    r"llam[óo]\s+al\s+911\s+diciendo|"
    r"auto\s*apu[ñn]al[óo]|"
    r"explot[óo]\s+un\s+local\s+de\s+comidas",
    re.I,
)

# ── Clickbait / noticias de servicio disfrazadas ────────────────────

CLICKBAIT_PATTERNS = re.compile(
    r"(?:"
    r"este grupo de (?:anses|jubilados|trabajadores|empleados|beneficiarios)|"
    r"qui[ée]nes son (?:los|las) (?:que |)(?:cobran|tienen|pueden|acceden|reciben)|"
    r"cu[aá]ndo cobro|cambio? en (?:el |la |)(?:calendario|cobro|pago|fecha)|"
    r"cambia su d[ií]a de cobro|"
    r"todo lo que ten[ée]s que saber|"
    r"no\s+(?:vas a|va a|pod[ée]s)\s+(?:poder\s+)?(?:creer|imaginar)|"
    r"mir[aá] c[oó]mo|"
    r"se viraliz[óo]|"
    r"\bins[óo]lito\b|"
    r"la verdad sobre|"
    r"lo que (?:no |)(?:te |)(?:dijeron|contaron|mostraron)|"
    r"\bes\s+(?:tendencia|viral)\b|"
    r"paso\s+(?:algo|esto)\s+(?:que|con)|"
    r"atenci[óo]n\s+(?:conductores|jubilados|anses\b)"
    r")",
    re.I,
)

# ── Farándula extendida ──────────────────────────────────────────────

FARANDULA_URL_PATTERNS = re.compile(
    r"/teleshow/|/fama/|/espectaculos/|exitoina|"
    r"/ratingcero/|/chance/|/elcanaldelamusica/|/celebridades/|/farandula/",
    re.I,
)

FARANDULA_CONTENT_PATTERNS = re.compile(
    r"(\bfamoso\b|\bfamosa\b|\bcelebridad(?:es)?\b|\bromance\b|"
    r"\bchisme(?:s)?\b|\bfar[áa]ndula\b|"
    r"\bboda\b|\bcasamiento\b|\bse\s+cas[óo]\b|\bvestido\s+de\s+novia\b|"
    r"\bhistoria\s+de\s+amor\b|\bdivorcio\b|\binfidelidad\b|"
    r"\bnovia\s+de\b|\bnovio\s+de\b|pol[ée]mico\s+romance|"
    r"viral.*(celebridad|famoso|tiktok|instagram)|"
    r"redes sociales.*(famoso|celebridad|pol[ée]mica)|"
    r"ruptura\s+amorosa|cachete\s+sierra|\bmiley\s+cyrus\b|\bmarley\b|"
    r"gran\s+hermano|\bgh\b)",
    re.I,
)

# ── Deportes: importancia argentina ──────────────────────────────────

DEPORTE_ARG_PATTERNS = re.compile(
    r"(?:"
    # ── Señales fuertes (unambiguamente deporte argentino) ──
    r"selecci[óo]n\s+argentina|albiceleste|scaloneta|scaloni|messi|"
    r"argentina\s+(gan[óo]|empat[óo]|jug[oa]|clasific[oa]|elimin[oa]|campe[óo]n|subcampe[óo]n)|"
    r"mundial\s+2026|copa\s+del\s+mundo|"
    r"copa\s+argentina|copa\s+de\s+la\s+liga|liga\s+profesional|"
    r"(?:libertadores|sudamericana|recopa)\b.*\b(?:argentin|boca|river|racing|independiente|san\s*lorenzo|v[ée]lez|lan[úu]s|estudiantes|talleres|hurac[áa]n|rosario\s*central|newell|defensa\s*y\s*justicia|platense|godoy\s*cruz)|"
    r"\b(?:argentin|boca|river|racing|independiente|san\s*lorenzo|v[ée]lez|lan[úu]s|estudiantes|talleres|hurac[áa]n|rosario\s*central|newell|defensa\s*y\s*justicia|platense|godoy\s*cruz)\b.*\b(?:libertadores|sudamericana|recopa)|"
    r"campeonato\s+(argentino|nacional|local)|torneo\s+(?:apertura|clausura|local)|"
    r"boca\s*junior|\bboca\b.*(?:copa|sudamericana|libertadores|bombonera|plantel|torneo|cl[áa]sico|partido|gan[óo]|venci[óo]|perdi[óo]|empat[óo])|"
    r"river\s*plate|\briver\b.*(?:copa|sudamericana|libertadores|monumental|plantel|torneo|cl[áa]sico|partido|gan[óo]|venci[óo]|perdi[óo]|empat[óo])|"
    r"racing\s*club|"
    r"san\s*lorenzo|estudiantes\s*lp|gimnasia\s+y\s+esgrima|"
    r"v[ée]lez\s+s[áa]rsfield|newell['´]s|rosario\s*central|belgrano\s+de\s+c[óo]rdoba|"
    r"argentinos\s*junior|defensa\s*y\s*justicia|barracas\s+central|"
    r"central\s*c[óo]rdoba|atl[ée]tico\s*tucum[áa]n|"
    # ── Clásicos argentinos ──
    r"supercl[áa]sico|cl[áa]sico\s+(?:de\s+avellaneda|platense|rosarino|del\s+sur|santafesino|cordob[ée]s|mendocino|cuyano|porte[ñn]o)|"
    # ── Deportistas argentinos / motorsport ──
    r"argentin[oa]\s+(campe[óo]n|gan[óo]|perdi[óo]|empat[óo])|"
    r"colapinto|f[óo]rmula\s+1.*argentin[oa]|"
    r"argentin[oa]\s+(tenis|boxeo|b[áa]squet|v[óo]ley|rugby|h[óo]ckey|handball|polo)|"
    r"\b(?:los\s+pumas|las\s+leonas|los\s+gladiadores)\b|"
    # ── eSports argentinos ──
    r"argentin[oa]\s+(league\s*of\s*legends|valorant|cs:?go|counter\s*strike|dota\s*2|"
    r"fifa|street\s*fighter|tekken|rainbow\s*six|overwatch)|"
    r"e[-\s]?sports.*(argentin[oa]|argentina)|"
    r"(?:9z|isurus|furious|leviat[áa]n)\s.*(?:esports|league|valorant|cs|counter)|"
    r"torneo\s+(argentin[oa]|nacional)\s+.*(?:videojuego|esports|gaming)|"
    r"equipo\s+argentin[oa]\s+.*(?:esports|gaming)|"
    # ── Nombres ambiguos: solo con contexto deportivo claro ──
    # (Belgrano, Lanús, Huracán, Talleres, Godoy Cruz, Temperley, Sarmiento, etc.
    #  son barrios/plazas/fenómenos/departamentos TAMBIÉN)
    r"(?:club\s+)?(?:temperley|sarmiento|chacarita|banfield|platense|"
    r"tigre|aldosivi|quilmes|col[oó]n|uni[oó]n|"
    r"belgrano|lan[úu]s|hurac[áa]n|talleres|godoy\s+cruz|v[ée]lez)"
    r"(?:\s+(?:venci[oó]|gan[oó]|perdi[oó]|empat[oó]|campe[oó]n|"
    r"ascendi[oó]|descendi[oó]|jueg[oa]|participa|refuerzo|"
    r"del\s+club|club\s+de\s+f[uú]tbol)))",
    re.I,
)

# ── Geopolítica ──────────────────────────────────────────────────────

GEOPOLITICA_KEYWORDS = re.compile(
    r"(geopol[íi]tica|relaciones.*(internacionales|bilaterales|diplom[áa]ticas)|"
    r"diplomacia|embajador|embajada|canciller[ií]a|canciller|"
    r"tratado.*(internacional|comercial|de paz|militar)|"
    r"sanci[óo]n.*(internacional|econ[óo]mica)|"
    r"pol[íi]tica.*(exterior|internacional|regional)|"
    r"cumbre.*(presidencial|internacional|regional)|"
    r"foro.*(internacional|multilateral)|"
    r"naciones unidas|\bonu\b|otan|\bue\b|uni[óo]n europea|"
    r"mercosur|unasur|celac|\balba\b|"
    r"fmi|banco mundial|organismo.*internacional|"
    r"conflicto.*(diplom[áa]tico|fronterizo|territorial|"
    r"b[ée]lico|militar|armado|medio\s+oriente|"
    r"[áa]rabe|palestino|israel[íi])|"
    r"guerra\b|"
    r"ataque.*(militar|a[ée]reo|bombardeo|con\s+misiles|con\s+drones)|"
    r"bombardeo|"
    r"tensi[óo]n.*(internacional|regional|fronteriza|bilateral|geopol[íi]tica)|"
    r"soberan[íi]a.*(nacional|territorial)|"
    r"(?<!\bsin\s)\bembargo\b|\bbloqueo\s+(?:econ[óo]mico|comercial|naval|militar|financiero)|sanci[óo]n.*econ[óo]mica|"
    r"agenda.*internacional|posicionamiento.*(global|regional)|"
    r"(rusia|ucrania|china|ee\.uu\.|iran|israel|palestina|gaza|"
    r"corea|venezuela|cuba|brasil|chile|uruguay|bolivia|paraguay|"
    r"m[ée]xico|colombia|per[úu]|ecuador|eeuu|estados unidos).*"
    r"(pol[íi]tica|gobierno|presidente|diplomacia|sanci[óo]n|tratado|conflicto))",
    re.I,
)

# ── Femicidio / violencia de género ──────────────────────────────────

FEMICIDIO_PATTERNS = re.compile(
    r"(?:"
    r"femicidio|feminicidio|travesticidio|transfemicidio|"
    r"mujer.*(?:asesinada|hallada muerta|encontrada sin vida|"
    r"muerta en|apu[ñn]alada|baleada|golpeada hasta morir|"
    r"quemada|estrangulada|violada y asesinada)|"
    r"muerte.*(?:mujer|travesti|trans|g[ée]nero|violencia machista)|"
    r"violencia de g[ée]nero.*(?:muerte|asesinato|fatal)|"
    r"crimen.*(?:machista|de g[ée]nero|de odio.*mujer)|"
    r"feminicida|femicida|"
    r"ni[ñn]a.*(?:asesinada|violada|abusada))",
    re.I,
)

# ── Eventos culturales: artistas de interés ──────────────────────────

ARTISTAS_GLOBALES = re.compile(
    r"(rolling stones|u2|coldplay|metallica|ac/dc|"
    r"red hot chili peppers|pearl jam|iron maiden|"
    r"paul mc cartney|bruce springsteen|the beatles|"
    r"queen|pink floyd|led zeppelin|nirvana|"
    r"madonna|beyonc[ée]|taylor swift|britney spears|"
    r"the weeknd|ed sheeran|adele|dua lipa|billie eilish|"
    r"justin bieber|rihanna|eminem|kanye west|"
    r"milo j|dillom\b|"
    r"soda stereo|charly garcia|fito paez|"
    r"los redondos|indio solari|los abuelos|"
    r"spinetta|cerati|"
    r"festival.*(internacional|grande|multitudinario|"
    r"lollapalooza|cosqu[íi]n rock|jazz.*pop|cual|buenos aires))",
    re.I,
)

# ── Junk / basura editorial ──────────────────────────────────────────

JUNK_TITLE_PATTERNS = re.compile(
    r"(?:"
    r"^(efemeride|escriben hoy|horoscopo|horóscopo|astrología|"
    r"la palabra del dia|la frase del dia|feliz|"
    r"que paso un dia como hoy|a que hay que estar atentos|"
    r"\d{1,2} de \w+ de \d{4})"
    r")",
    re.I,
)

# Astrología / horóscopo en contenido (no solo título)
HOROSCOPE_PATTERNS = re.compile(
    r"(?:"
    r"horoscopo|horóscopo|astrolog[íi]a|"
    r"luna\s+en\s+(aries|tauro|[gé]minis|c[áa]ncer|leo|virgo|libr[aá]|"
    r"escorpio|sagitario|capricornio|acuario|piscis)|"
    r"signo\s+del\s+zod[ií]aco|zod[ií]aco|"
    r"predicci[óo]n.*(?:signo|zodiacal|hor[óo]scopo)|"
    r"c[áa]lculo.*astral|carta\s+astral|"
    r"numerolog[íi]a|"
    r"qué.*(?:signo|zodiaco).*(?:sos|eres|tiendes|tendr[aá]s)"
    r")",
    re.I,
)

JUNK_LIST_PATTERN = re.compile(r"\|")
JUNK_SHORT_TITLE = 25
MIN_PREVIEW_LEN = 60


# ── Funciones de filtrado ────────────────────────────────────────────

def _texto(articulo: dict) -> str:
    t = (articulo.get("title") or "").strip()
    p = (articulo.get("preview") or "").strip()
    return f"{t} {p}"


def _matches_yaml_category(category: str, texto: str) -> bool:
    """Evalúa keywords y patterns adicionales definidos en filter_keywords.yaml."""
    if not texto:
        return False
    cfg = cargar_keywords().get(category)
    if not isinstance(cfg, dict):
        return False
    for kw in cfg.get("keywords") or []:
        if kw and re.search(r"\b" + re.escape(str(kw)) + r"\b", texto, re.I):
            return True
    for pat in cfg.get("patterns") or []:
        if pat:
            try:
                if re.search(str(pat), texto, re.I):
                    return True
            except re.error:
                continue
    return False


def es_farandula(articulo: dict) -> bool:
    url = articulo.get("url", "")
    if FARANDULA_URL_PATTERNS.search(url):
        return True
    texto = _texto(articulo)
    return bool(FARANDULA_CONTENT_PATTERNS.search(texto)) or _matches_yaml_category("farandula", texto)


def es_lifestyle(articulo: dict) -> bool:
    url = articulo.get("url", "")
    if re.search(r"/(tendencias|inhouse|generacion-silver|lifestyle|propiedades|autos|cocina|moda|belleza)/", url, re.I):
        return True
    texto = _texto(articulo)
    return bool(LIFESTYLE_PATTERNS.search(texto)) or _matches_yaml_category("lifestyle", texto)


def es_publinota(articulo: dict) -> bool:
    texto = _texto(articulo)
    return bool(PUBLINOTA_PATTERNS.search(texto)) or _matches_yaml_category("publinota", texto)


def es_agenda(articulo: dict) -> bool:
    """Detecta convocatorias y agendas institucionales promocionales."""
    texto = _texto(articulo)
    return bool(AGENDA_PATTERNS.search(texto)) or _matches_yaml_category("agenda", texto)


def es_soft_news(articulo: dict) -> bool:
    """Detecta noticias de interés humano blando (actos escolares, egresados, etc.)."""
    texto = _texto(articulo)
    return bool(SOFT_NEWS_PATTERNS.search(texto)) or _matches_yaml_category("soft_news", texto)


def es_clickbait(articulo: dict) -> bool:
    texto = _texto(articulo)
    return bool(CLICKBAIT_PATTERNS.search(texto)) or _matches_yaml_category("clickbait", texto)


def es_deporte_importante(articulo: dict) -> bool:
    return bool(DEPORTE_ARG_PATTERNS.search(_texto(articulo)))


def es_geopolitica(articulo: dict) -> bool:
    return bool(GEOPOLITICA_KEYWORDS.search(_texto(articulo)))


def es_femicidio(articulo: dict) -> bool:
    return bool(FEMICIDIO_PATTERNS.search(_texto(articulo)))


def es_evento_cultural_relevante(articulo: dict) -> bool:
    return bool(ARTISTAS_GLOBALES.search(_texto(articulo)))


def es_junk_title(articulo: dict) -> bool:
    titulo = (articulo.get("title") or "").strip()
    if not titulo or len(titulo) < JUNK_SHORT_TITLE:
        return True
    return bool(JUNK_TITLE_PATTERNS.match(titulo.lower()))


def es_horoscopo(articulo: dict) -> bool:
    """Detecta artículos de astrología/horóscopo."""
    texto = _texto(articulo)
    if not texto:
        return False
    return bool(HOROSCOPE_PATTERNS.search(texto))


# ── Clima / pronóstico (no noticia, va en segundo mensaje) ───────────

WEATHER_FORECAST_PATTERNS = re.compile(
    r"(?:"
    r"clima\s+(en\s+)?(el\s+)?(amba|zona|país|argentina|"
    r"capital|bs\s*as\s|buenos\s+aires|provincia|ciudad|"
    r"morón|la\s+matanza|merlo|moreno|itúzaingó|"
    r"castelar|ramos\s+mejía|haedo|hurlingham|tres\s+febrero)"
    r"|\bpron[oó]stico\b.*(clima|climático|del\s+tiempo|"
    r"para\s+hoy|para\s+mañana|para\s+este|lunes|martes|"
    r"mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo)"
    r"|\bclima\b.*\bpron[oó]stico\b"
    r")",
    re.I,
)


def es_clima_forecast(articulo: dict) -> bool:
    """Detecta artículos de pronóstico del clima (no noticia climática)."""
    texto = _texto(articulo)
    if not texto:
        return False
    return bool(WEATHER_FORECAST_PATTERNS.search(texto))


# ── Autoayuda / psicología genérica ──────────────────────────────────

AUTOAYUDA_EXCEPCION_PUBLICA = re.compile(
    r"(salud\s+p[úu]blica|\bhospital(?:es)?\b|\bsedronar\b|"
    r"ley\s+de\s+salud\s+mental|\bpresupuesto\b|obra\s+social|"
    r"pol[íi]tica\s+p[úu]blica)",
    re.I,
)

AUTOAYUDA_PATTERNS = re.compile(
    r"(?:"
    r"\bpersonas\s+que\s+(?:niegan|tienen\s+miedo|evitan|suelen|siempre|se\s+sienten)\b"
    r"|\bpersonas\s+que\s+no\s+pueden(?!\s+(?:pagar|acceder|costear|trabajar|estudiar|"
    r"comprar|jubilarse|circular|ingresar|volver|votar|comer|alquilar|atenderse|"
    r"retirar|cobrar|cargar|viajar|afrontar|cubrir|sostener)\b)"
    r"|\bc[óo]mo\s+ayudar\s+al\s+que\s+no\s+quiere\b"
    r"|\bdependencia\s+emocional\b"
    r"|\bapego\s+emocional\b"
    r"|\b(?:mejorar|fortalecer|subir|trabajar|tu|baja)\s+(?:la\s+)?autoestima\b"
    r"|\bseg[úu]n\s+la\s+psicolog[íi]a\b"
    r"|\bla\s+psicolog[íi]a\s+revela\b"
    r"|\bqu[ée]\s+significa\b[^.\n]{0,60}\bpsicolog[íi]a\b"
    r"|\bautoayuda\b"
    r"|\bdesarrollo\s+personal\b"
    r"|\bcrecimiento\s+personal\b"
    r"|\bmalos\s+h[áa]bitos\b[^.\n]{0,60}\b(?:evitar|cambiar|salud|urgencia)\b"
    r")",
    re.I,
)


def es_autoayuda(articulo: dict) -> bool:
    """Detecta columnas genéricas de autoayuda/psicología (con excepción de salud pública)."""
    texto = _texto(articulo)
    if not texto:
        return False
    if AUTOAYUDA_EXCEPCION_PUBLICA.search(texto):
        return False
    return bool(AUTOAYUDA_PATTERNS.search(texto)) or _matches_yaml_category("autoayuda", texto)


# ── Guías de compra / consumo SEO ────────────────────────────────────

GUIA_COMPRA_SEO_PATTERNS = re.compile(
    r"(?:"
    r"\bqu[ée]\s+tener\s+en\s+cuenta\s+antes\s+de\s+(?:elegir|comprar|regalar)\b"
    r"|\bcu[áa]l\s+conviene\b[^.\n]{0,60}\b(?:cuarto|hogar|casa|oficina|comprar|elegir|"
    r"chicos|pc|tv|televisor|pantalla|monitor|celular|notebook|aire|heladera|lavarropas)\b"
    r"|\b(?:televisor|tv)\s+o\s+(?:pantalla|monitor)\b"
    r"|\belegir\s+(?:el|la)\s+(?:equipo|celular|televisor|monitor|modelo|regalo|dispositivo)\s+ideal\b"
    r"|\bgu[íi]a\s+de\s+compra\b"
    r"|\bc[óo]mo\s+elegir\s+(?:el|la|un|una)\s+(?:mejor\s+)?(?:celular|tv|televisor|"
    r"monitor|notebook|computadora|aire\s+acondicionado|colch[óo]n|heladera|lavarropas)\b"
    r")",
    re.I,
)


def es_guia_compra_seo(articulo: dict) -> bool:
    """Detecta guías de compra y notas de consumo SEO sin valor noticioso."""
    texto = _texto(articulo)
    if not texto:
        return False
    return bool(GUIA_COMPRA_SEO_PATTERNS.search(texto)) or _matches_yaml_category("guia_compra_seo", texto)


# ── Policial doméstico / crónica roja sin dimensión institucional ────

POLICIAL_EXCEPCION_INSTITUCIONAL = re.compile(
    r"(?:"
    r"violencia\s+institucional|gatillo\s+f[áa]cil|represi[óo]n\s+policial|"
    r"abuso\s+policial|\btortura\w*\b|detenci[óo]n(?:es)?\s+arbitraria\w*|"
    r"\bfemicidi\w*\b|\bfeminicidi\w*\b|\btravesticidi\w*\b|\btransfemicidi\w*\b|"
    r"trata\s+de\s+personas|taller(?:es)?\s+clandestin\w*|"
    r"reclamo\s+de\s+justicia|cortaron\s+la\s+calle|"
    r"\bmanifestaci[óo]n\b|\bprotesta\b|\bmarcha\b|\bmot[íi]n\b|"
    r"derechos\s+humanos|(?<!\w)dd\.?\s*hh\.?(?!\w)|"
    r"desaparici[óo]n\s+forzada|lesa\s+humanidad|"
    r"\bcorrupci[óo]n\b|causa\s+federal|lavado\s+de\s+dinero|estafa\s+piramidal"
    r")",
    re.I,
)

POLICIAL_DOMESTICO_PATTERNS = re.compile(
    r"(?:"
    r"\bse\s+encerr[óo]\s+(?:con\s+(?:un\s+)?arma|en\s+(?:su|un|una)\s+"
    r"(?:casa|departamento|habitaci[óo]n|vivienda))\b"
    r"|\bse\s+encerrara\s+en\s+(?:una?\s+)?(?:casa|departamento|habitaci[óo]n|vivienda)\b"
    r"|\bse\s+atrincher[óo]\b"
    r"|\boperativo\s+policial\b[^.\n]{0,80}\b(?:departamento|vivienda|casa|edificio|habitaci[óo]n)\b"
    r"|\bmotochorros?\b[^.\n]{0,60}\b(?:robo|rob[óo]|asalt[óo]|despensa|kiosco|video)\b"
    r"|\b(?:rob[óo]|asalt[óo]|asaltaron)\b[^.\n]{0,60}\b"
    r"(?:despensa|kiosco|supermercado\s+chino|comercio|farmacia|estaci[óo]n\s+de\s+servicio)\b"
    r")",
    re.I,
)


def es_policial_domestico(articulo: dict) -> bool:
    """Detecta crónica roja doméstica, preservando casos institucionales o sociales."""
    texto = _texto(articulo)
    if not texto:
        return False
    if POLICIAL_EXCEPCION_INSTITUCIONAL.search(texto):
        return False
    return bool(POLICIAL_DOMESTICO_PATTERNS.search(texto)) or _matches_yaml_category("policial_domestico", texto)


# ── Interna partidaria vacía / rosca sin política pública ────────────

INTERNA_PARTIDARIA_VACIA_PATTERNS = re.compile(
    r"(?:"
    r"\babri[óo]\s+la\s+puerta\s+a\s+una\s+nueva\s+candidatura\b"
    r"|\brumores\s+de\s+gabinete\b"
    r"|(?:^|[.:,;]\s*|\b(?:la|una|fuerte|nueva|creciente|dura|tensa|ardua|"
    r"crece\s+la|estall[óo]\s+la|reaviva\s+la|se\s+recalienta\s+la)\s+)interna\s+en\b"
    r"|\bdisputa\s+por\s+el\s+sello\b"
    r"|\bse\s+sacaron\s+chispas\b"
    r"|\bpase\s+de\s+factura\b"
    r"|\bcruces\s+en\s+redes\b"
    r"|\bse\s+tiraron\s+con\b"
    r"|\ble\s+respondi[óo]\s+en\s+(?:x|twitter)\b"
    r")",
    re.I,
)


def es_interna_partidaria_vacia(articulo: dict) -> bool:
    """Detecta rosca o chimento partidario sin política pública ni sujeto popular."""
    texto = _texto(articulo)
    if not texto:
        return False
    return bool(INTERNA_PARTIDARIA_VACIA_PATTERNS.search(texto))


# ── Cross-source femicide coverage check ─────────────────────────────

def _extraer_terminos_clave(titulo: str) -> list[str]:
    """Extrae términos significativos de un título para búsqueda cross-source."""
    stopwords = {
        "un", "una", "unos", "unas", "el", "la", "los", "las",
        "de", "del", "en", "por", "para", "con", "sin", "sobre",
        "y", "e", "o", "u", "a", "ante", "bajo", "entre",
        "que", "como", "se", "su", "sus", "lo", "le", "les",
        "no", "ni", "es", "fue", "era", "al",
        # Genéricos que falsifican cobertura
        "gobierno", "presidente", "ministro", "ministra",
        "nacional", "provincial", "general", "público",
        "seguridad", "justicia", "salud", "educación",
        "congreso", "senado", "diputados", "legislatura",
        "municipal", "vecinos", "familia", "marcha",
        "elecciones", "campaña", "partido",
        "policía", "bomberos", "ambulancia",
        "precio", "tarifa", "aumento", "inflación",
        "argentina", "argentino", "capital", "federal",
        "provincia", "municipio", "comuna", "localidad",
        "nuevo", "nueva", "primer", "primera", "gran",
        "san", "santa", "santo", "don", "doña", "fray",
        "año", "años", "hoy", "ayer", "mañana", "semana",
        "casa", "calle", "avenida", "ruta", "barrio",
        "agua", "luz", "gas", "transporte",
        "encuentro", "evento", "actividad", "jornada",
        "tema", "noticia", "información", "comunicado",
        "importante", "urgente", "último", "última",
        "podría", "puede", "debe", "debería",
        "tras", "luego", "después", "además", "también",
        "cada", "todo", "toda", "más", "menos", "muy",
        "este", "esta", "esto", "ese", "esa", "eso",
        "contra", "durante", "mediante",
        "cómo", "cuándo", "dónde", "quién", "cuál",
        "cabe",
    }
    palabras = re.findall(r"[a-záéíóúñ]+", (titulo or "").lower())
    filtradas = [p for p in palabras if p not in stopwords and len(p) > 4]
    # Devolver las 3-4 palabras más largas (probablemente nombres/lugares)
    return sorted(set(filtradas), key=len, reverse=True)[:4]


def tiene_cobertura_suficiente(articulo: dict, min_medios: int = 4, horas: int = 72) -> bool:
    """Verifica si un caso (femicidio/violencia) está cubierto por ≥N medios."""
    terminos = _extraer_terminos_clave(articulo.get("title", ""))
    if len(terminos) < 2:
        return False

    source_actual = articulo.get("source", "").upper()
    desde = (datetime.now() - timedelta(hours=horas)).isoformat()

    params = [f"%{t}%" for t in terminos]
    condiciones = " OR ".join("title LIKE ?" for _ in terminos)

    try:
        with closing(sqlite3.connect(DB_PATH)) as conn:
            cur = conn.execute(f"""
                SELECT DISTINCT source FROM articles
                WHERE ({condiciones})
                  AND scraped_at >= ?
                  AND UPPER(source) != ?
                  AND (LENGTH(preview) > 20 OR title LIKE '%femicidio%' OR title LIKE '%feminicidio%')
                  AND {SQL_URL_EXCLUDE.strip()}
            """, [*params, desde, source_actual])
            fuentes = [row[0] for row in cur.fetchall()]
            return len(fuentes) >= min_medios - 1  # menos la fuente actual
    except Exception:
        return False


# ── Cobertura multi-fuente generalizada ───────────────────────────────
# Fuentes con confianza baja requieren que la misma noticia esté cubierta
# por al menos N fuentes de confianza mayor o igual para pasar el filtro.

COBERTURA_REQUISITOS = {
    # source_confidence <= X: requiere al menos N fuentes extra
    2: 1,   # confianza 0-2: requiere 1 fuente extra
    4: 1,   # confianza 3-4: requiere 1 fuente extra
    # confianza >= 5: sin requisito extra
}


def _fuentes_cobertura(terminos: list[str], desde: str,
                        fuente_actual: str, horas: int = 72) -> list[str]:
    """Devuelve lista de fuentes que cubren una noticia con los términos dados."""
    if len(terminos) < 2:
        return []

    pares = []
    params = []
    for i in range(len(terminos)):
        for j in range(i + 1, len(terminos)):
            pares.append("(title LIKE ? AND title LIKE ?)")
            params.append(f"%{terminos[i]}%")
            params.append(f"%{terminos[j]}%")
    condiciones = " OR ".join(pares)

    try:
        with closing(sqlite3.connect(DB_PATH)) as conn:
            cur = conn.execute(f"""
                SELECT DISTINCT source, COUNT(*) as cnt FROM articles
                WHERE ({condiciones})
                  AND scraped_at >= ?
                  AND UPPER(source) != ?
                  AND LENGTH(preview) > 20
                  AND {SQL_URL_EXCLUDE.strip()}
                GROUP BY source
                ORDER BY cnt DESC
            """, [*params, desde, fuente_actual.upper()])
            return [row[0] for row in cur.fetchall()]
    except Exception:
        return []


def cobertura_multifuente(articulo: dict, horas: int = 72) -> tuple[bool, list[str]]:
    """Verifica si un artículo de fuente poco confiable tiene cobertura extra.

    Returns:
        (pasa_filtro, fuentes_extra)
    """
    source = articulo.get("source", "").upper()
    source_conf = get_source_confidence(source)

    # ZO son hiperlocales — ningún otro medio cubre el mismo barrio
    if source in TIER_ZO:
        return True, []

    umbral = None
    for conf_max, req in sorted(COBERTURA_REQUISITOS.items()):
        if source_conf <= conf_max:
            umbral = req
            break

    if umbral is None:
        return True, []

    terminos = _extraer_terminos_clave(articulo.get("title", ""))
    if len(terminos) < 2:
        return False, []

    desde = (datetime.now() - timedelta(hours=horas)).isoformat()
    fuentes = _fuentes_cobertura(terminos, desde, source, horas=horas)

    # Filtrar fuentes con mayor o igual confianza
    fuentes_confiables = [
        f for f in fuentes
        if get_source_confidence(f) >= source_conf
    ]

    pasa = len(fuentes_confiables) >= umbral
    return pasa, fuentes_confiables


# ══════════════════════════════════════════════════════════════════════════
# Detector de contenido generado por IA
# ══════════════════════════════════════════════════════════════════════════

IA_GENERIC_PATTERNS = re.compile(
    r"(es importante destacar|cabe mencionar|en este sentido|"
    r"vale la pena señalar|no obstante|por otra parte|"
    r"es fundamental|es crucial|es relevante)",
    re.I,
)


def es_posible_ia(articulo: dict) -> float:
    """Devuelve 0-1. Si >= 0.6 se descarta automáticamente."""
    texto = _texto(articulo)
    if not texto or len(texto) < 60:
        return 0.0

    # Excepción: contenido con nombres de funcionarios públicos = probablemente real
    if re.search(
        r"\b(?:milei|adorni|kicillof|macri|bullrich|petri|"
        r"caputo|larreta|ritondo|pullaro|jalil|quintero|"
        r"katopodis|tolosa paz|de pedro|fernández\s+(?:alberto|aníbal)|"
        r"mass|grabois|moyano|baradel|"
        r"frigerio|bordet|eschi|valdés|"
        r"saenz|sad|suárez|corbacho|zorreguieta|"
        r"latorre|borrego|carrió|lousteau|"
        r"fujimori|keiko|bukele|lula|maduro|"
        r"trump|biden|putin|xi jinping|macron|scholz|"
        r"milei\s+(?:vet[oó]|firm[óo]|anunci[óo]|confirm[óo]|respald[óo])|"
        r"presidente\s+argentino|presidenta\s+argentina|"
        r"presidente\s+de\s+argentina)\b",
        texto, re.I):
        return 0.0

    sennales = 0
    total = 0

    entidades = len(re.findall(r'[A-Z][a-záéíóú]+(?:\s[A-Z][a-záéíóú]+)+', texto))
    if entidades < 2:
        sennales += 1
    total += 1

    numeros = len(re.findall(r'\d+[,.]?\d*', texto))
    if numeros < 1:
        sennales += 1
    total += 1

    if '"' not in texto and '«' not in texto and '\u201c' not in texto:
        sennales += 1
    total += 1

    gen_count = len(IA_GENERIC_PATTERNS.findall(texto))
    sennales += min(gen_count * 0.25, 1.0)

    oraciones = re.split(r'[.!?]', texto)
    if len(oraciones) >= 3:
        largos = [len(o.split()) for o in oraciones if o.strip()]
        if largos and (max(largos) - min(largos) <= 5):
            sennales += 1
    total += 1

    score = sennales / max(total, 1)

    source_score = get_source_confidence(articulo.get("source", "").upper())
    if source_score <= 3:
        score *= 1.3
    elif source_score >= 9:
        score *= 0.5

    return min(score, 1.0)


# ══════════════════════════════════════════════════════════════════════════
# Detector de propaganda política
# ══════════════════════════════════════════════════════════════════════════

TECNICAS_PROPAGANDA = {
    # Se excluye "dictadura" suelta porque aparece en cobertura legítima de DDHH/Memoria.
    "lenguaje_emotivo": re.compile(
        r"\b(?:escandalos[oa]s?|bochornos[oa]s?|nefast[oa]s?|héroes?|tiran[oa]s?)\b",
        re.I,
    ),
    "etiquetado": re.compile(
        r"populista|comunist[oa]|fascista|casta|empobrecedor|zurd[oa]",
        re.I,
    ),
    # Se excluye "históric[oa]" porque genera falsos positivos en fallos judiciales y fábricas recuperadas.
    "exageracion": re.compile(
        r"\b(?:nunca\s+antes|sin\s+precedentes|peor\s+de\s+la\s+historia)\b",
        re.I,
    ),
    "generalizacion": re.compile(
        r"todos\s+saben|la\s+mayoría\s+quiere|los\s+argentinos\s+(piensan|quieren|saben|están)",
        re.I,
    ),
    "falso_equilibrio": re.compile(
        r"mienten\s+los\s+dos|tienen\s+razón\s+y\s+no",
        re.I,
    ),
    "autoridad_vaga": re.compile(
        r"expertos\s+aseguran|fuentes\s+(confiables|oficiales)\s+(aseguran|confirmaron|indicaron|señalaron)",
        re.I,
    ),
    "conspiracion": re.compile(
        r"no\s+te\s+cuentan|los\s+medios\s+no\s+dicen|la\s+verdad\s+que\s+esconden",
        re.I,
    ),
}


def es_propaganda(articulo: dict) -> list[str]:
    """Detecta técnicas de propaganda. Devuelve lista de técnicas encontradas."""
    texto = _texto(articulo)
    if not texto:
        return []

    encontradas = []
    for nombre, patron in TECNICAS_PROPAGANDA.items():
        if patron.search(texto):
            encontradas.append(nombre)

    return encontradas


# ══════════════════════════════════════════════════════════════════════════
# Taxonomia de desinformacion (Wardle & Derakhshan, 2017)
# ══════════════════════════════════════════════════════════════════════════
#
# Marco: Information Disorder (Council of Europe, 2017)
# 3 tipos: misinformation (falsa SIN intencion de danar),
#          disinformation (falsa CON intencion),
#          malinformation (verdadera pero usada para danar)
# 7 subtipos (Wardle, 2017):
#   1. Satira/parodia (no danina, pero confundible)
#   2. Contenido enganoso (uso enganoso de info real)
#   3. Impostor (suplantacion de fuentes genuinas)
#   4. Fabricado (100% falso, disenado para danar)
#   5. Conexion falsa (titular no coincide con contenido)
#   6. Contexto falso (info real, contexto falso)
#   7. Contenido manipulado (info/imagen manipulada)

MISINFO_TYPES = {
    "satira_parodia": re.compile(
        r"(barcelona|pais de boludos|todo magallanes|el destape.*humor|"
        r"noticia.*sat[ií]rica|ficci[óo]n period[ií]stica)",
        re.I,
    ),
    "contenido_enganoso": re.compile(
        r"(esto es (lo que|todo lo que|lo (?:que )?no (?:te )?(?:dijeron|contaron))|"
        r"la verdad sobre|lo que no (?:te )?(?:dicen|muestran|cuentan)|"
        r"los medios (?:no )?(?:quieren|ocultan|esconden))",
        re.I,
    ),
    "conexion_falsa": re.compile(
        r"(?:"
        r"impactante|imperdible|no vas a creer|"
        r"mir[aá] lo que (?:pas[óo]|descubrieron)|"
        r"lo (?:que |)(?:nunca|jam[aá]s) te (?:dijeron|contaron|mostraron)"
        r")",
        re.I,
    ),
    "contexto_falso": re.compile(
        r"(?:"
        r"reviv[ióo]|resucit[óo]|"
        r"imagen.*(?:hist[óo]rica|in[eé]dita|nunca antes vista)|"
        r"video.*(?:hist[óo]rico|filtrado|exclusivo)"
        r")",
        re.I,
    ),
}


def clasificar_desinformacion(articulo: dict) -> dict:
    """Clasifica el tipo de desinformacion segun Wardle (2017).

    Returns:
        Dict con:
        - 'tipo': str | None (el tipo de desinformacion detectado)
        - 'detalles': list[str] (patrones que matchearon)
        - 'subtype': str (misinformation / disinformation / malinformation)
        - 'severidad': int (0-5, 5=maxima alarma)
    """
    texto = _texto(articulo)
    if not texto:
        return {"tipo": None, "detalles": [], "subtype": None, "severidad": 0}

    fuente = articulo.get("source", "").upper()

    # Excepcion: fuentes satiricas conocidas
    if fuente == "BARCELONA":
        return {
            "tipo": "satira_parodia",
            "detalles": ["Fuente satirica conocida"],
            "subtype": "misinformation",
            "severidad": 1,
        }

    encontradas = []
    for tipo, patron in MISINFO_TYPES.items():
        if patron.search(texto):
            encontradas.append(tipo)

    if not encontradas:
        return {"tipo": None, "detalles": [], "subtype": None, "severidad": 0}

    # Determinar subtipo y severidad
    severidad_map = {
        "satira_parodia": (1, "misinformation"),
        "contenido_enganoso": (3, "disinformation"),
        "conexion_falsa": (2, "disinformation"),
        "contexto_falso": (4, "disinformation"),
        "impostor": (5, "disinformation"),
        "fabricado": (5, "disinformation"),
        "manipulado": (4, "malinformation"),
    }

    max_sev = 0
    main_tipo = encontradas[0]
    main_subtype = "disinformation"
    for t in encontradas:
        sev, sub = severidad_map.get(t, (0, "disinformation"))
        if sev > max_sev:
            max_sev = sev
            main_tipo = t
            main_subtype = sub

    return {
        "tipo": main_tipo,
        "detalles": encontradas,
        "subtype": main_subtype,
        "severidad": max_sev,
    }


# ══════════════════════════════════════════════════════════════════════════
# Source credibility scoring (mejorado)
# ══════════════════════════════════════════════════════════════════════════
#
# Escala 0-10 combinando:
# - Base fija por fuente (SOURCE_CONFIDENCE)
# - Ajuste dinamico por historial de descartes (confidence_cache)
# - Tipo de fuente (wire > mainstream > comunitarias)
# - Penalizacion por clickbait/propaganda detectada

RELIABILITY_TIERS = {
    "wire": {"fuentes": TIER_CABLES_ES, "base": 9},
    "factcheck": {"fuentes": TIER_FACTCHECK, "base": 10},
    "wire_en": {"fuentes": TIER_CABLES_EN, "base": 7},
    "mainstream": {"fuentes": TIER_MAINSTREAM, "base": 6},
    "comunitarias": {"fuentes": TIER_COMUNITARIAS, "base": 5},
    "zo": {"fuentes": TIER_ZO, "base": 3},
    "infobae": {"fuentes": TIER_INFOBAE, "base": 3},
    "secundarias": {"fuentes": TIER_SECUNDARIAS, "base": 2},
}


def get_credibility_score(articulo: dict) -> dict:
    """Calcula score de credibilidad compuesto para un articulo.

    Considera: confianza base de la fuente + ajuste historico
    + penalizaciones por contenido detectado.

    Returns:
        Dict con:
        - 'score': float (0-10)
        - 'tier': str
        - 'penalties': list[str]
        - 'source_confidence': int
    """
    source = articulo.get("source", "").upper()
    penalties = []

    # Base: confianza de fuente
    base = get_source_confidence(source)

    # Penalizaciones
    if es_clickbait(articulo):
        base -= 1
        penalties.append("clickbait")

    if es_publinota(articulo):
        base -= 2
        penalties.append("publinota")

    if es_posible_ia(articulo) >= 0.6:
        base -= 2
        penalties.append("posible_ia")

    propagandas = es_propaganda(articulo)
    if propagandas:
        base -= min(len(propagandas) * 0.5, 2)
        penalties.append(f"propaganda:{','.join(propagandas)}")

    # Bonus por ser wire
    if source in TIER_CABLES_ES:
        base += 1
    elif source in TIER_CABLES_EN:
        base += 0.5

    # Determinar tier
    tier = "desconocida"
    for name, info in RELIABILITY_TIERS.items():
        if source in info["fuentes"]:
            tier = name
            break

    return {
        "score": round(max(0, min(10, base)), 1),
        "tier": tier,
        "penalties": penalties,
        "source_confidence": get_source_confidence(source),
    }


# ══════════════════════════════════════════════════════════════════════════
# Score de noticiabilidad comunitaria (SSOT ranking editorial)
# ══════════════════════════════════════════════════════════════════════════

_PROCESOS_COMUNITARIOS_EJES: dict[str, re.Pattern[str]] = {
    "cooperativismo_economia_popular": re.compile(
        r"\b(?:cooperativ\w*|mutual(?:es)?|f[áa]brica\s+recuperada|empresa\s+recuperada|"
        r"autogesti[óo]n|econom[íi]a\s+popular|econom[íi]a\s+social|econom[íi]a\s+solidaria|"
        r"feria\s+popular|agricultura\s+familiar|canasta\s+popular|"
        r"comedor(?:es)?\s+(?:comunitari\w*|popular\w*|barrial\w*)|"
        r"merendero\w*|olla\s+popular|banco\s+de\s+alimentos|emprendimiento\s+cooperativo)\b",
        re.I,
    ),
    "trabajo_y_prevision": re.compile(
        r"\b(?:paritari\w*|salari\w*|despido\w*|suspensi[óo]n(?:es)?\s+laboral\w*|"
        r"reforma\s+laboral|precari\w*|convenio\s+colectivo|accidente\s+laboral|"
        r"salud\s+laboral|cierre\s+de\s+(?:planta|f[áa]brica)|conciliaci[óo]n\s+obligatoria|"
        r"jubilad\w*|jubilaci[óo]n|previsional\w*|haberes|pami|anses|"
        r"reclamo\s+salarial|empleo\s+formal|trabajador(?:es|as)?)\b",
        re.I,
    ),
    "ambiente_bienes_comunes": re.compile(
        r"\b(?:agrot[óo]xic\w*|glifosat\w*|fumigaci[óo]n\w*|megaminer[íi]a|extractivis\w*|"
        r"humedal\w*|deforestaci[óo]n|desmonte\w*|incendio\w*\s+forestal\w*|"
        r"agua\s+(?:segura|potable|contaminada)|contaminaci[óo]n|cuenca|"
        r"fracking|glaciar\w*|bienes\s+comunes|agroecolog\w*|cambio\s+clim[áa]tico|"
        r"sequ[íi]a\w*|inundaci[óo]n\w*|crecida\s+del\s+r[íi]o|residuos|basural\w*|pesticida\w*)\b",
        re.I,
    ),
    "ddhh_memoria_genero": re.compile(
        r"(?:\bderechos\s+humanos\b|(?<!\w)dd\.?\s*hh\.?(?!\w)|\blesa\s+humanidad\b|"
        r"\bgenocidio\b|\bjuicio\s+por\s+la\s+verdad\b|\bmemoria,?\s+verdad\s+y\s+justicia\b|"
        r"\b(?:sitio|espacio|pol[íi]ticas?)\s+de\s+memoria\b|\bdesaparecid\w*\b|"
        r"\bniet[oa]\s+recuperad\w*\b|\b(?:madres|abuelas)\s+de\s+plaza\b|"
        r"\bviolencia\s+institucional\b|\bgatillo\s+f[áa]cil\b|\brepresi[óo]n\b|"
        r"\babuso\s+policial\b|\btortura\w*\b|\bdetenci[óo]n(?:es)?\s+arbitraria\w*\b|"
        r"\bfemicidi\w*\b|\bfeminicidi\w*\b|\btravesticidi\w*\b|\btransfemicidi\w*\b|"
        r"\bviolencia\s+(?:de\s+g[ée]nero|machista)\b|\baborto\s+legal\b|"
        r"\binterrupci[óo]n\s+voluntaria\s+del\s+embarazo\b|\bdiversidad\s+sexual\b|"
        r"\blgbti?q?\+?\b|\bracismo\b|\bxenofobia\b)",
        re.I,
    ),
    "salud_educacion_publica": re.compile(
        r"\b(?:salud\s+p[úu]blica|hospital\s+p[úu]blico|hospital(?:es)?|sala\s+de\s+salud|"
        r"salita|vacunaci[óo]n|medicamento\w*|obra\s+social|ley\s+de\s+salud\s+mental|"
        r"sedronar|emergencia\s+sanitaria|educaci[óo]n\s+p[úu]blica|escuela\s+p[úu]blica|"
        r"escuela(?:s)?|universidad(?:es)?\s+(?:p[úu]blicas?|nacionales?)|"
        r"presupuesto\s+universitario|financiamiento\s+universitario|"
        r"becas?\s+(?:estudiantiles?|progresar|universitarias?)|docente(?:s)?|"
        r"comedor\s+escolar|infraestructura\s+escolar|conicet|ciencia\s+p[úu]blica)\b",
        re.I,
    ),
    "habitat_tarifas_transporte": re.compile(
        r"\b(?:vivienda\s+(?:digna|social|popular)|alquiler(?:es)?|desalojo\w*|"
        r"toma\s+de\s+tierras|urbanizaci[óo]n|barrios?\s+populares?|renabap|"
        r"tierra\s+y\s+vivienda|h[áa]bitat|tarifazo\w*|"
        r"tarifas?\s+(?:el[ée]ctricas?|p[úu]blicas?|diferenciales?|de\s+"
        r"(?:luz|gas|agua|transporte|energ[íi]a|servicios?|colectivos?))|"
        r"boleta(?:s)?\s+de\s+(?:luz|gas|agua)|"
        r"aumento\s+del?\s+(?:boleto|pasaje|subte|colectivo|tren|luz|gas|agua)|"
        r"corte\s+de\s+(?:luz|agua|gas|energ[íi]a)|transporte\s+p[úu]blico|"
        r"frecuencia\s+de\s+(?:colectivos?|trenes?)|"
        r"boleto\s+(?:estudiantil|educativo|social|m[íi]nimo)|subsidio\w*)\b",
        re.I,
    ),
}

_PROTAGONISMO_POPULAR_EJES: dict[str, re.Pattern[str]] = {
    "accion_colectiva": re.compile(
        r"\b(?:asamblea\w*|movilizaci[óo]n\w*|marcha\w*|protesta\w*|reclamo\w*|"
        r"paro|huelga\w*|corte\s+de\s+(?:ruta|calle|puente|acceso)|piquete\w*|"
        r"abrazo\s+(?:simb[óo]lico|al\s+hospital|a\s+la\s+escuela)|"
        r"festival\s+solidario|recurso\s+de\s+amparo|amparo\s+judicial|"
        r"campa[ñn]a\s+por|autoconvocad\w*|petitorio\w*|vigilia|ruidazo|bocinazo|plenario)\b",
        re.I,
    ),
    "sujetos_populares": re.compile(
        r"\b(?:vecin[oa]s|trabajador(?:es|as)|estudiantes?|jubilad[oa]s|"
        r"familias?\s+(?:de\s+la\s+escuela|del\s+barrio|damnificadas?|desalojadas?|evacuadas?)|"
        r"comunidad(?:es)?\s+(?:educativa|local|barrial|ind[íi]gena|originaria|rural|"
        r"mapuche|wich[íi]|qom|guaran[íi]|kolla)|inquilin[oa]s|"
        r"peque[ñn][oa]s\s+productor(?:es|as)|chacarero\w*|campesin[oa]s|"
        r"cartoner[oa]s|reciclador(?:es|as)|vendedor(?:es|as)\s+ambulantes?|"
        r"enfermer[oa]s|docentes?|maestr[oa]s|madres\s+y\s+padres|delegad[oa]s|"
        r"desocupad[oa]s|migrantes?|personas?\s+con\s+discapacidad)\b",
        re.I,
    ),
    "actores_organizados": re.compile(
        r"\b(?:sindicat\w*|gremio\w*|cooperativa\w*|mutual\w*|movimiento\s+social|"
        r"organizaci[óo]n(?:es)?\s+(?:sociales?|barriales?|comunitarias?|"
        r"de\s+derechos\s+humanos|ambientales?|ind[íi]genas?|estudiantiles?|"
        r"feministas?|sindicales?|populares?)|centro\s+de\s+estudiantes|"
        r"comisi[óo]n\s+interna|cuerpo\s+de\s+delegados|federaci[óo]n|confederaci[óo]n|"
        r"cgt|cta|ate|ctep|utep|fedun|conadu|suteba|ademys|uocra|uom|ctera|atilra|sipreba|"
        r"red\s+de\s+(?:comedores|vecinos|organizaciones|mujeres|docentes|salud)|"
        r"foro\s+(?:ambiental|social|por\s+la\s+salud|de\s+la\s+ni[ñn]ez)|"
        r"mesa\s+de\s+trabajo|asociaci[óo]n\s+civil|biblioteca\s+popular|club\s+de\s+barrio)\b",
        re.I,
    ),
    "pueblos_territorios": re.compile(
        r"\b(?:pueblos?\s+originarios?|pueblos?\s+ind[íi]genas?|mapuche\w*|qom|wich[íi]|"
        r"guaran[íi]\w*|kolla\w*|diaguita\w*|tehuelche\w*|ranquel\w*|"
        r"comunidad(?:es)?\s+ancestral(?:es)?|barrio\s+popular|villa\s+\d+|"
        r"asentamiento\w*|territorios?\s+(?:ind[íi]genas?|ancestral(?:es)?|comunitarios?|"
        r"barriales?|rurales?)|en\s+el\s+territorio|defensa\s+del\s+territorio|"
        r"interior\s+del\s+pa[íi]s|rural\w*|paraje\w*|comuna\s+\d+|zona\s+oeste|"
        r"conurbano|patagoni\w*|litoral|noa|nea|cuyo)\b",
        re.I,
    ),
}

_CITA_TEXTUAL_RE = re.compile(r'(?:"[^"]{8,}"|“[^”]{8,}”|«[^»]{8,}»)')
_VERBO_DECLARATIVO_RE = re.compile(
    r"\b(?:dijo|dijeron|afirm[óo]|afirmaron|se[ñn]al[óo]|se[ñn]alaron|"
    r"explic[óo]|explicaron|denunci[óo]|denunciaron|sostuvo|sostuvieron|"
    r"expres[óo]|expresaron|indic[óo]|indicaron|manifest[óo]|manifestaron|"
    r"advirti[óo]|advirtieron|reclam[óo]|reclamaron|relat[óo]|relataron|"
    r"cont[óo]|contaron|remarc[óo]|remarcaron|asegur[óo]|aseguraron|"
    r"subray[óo]|subrayaron|agreg[óo]|agregaron|apunt[óo]|apuntaron)\b",
    re.I,
)
_CIFRA_CONCRETA_RE = re.compile(
    r"(?:\$\s*\d+|\b\d{1,3}(?:\.\d{3})+\b|"
    r"\b\d+(?:[.,]\d+)?\s*(?:%|por\s+ciento|pesos|d[óo]lares|millones?|mil\b|"
    r"familias?|trabajador(?:es|as)|vecin[oa]s|docentes?|alumnos?|camas?|"
    r"viviendas?|hect[áa]reas?|d[íi]as?|meses?|a[ñn]os?|horas?|kg|toneladas?|km)\b)",
    re.I,
)
_ORACION_COMPLETA_RE = re.compile(r"[A-Za-zÁÉÍÓÚÑáéíóúñ0-9][.!?](?:\s|$)")


def _normalizar_titulo_blindspot(titulo: str) -> str:
    return " ".join((titulo or "").lower().split())


def _base_fuente_score(raw_source: str) -> float:
    """Puntaje base según los subconjuntos editoriales de source_policy.py."""
    partes = [p.strip().upper() for p in (raw_source or "").split(",") if p.strip()]
    if not partes:
        return 0.0
    mejor = 0.0
    for s in partes:
        if s in COMUNITARIAS_AR:
            val = 16.0
        elif s in SUR_GLOBAL_SOURCES:
            val = 14.0
        elif s in ZO_STRICT:
            val = 13.0
        elif s in TIER_FACTCHECK:
            val = 10.0
        elif s in ZO_OTHER:
            val = 7.0
        elif s in CABLES_REF_ES:
            val = 6.0
        elif s in CABLES_REF_EN:
            val = 4.0
        elif s in MAINSTREAM_CONTRASTE and s not in TIER_INFOBAE:
            val = 2.0
        else:
            val = 0.0
        if val > mejor:
            mejor = val
    return mejor


def score_noticiabilidad_comunitaria(
    articulo: dict,
    *,
    is_blindspot: bool = False,
    blindspot_ids: set[int] | None = None,
    blindspot_titles: set[str] | None = None,
    return_breakdown: bool = False,
) -> float | dict:
    """Puntúa la noticiabilidad comunitaria en escala [0.0, 100.0].

    Función pura que prioriza procesos sociales/comunitarios, protagonismo
    popular/territorial (AMARC Cap. 3), cobertura blindspot frente al mainstream
    y calidad informativa sin sesgo hacia textos excesivamente largos.
    """
    titulo = (articulo.get("title") or "").strip()
    preview_limpio = _limpiar_preview(articulo.get("preview") or "")
    texto_completo = f"{titulo} {preview_limpio}".strip()

    # 1. Base por fuente (soporta clusters "ANRED, LAVACA")
    base_fuente = _base_fuente_score(articulo.get("source") or "")

    # 2. Procesos sociales/comunitarios (0..+32, cap duro)
    procesos = 0.0
    procesos_ejes: list[str] = []
    for eje, patron in _PROCESOS_COMUNITARIOS_EJES.items():
        if patron.search(titulo):
            procesos += 8.0
            procesos_ejes.append(eje)
        elif patron.search(preview_limpio):
            procesos += 5.0
            procesos_ejes.append(eje)
    procesos = min(procesos, 32.0)

    # 3. Protagonismo popular/territorial (0..+20, cap duro)
    protagonismo = 0.0
    protagonismo_ejes: list[str] = []
    for eje, patron in _PROTAGONISMO_POPULAR_EJES.items():
        if patron.search(titulo):
            protagonismo += 5.0
            protagonismo_ejes.append(eje)
        elif patron.search(preview_limpio):
            protagonismo += 3.0
            protagonismo_ejes.append(eje)
    if _CITA_TEXTUAL_RE.search(texto_completo) and _VERBO_DECLARATIVO_RE.search(texto_completo):
        protagonismo += 4.0
        protagonismo_ejes.append("cita_directa_voz")
    protagonismo = min(protagonismo, 20.0)

    # 4. Calidad informativa anti-sesgo de longitud (-12..+14)
    prev_len = len(preview_limpio)
    if prev_len < 50:
        calidad = -12.0
    elif prev_len < 100:
        calidad = 2.0
    elif prev_len < 220:
        calidad = 6.0
    else:
        calidad = 8.0
    if _CIFRA_CONCRETA_RE.search(texto_completo):
        calidad += 3.0
    if (
        prev_len >= 60
        and " " in preview_limpio
        and not preview_limpio.endswith(("...", "…"))
        and _ORACION_COMPLETA_RE.search(preview_limpio)
    ):
        calidad += 3.0

    # 5. Penalizaciones (-55..0)
    penalizaciones = 0.0
    pen_detalle: list[str] = []
    if es_policial_domestico(articulo):
        penalizaciones -= 25.0
        pen_detalle.append("policial_domestico")
    if es_autoayuda(articulo):
        penalizaciones -= 25.0
        pen_detalle.append("autoayuda")
    if es_guia_compra_seo(articulo):
        penalizaciones -= 25.0
        pen_detalle.append("guia_compra_seo")
    if procesos == 0.0 and protagonismo == 0.0 and es_lifestyle(articulo):
        penalizaciones -= 18.0
        pen_detalle.append("lifestyle")
    if es_soft_news(articulo) or es_clickbait(articulo):
        penalizaciones -= 15.0
        pen_detalle.append("soft_news_o_clickbait")
    if procesos == 0.0 and protagonismo == 0.0 and es_interna_partidaria_vacia(articulo):
        penalizaciones -= 12.0
        pen_detalle.append("interna_partidaria_vacia")
    tecnicas_prop = es_propaganda(articulo)
    if tecnicas_prop:
        pen_prop = min(4.0 * len(tecnicas_prop), 10.0)
        penalizaciones -= pen_prop
        pen_detalle.append(f"propaganda:{len(tecnicas_prop)}")
    if es_posible_ia(articulo) >= 0.6:
        penalizaciones -= 8.0
        pen_detalle.append("posible_ia")
    penalizaciones = max(-55.0, penalizaciones)

    # 6. Blindspot (0 o +18; anulado si penalizaciones <= -15)
    art_id = articulo.get("id")
    norm_title = _normalizar_titulo_blindspot(titulo)
    es_bs_match = bool(
        is_blindspot
        or (art_id is not None and blindspot_ids and art_id in blindspot_ids)
        or (norm_title and blindspot_titles and norm_title in blindspot_titles)
    )
    blindspot_bonus = 18.0 if (es_bs_match and penalizaciones > -15.0) else 0.0

    total = base_fuente + procesos + protagonismo + blindspot_bonus + calidad + penalizaciones
    score = round(max(0.0, min(100.0, total)), 2)

    if return_breakdown:
        return {
            "score": score,
            "base_fuente": base_fuente,
            "procesos": procesos,
            "procesos_ejes": procesos_ejes,
            "protagonismo": protagonismo,
            "protagonismo_ejes": protagonismo_ejes,
            "blindspot": blindspot_bonus,
            "is_blindspot": blindspot_bonus > 0.0,
            "calidad": calidad,
            "penalizaciones": penalizaciones,
            "penalizaciones_detalle": pen_detalle,
        }
    return score


# ══════════════════════════════════════════════════════════════════════════
# Blindspot detection (Ground News-style)
# ══════════════════════════════════════════════════════════════════════════
#
# Detecta temas que estan siendo cubiertos por fuentes comunitarias/alternativas
# pero NO por el mainstream (Clarin, La Nacion, Pagina12, Infobae).
#
# Inspirado en el "Blindspot" de Ground News: muestra qué lado del espectro
# NO está cubriendo una noticia.

BLINDSPOT_MAINSTREAM = TIER_MAINSTREAM | TIER_INFOBAE
BLINDSPOT_ALTERNATIVAS = (
    TIER_COMUNITARIAS | {"NODAL", "PRENSALATINA", "IPS_EN", "IPS_NOTICIAS", "PROGRESSIVEINTL"}
)


def detectar_blindspots(articulos: list[dict], horas: int = 72) -> list[dict]:
    """Detecta temas cubiertos por alternativas pero no por mainstream.

    Optimizado: una sola conexion SQL, consultas agrupadas con IN,
    sin N×M queries individuales.

    Args:
        articulos: Lista de artículos (tipicamente de las últimas N horas)
        horas: Ventana de tiempo para buscar cobertura

    Returns:
        Lista de dicts con:
        - 'id': int | None (id del artículo si está disponible)
        - 'titulo': str (titulo representativo)
        - 'fuente_alternativa': str (fuente que lo cubre)
        - 'tema': str (keywords del tema)
        - 'mainstream_ausente': bool
        - 'fuentes_mainstream': list[str] (fuentes mainstream que lo cubren, si alguna)
    """
    desde = (datetime.now() - timedelta(hours=horas)).strftime("%Y-%m-%d %H:%M:%S")
    blindspots = []
    mainstream_list = sorted(BLINDSPOT_MAINSTREAM)
    placeholders = ",".join("?" for _ in mainstream_list)
    url_exclude = SQL_URL_EXCLUDE.strip()

    conn = None
    try:
        conn = sqlite3.connect(DB_PATH)
        for art in articulos:
            source = (art.get("source") or "").upper().split(",")[0].strip()

            # Solo evaluar desde fuentes alternativas
            if source not in BLINDSPOT_ALTERNATIVAS:
                continue

            terminos = _extraer_terminos_clave(art.get("title", ""))
            if len(terminos) < 2:
                continue

            # Buscar si el mainstream cubre el mismo tema: una sola query con IN
            like_clauses = " AND ".join("title LIKE ?" for _ in terminos)
            params = [f"%{t}%" for t in terminos] + mainstream_list + [desde]
            cur = conn.execute(f"""
                SELECT DISTINCT source FROM articles
                WHERE {like_clauses}
                  AND UPPER(source) IN ({placeholders})
                  AND datetime(scraped_at) >= datetime(?)
                  AND {url_exclude}
            """, params)
            mainstream_sources = [row[0] for row in cur.fetchall()]

            if not mainstream_sources:
                blindspots.append({
                    "id": art.get("id"),
                    "titulo": art.get("title", ""),
                    "fuente_alternativa": source,
                    "tema": ", ".join(terminos[:3]),
                    "mainstream_ausente": True,
                    "fuentes_mainstream": [],
                })
    except Exception:
        pass
    finally:
        if conn is not None:
            conn.close()

    return blindspots
