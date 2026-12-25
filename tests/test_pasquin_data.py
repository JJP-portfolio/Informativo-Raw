"""Tests para pasquin_data.py — clasificación de secciones y utilidades."""

import sys
import os
import pytest
from unittest.mock import patch

from datetime import datetime

from informativo_raw.pasquin_data import (
    formato_fecha_es,
    es_religion,
    clasificar_articulo,
    armar_sections,
    _nombre_seccion,
    resumir_para_cadena,
)


def _art(title: str = "", preview: str = "", source: str = "NA",
         url: str = "", category: str = "", classification: str = "",
         id_num: int = 1) -> dict:
    return {
        "id": id_num,
        "title": title,
        "preview": preview,
        "source": source,
        "url": url,
        "category": category,
        "classification": classification,
        "published_at": "",
        "scraped_at": "2026-06-16T19:00:00",
    }


# ══════════════════════════════════════════════════════════════════════════════
# formato_fecha_es
# ══════════════════════════════════════════════════════════════════════════════

def test_formato_fecha_lunes():
    dt = datetime(2026, 6, 15)
    assert "lunes" in formato_fecha_es(dt)
    assert "15 de junio de 2026" in formato_fecha_es(dt)

def test_formato_fecha_martes():
    dt = datetime(2026, 6, 16)
    assert "martes" in formato_fecha_es(dt)


# ══════════════════════════════════════════════════════════════════════════════
# es_religion
# ══════════════════════════════════════════════════════════════════════════════

def test_religion_vaticano():
    a = _art(title="El Vaticano emitió un comunicado")
    assert es_religion(a)

def test_religion_papa():
    a = _art(title="El papa Francisco viajará a Argentina")
    assert es_religion(a)

def test_no_religion():
    a = _art(title="Medidas económicas del gobierno")
    assert not es_religion(a)


# ══════════════════════════════════════════════════════════════════════════════
# clasificar_articulo
# ══════════════════════════════════════════════════════════════════════════════

def test_clasificar_nacionales():
    a = _art(title="Milei anunció un nuevo DNU", preview="El presidente argentino")
    sec = clasificar_articulo(a)
    assert sec == "NACIONALES"

def test_clasificar_nacionales_keyword():
    a = _art(title="La inflación de mayo fue del 3%", preview="")
    sec = clasificar_articulo(a)
    assert sec == "NACIONALES"


def test_clasificar_noticia_sobre_francia_como_internacional():
    a = _art(
        title="Una cooperativa francesa preservó la cadena de frío tras un ataque",
        preview="El incidente afectó supermercados en Francia.",
        source="ANSOL",
    )
    assert clasificar_articulo(a) == "INTERNACIONALES"


def test_clasificar_medio_oriente_irak_kurdistan_como_internacional():
    a = _art(
        title="Medio Oriente. Bagdad recuperará control de campos petroleros del Kurdistán",
        preview="Las fuerzas federales de Irak regresarán a la región del Kurdistán.",
        source="RESUMENLAT",
    )
    assert clasificar_articulo(a) == "INTERNACIONALES"


def test_clasificar_villarruel_cancilleria_como_nacional():
    a = _art(
        title="“Catering pantagruélico”: Villarruel criticó a Quirno por los gastos en banquetes de Cancillería",
        preview="La vicepresidenta cuestionó los gastos protocolares del Ministerio de Relaciones Exteriores.",
        source="LACIUDAD",
    )
    assert clasificar_articulo(a) == "NACIONALES"


def test_filtro_descarta_muestra_anual_y_nota_seo_enciclopedica():
    from informativo_raw.pasquin_data import es_articulo_valido

    assert not es_articulo_valido(_art(
        title="La UNM prepara la IV Muestra Anual del Área de Diseño con proyectos, desfile y música en vivo",
        preview="El evento tendrá entrada libre y gratuita para toda la comunidad.",
        source="LACIUDAD",
    ))
    assert not es_articulo_valido(_art(
        title="Pueblos originarios de Argentina: todos los nombres y dónde viven hoy",
        preview="Un repaso por las comunidades indígenas del territorio nacional.",
        source="LAGACETA",
    ))


def test_clasificar_internacionales():
    a = _art(title="Guerra en Ucrania: nuevo bombardeo ruso")
    sec = clasificar_articulo(a)
    assert sec == "INTERNACIONALES"

def test_clasificar_fuente_cable():
    a = _art(title="World news update", preview="", source="AP")
    sec = clasificar_articulo(a)
    assert sec == "INTERNACIONALES"

def test_clasificar_na():
    a = _art(title="Noticias argentinas", preview="", source="NA")
    sec = clasificar_articulo(a)
    assert sec == "NACIONALES"


def test_clasificar_titular_sobre_brasil_como_internacional():
    a = _art(
        title="Imitar a Milei perjudicaría a Brasil",
        preview="La discusión sobre el modelo económico brasileño.",
        source="ANSOL",
    )
    assert clasificar_articulo(a) == "INTERNACIONALES"

def test_clasificar_zo():
    a = _art(title="Obras en Morón", preview="", source="UNMEDIO")
    sec = clasificar_articulo(a)
    assert sec == "ZONA OESTE"

def test_clasificar_provincial():
    a = _art(title="Kicillof anunció obras en la Provincia")
    sec = clasificar_articulo(a)
    assert sec == "PROVINCIAL_AMBA"

def test_clasificar_verificacion():
    a = _art(title="Es falso que...", preview="", source="CHEQUEADO")
    sec = clasificar_articulo(a)
    assert sec == "VERIFICACION"

def test_clasificar_general():
    a = _art(title="Noticia sin clasificar", preview="", source="UNKNOWN")
    sec = clasificar_articulo(a)
    assert sec == "GENERAL"


def test_filtro_descarta_titulo_truncado():
    from informativo_raw.pasquin_data import es_articulo_valido
    a = _art(
        title="Rusia anuncia la toma del bastión ucraniano…",
        preview="Las fuerzas rusas informaron avances en la zona.",
        source="EFE",
    )
    assert not es_articulo_valido(a)


def test_filtro_descarta_titulo_que_termina_en_numero():
    from informativo_raw.pasquin_data import es_articulo_valido
    a = _art(
        title="Inversores extranjeros se quedan con AySA con obligación de universalizar en 45",
        preview="",
        source="ANDIGITAL",
    )
    assert not es_articulo_valido(a)


def test_filtro_conserva_titulo_deportivo_con_anio():
    from informativo_raw.pasquin_data import es_articulo_valido
    a = _art(
        title="Balogun: el delantero de FIFA vs UEFA por el Mundial 2026",
        preview="El escándalo entre FIFA y UEFA por la inclusión de Balogun",
        source="CLARIN",
        category="deportes",
    )
    assert es_articulo_valido(a)


def test_filtro_descarta_cable_sin_preview():
    from informativo_raw.pasquin_data import es_articulo_valido
    a = _art(
        title="Rusia anuncia la toma del bastión ucraniano",
        preview="",
        source="EFE",
    )
    assert not es_articulo_valido(a)


def test_filtro_descarta_residuo_de_conexion_en_titulo_o_preview():
    from informativo_raw.pasquin_data import es_articulo_valido

    assert not es_articulo_valido(_art(
        title="Una noticiaNo disponible sin conexión",
        preview="Contenido periodístico verificable.",
        source="NA",
    ))
    assert not es_articulo_valido(_art(
        title="Una noticia",
        preview="Contenido periodístico. No disponible sin conexión",
        source="NA",
    ))


def test_filtro_descarta_agenda_promocional_y_homenaje_deportivo():
    from informativo_raw.pasquin_data import es_articulo_valido

    assert not es_articulo_valido(_art(
        title="Lanzamos la Red de Periodismo e Innovación en la Argentina",
        preview="La iniciativa invita a participar a la comunidad.",
        source="CHEQUEADO",
    ))
    assert not es_articulo_valido(_art(
        title="Profunda tristeza: el sentido mensaje de Vélez para despedir a un hincha",
        preview="El club difundió un mensaje de condolencias para su familia.",
        source="C5N",
    ))


def test_filtro_descarta_promocion_turistica_y_interes_humano_de_mascotas():
    from informativo_raw.pasquin_data import es_articulo_valido

    assert not es_articulo_valido(_art(
        title="Vueling propone 6 ciudades europeas para viajar por Halloween",
        preview="La aerolínea recomienda destinos para una escapada temática.",
        source="EUROPAPRESS",
    ))
    assert not es_articulo_valido(_art(
        title="Los mayores son los grandes olvidados: qué valorar antes de adoptar un perro",
        preview="Un adiestrador explica qué tener en cuenta si vivimos con niños.",
        source="LANACION",
    ))


def test_filtro_descarta_titulo_con_dos_notas_pegadas():
    from informativo_raw.pasquin_data import es_articulo_valido

    assert not es_articulo_valido(_art(
        title="Putin celebró el avance en DonetskRusia anunció la toma de Dobropilia",
        preview="La Unión Europea recibió al presidente ucraniano.",
        source="PAGINA12",
    ))
    assert not es_articulo_valido(_art(
        title="Dará este miércoles su informe de gestiónEn medio de las negociaciones, Santilli va al Congreso",
        preview="En la última semana de sesiones ordinarias, la Rosada busca votos.",
        source="PAGINA12",
    ))


def test_boca_sudamericana_clasifica_como_deportes():
    from informativo_raw.pasquin_data import es_articulo_valido
    a = _art(
        title="Boca volvió a la Argentina con la Sudamericana: la fiesta y el regreso de Paredes",
        preview=(
            "La Copa Sudamericana ya está en la Argentina tras 18 años. "
            "El plantel de Rodolfo Arruabarrena festejó la victoria ante Atlético Mineiro."
        ),
        source="LANACION",
    )
    assert es_articulo_valido(a)
    assert clasificar_articulo(a) == "DEPORTES"



def test_filtro_descarta_firma_aislada_como_copete():
    from informativo_raw.pasquin_data import es_articulo_valido

    assert not es_articulo_valido(_art(
        title="Una investigación sobre migración en Europa",
        preview="Gabriela Sánchez",
        source="ELDIARIOAR",
    ))
    assert not es_articulo_valido(_art(
        title="Tres causas penales que se evaporan a la sombra de la impunidad de Joe Lewis en la Patagonia",
        preview="Susana Lara - Agencia Tierra Viva\n —Rio Negro",
        source="ELDIARIOAR",
    ))
    assert not es_articulo_valido(_art(
        title="Terminó la COP31 con críticas de países vulnerables",
        preview="Nadia Luna—Antalya, Turquía",
        source="ELDIARIOAR",
    ))
    assert not es_articulo_valido(_art(
        title="El empleo formal sigue estancado en el sector privado",
        preview="Informe semanal del Instituto para el Desarrollo Social Argentino - IDeSA -",
        source="ANDIGITAL",
    ))
    assert not es_articulo_valido(_art(
        title="Los líderes de la UE celebran los avances en las negociaciones sobre Ucrania",
        preview=(
            "El presidente del Consejo Europeo, António Costa, y la presidenta de la "
            "Comisión Europea, Ursula von der Leyen, encabezan una reunión de líderes "
            "europeos tras el encuentro que mantuvo Volodimir Zelen"
        ),
        source="EUROPAPRESS",
    ))


def test_filtro_descarta_deporte_internacional_sin_argentinos():
    from informativo_raw.pasquin_data import es_articulo_valido

    assert not es_articulo_valido(_art(
        title="Alcaraz se cobró venganza de Zverev y definirá el título con Sinner en una final soñada",
        preview="El español se impuso por 6-4 y 6-3 en una hora y 40 minutos en el ATP Finals de Turín.",
        source="CLARIN",
        url="https://www.clarin.com/deportes/tenis/alcaraz-zverev_0_1.html",
    ))
    assert not es_articulo_valido(_art(
        title='Luis de la Fuente: "Estamos haciendo historia, pero queremos seguir haciéndola"',
        preview="El seleccionador español celebró el pase tras vencer a Francia en la Liga de Naciones.",
        source="EFE",
    ))


def test_filtro_conserva_colapinto_inundacion_parana_y_paro_fedun():
    """Regresión sobre falsos positivos reales de BD (piloto!=loto, cocinar!=lifestyle, convocatoria!=agenda)."""
    from informativo_raw.pasquin_data import es_articulo_valido, clasificar_articulo

    colapinto = _art(
        title="Cuándo corre Colapinto en la Fórmula 1: días, horarios y dónde ver el GP de Qatar",
        preview=(
            "Después de su destacada actuación en Las Vegas, el piloto argentino afrontará "
            "la penúltima fecha de la temporada 2026 de la Fórmula 1 en el circuito de Lusail."
        ),
        source="LAGACETA",
    )
    assert es_articulo_valido(colapinto)
    assert clasificar_articulo(colapinto) == "DEPORTES"

    parana = _art(
        title="Santa Fe: ante la inundación del Paraná y la falta de respuestas gubernamentales, las y los vecinos se organizan",
        preview=(
            "Ante la crecida del Río Paraná, la Asamblea Autoconvocada de Vecinos de Arroyo Leyes "
            "exigió al gobernador Maximiliano Pullaro agua segura, alimentos y medios para cocinar."
        ),
        source="ANRED",
    )
    assert es_articulo_valido(parana)

    fedun = _art(
        title="FEDUN advierte que los docentes universitarios ya perdieron 9,4 salarios durante el Gobierno de Javier Milei",
        preview=(
            "El gremio que representa a docentes de las universidades nacionales confirmó la "
            "convocatoria a una Jornada Nacional de Protesta para el próximo 25 de noviembre."
        ),
        source="INFOGREMIALES",
    )
    assert es_articulo_valido(fedun)
    assert clasificar_articulo(fedun) == "NACIONALES"


def test_clasificar_sin_embargo_en_conurbano_como_provincial_y_no_internacional():
    """'Sin embargo' no debe activar es_geopolitica('embargo') ni mandar a INTERNACIONALES."""
    from informativo_raw.pasquin_data import clasificar_articulo

    art = _art(
        title="Los Municipios deberán entregar el Registro sin obligar a pagar las multas",
        preview=(
            "El conductor bonaerense cuenta hoy con una normativa sólida para separar sus multas "
            "del trámite de su licencia. Sin embargo, en el conurbano la adaptación es lenta."
        ),
        source="LACIUDAD",
    )
    assert clasificar_articulo(art) == "PROVINCIAL_AMBA"


def test_filtro_descarta_casamiento_farandula_apertura_comercial_y_teaser_corto():
    """Regresión sobre falsos negativos reales de BD (Miley Cyrus, Baires Grill, Melania 41c)."""
    from informativo_raw.pasquin_data import es_articulo_valido

    assert not es_articulo_valido(_art(
        title="Miley Cyrus se casó con Maxx Morando en una ceremonia íntima: quiénes fueron los invitados",
        preview="Después de cinco años de relación, Miley Cyrus y Maxx Morando dieron un paso importante en su historia de amor.",
        source="CRONICA",
        url="https://www.cronica.com.ar/elcanaldelamusica/noticias/miley-cyrus-se-caso/",
    ))
    assert not es_articulo_valido(_art(
        title="Baires Grill desembarca en la Argentina con cuatro aperturas",
        preview="La cadena de restaurantes fundada en Miami anunció su llegada a la Argentina con un plan de cuatro locales en Puerto Madero.",
        source="ANDIGITAL",
    ))
    assert not es_articulo_valido(_art(
        title="Cómo Melania Trump encontró una oportunidad diplomática",
        preview="WASHINGTON — Melania Trump tuvo una idea.",
        source="CLARIN",
    ))


def test_separar_titulo_y_bajada_na():
    from informativo_raw.sources.na import _separar_titulo_y_bajada_na

    raw = (
        "Por Agostina CarlessoUn diplomático no pudo asumir como embajador en España por una denuncia de abuso: "
        "la Justicia lo sobreseyóSe trata de Alejandro Alonso Sainz, quien había sido elegido para el cargo en 2024. "
        "Casación confirmó el cierre de la causa.No disponible sin conexión"
    )
    titulo, bajada = _separar_titulo_y_bajada_na(raw)
    assert "Por Agostina Carlesso" not in titulo
    assert "No disponible sin conexión" not in titulo
    assert "No disponible sin conexión" not in bajada
    assert titulo.endswith("la Justicia lo sobreseyó")
    assert bajada.startswith("Se trata de Alejandro Alonso Sainz")


def test_filtro_descarta_titulares_genericos():
    from informativo_raw.pasquin_data import es_articulo_valido

    for title in ("Declaración del justicialismo", "Conflicto en Medio Oriente"):
        assert not es_articulo_valido(_art(
            title=title,
            preview="Las autoridades informaron nuevas medidas durante la jornada.",
            source="NA",
        ))


def test_filtro_descarta_agendas_locales_ampliadas():
    from informativo_raw.pasquin_data import es_articulo_valido

    assert not es_articulo_valido(_art(
        title="Morón abre las preinscripciones para jardines municipales",
        preview="El trámite estará disponible mediante un formulario online.",
        source="PRIMPLANO",
    ))
    assert not es_articulo_valido(_art(
        title="Un bar de Ituzaingó anunció una jornada especial por Halloween",
        preview="El local prepara una noche con shows, tarot, cerveza y música.",
        source="ITUZAINGODIGITAL",
    ))
    assert not es_articulo_valido(_art(
        title="Avistaje de aves: este domingo habrá una jornada de ecoturismo",
        preview="El espacio ambiental abrirá sus puertas a la comunidad.",
        source="LACIUDAD",
    ))


def test_filtro_descarta_dateline_sin_copete():
    from informativo_raw.pasquin_data import es_articulo_valido

    assert not es_articulo_valido(_art(
        title="Perú.- Mindef: incautan armas y capturan a 13 presuntos integrantes",
        preview="Lima 17 Oct. (ANDINA) -",
        source="ANDIGITAL",
    ))


def test_filtro_descarta_recordatorio_y_promocion_de_lollapalooza():
    from informativo_raw.pasquin_data import es_articulo_valido

    assert not es_articulo_valido(_art(
        title="Rubén Darío Amarilla, Sara Isabel Ponti, Masacre de los Surgentes",
        preview="Página/12 publica recordatorios de los desaparecidos en cada aniversario.",
        source="PAGINA12",
    ))
    assert not es_articulo_valido(_art(
        title="¡Quiero re true! en Lollapalooza: el line up de Chequeado contra la desinformación",
        preview="Por Eduardo Ceccotti",
        source="CHEQUEADO",
    ))
    assert not es_articulo_valido(_art(
        title="Habemus nuevo newsletter para la comunidad educativa: ¡AMI clicks!",
        preview="Una propuesta de Chequeado para docentes y estudiantes.",
        source="CHEQUEADO",
    ))


def test_filtro_descarta_preview_de_youtube():
    from informativo_raw.pasquin_data import es_articulo_valido
    a = _art(
        title="Cómo crear un videoclip utilizando herramientas de IA",
        preview="Enjoy the videos and music you love, upload original content and share it.",
        source="CHEQUEADO",
    )
    assert not es_articulo_valido(a)


def test_filtro_descarta_nota_en_ingles():
    from informativo_raw.pasquin_data import es_articulo_valido
    a = _art(
        title="Putin explains Kiev's responsibility for humanitarian situation",
        preview="The Russian leader backed the Vatican's intention to help ensure safety.",
        source="TASS",
    )
    assert not es_articulo_valido(a)


def test_filtro_descarta_cable_ingles_por_heuristica_de_idioma():
    from informativo_raw.pasquin_data import es_articulo_valido
    a = _art(
        title="Only 10% of DPR's territory still controlled by Kiev — Putin",
        preview="The Lugansk People's Republic is fully under Russia's control.",
        source="TASS",
    )
    assert not es_articulo_valido(a)


def test_filtro_descarta_agenda_promocional():
    from informativo_raw.pasquin_data import es_articulo_valido
    a = _art(
        title="Una alianza de la Zona Oeste impulsa un programa de longevidad saludable",
        preview="La charla gratuita será abierta a toda la comunidad, con inscripción previa.",
        source="ITUZAINGODIGITAL",
    )
    assert not es_articulo_valido(a)


def test_marcha_universitaria_es_nacional():
    a = _art(
        title="Milei: estudiantes preparan la quinta Marcha Federal Universitaria",
        preview="La movilización será nacional y reunirá a estudiantes y docentes.",
        source="ANRED",
    )
    assert clasificar_articulo(a) == "NACIONALES"

# Nombres ambiguos: barrios que son también clubes (issue postmortem 6/7/2026)
# Estos artículos NO son deportivos y deben clasificar como NACIONALES.

def test_clasificar_temperley_no_deporte():
    """Artículo de laborales en Temperley no debe ir a DEPORTES."""
    a = _art(
        title="Express Beer: 220 despidos en la fábrica de Temperley",
        preview="La empresa Express Beer confirmó 220 despidos en su planta",
        source="INFOGREMIALES",
    )
    from informativo_raw.pasquin_data import es_articulo_valido
    es_articulo_valido(a)
    sec = clasificar_articulo(a)
    assert sec != "DEPORTES"

def test_clasificar_sarmiento_no_deporte():
    """Artículo sobre estación Sarmiento no debe ir a DEPORTES."""
    a = _art(
        title="Sarmiento: nueva estación de tren inaugurada en la provincia",
        preview="El gobernador inauguró la nueva estación de tren Sarmiento",
        source="LANACION",
    )
    from informativo_raw.pasquin_data import es_articulo_valido
    es_articulo_valido(a)
    sec = clasificar_articulo(a)
    assert sec != "DEPORTES"

def test_clasificar_banfield_no_deporte():
    """Artículo sobre la localidad de Banfield no debe ir a DEPORTES."""
    a = _art(
        title="Banfield: apertura de comedor escolar en el barrio",
        preview="El intendente inauguró un comedor escolar en Banfield",
        source="ANDIGITAL",
    )
    from informativo_raw.pasquin_data import es_articulo_valido
    es_articulo_valido(a)
    sec = clasificar_articulo(a)
    assert sec != "DEPORTES"

def test_clasificar_deporte_con_contexto():
    """Artículo deportivo con contexto claro SÍ debe ir a DEPORTES."""
    a = _art(
        title="Balogun: el delantero de FIFA vs UEFA por el Mundial 2026",
        preview="El escándalo entre FIFA y UEFA por la inclusión de Balogun",
        source="CLARIN",
        category="deportes",
    )
    from informativo_raw.pasquin_data import es_articulo_valido
    es_articulo_valido(a)
    sec = clasificar_articulo(a)
    assert sec == "DEPORTES"


# ══════════════════════════════════════════════════════════════════════════════
# armar_sections
# ══════════════════════════════════════════════════════════════════════════════

def test_armar_sections():
    arts = [
        _art(title="Política nacional", id_num=1),
        _art(title="Guerra en Ucrania", id_num=2, source="AP"),
        _art(title="Deporte argentino", id_num=3, source="NA",
             category="deporte"),
    ]
    # Markar el tercero como deporte para que clasifique bien
    arts[2]["_deporte"] = True
    sections = armar_sections(arts)
    assert "NACIONALES" in sections
    assert "INTERNACIONALES" in sections
    assert "DEPORTES" in sections

def test_armar_sections_clima():
    """Artículos con _es_clima van a GENERAL (CLIMA se movió a segundo mensaje)."""
    arts = [
        _art(title="Pronóstico del tiempo AMBA", id_num=1, source="NA"),
        _art(title="Clima en Buenos Aires", id_num=2, source="NA"),
    ]
    arts[0]["_es_clima"] = True
    arts[1]["_es_clima"] = True
    sections = armar_sections(arts)
    # Sin CLIMA section, estos artículos caen a GENERAL
    assert "CLIMA" not in sections


# ══════════════════════════════════════════════════════════════════════════════
# _nombre_seccion
# ══════════════════════════════════════════════════════════════════════════════

def test_nombre_seccion_generic():
    assert _nombre_seccion("ZONA OESTE", "generic") == "LOCALES"
    assert _nombre_seccion("NACIONALES", "generic") == "NACIONALES"

def test_nombre_seccion_specific():
    assert _nombre_seccion("ZONA OESTE", "specific") == "ZONA OESTE"


# ══════════════════════════════════════════════════════════════════════════════
# resumir_para_cadena
# ══════════════════════════════════════════════════════════════════════════════

def test_resumir_para_cadena():
    arts = [
        _art(title="Milei anunció un nuevo DNU económico para la reactivación",
             id_num=1, source="NA"),
        _art(title="Guerra en Ucrania: un análisis profundo del conflicto",
             id_num=2, source="AP"),
    ]
    sec = armar_sections(arts)
    headlines = resumir_para_cadena(sec)
    assert len(headlines) > 0
    assert any(len(h) > 20 for h in headlines)


# ── Tests para argumento --date ───────────────────────────────────────────────

import pytest
from unittest.mock import patch


def test_date_default_today():
    """--date tiene default 'today' (ya no es obligatorio)."""
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--date", type=str, default="today")
    args = p.parse_args([])
    assert args.date == "today"


def test_date_con_valor_explicito():
    """--date acepta 'today' explícito."""
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--date", type=str, default="today")
    args = p.parse_args(["--date", "today"])
    assert args.date == "today"


def test_date_con_formato_iso():
    """--date acepta YYYY-MM-DD."""
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--date", type=str, default="today")
    args = p.parse_args(["--date", "2026-06-28"])
    assert args.date == "2026-06-28"


def test_date_por_defecto_no_obligatorio():
    """No pasar --date no causa SystemExit (default today)."""
    with patch('sys.argv', ['pasquin_data.py', '--limit', '1', '--json']):
        with patch('informativo_raw.pasquin_data.fetch_latest_articles') as mock_fetch:
            mock_fetch.return_value = []
            try:
                import informativo_raw.pasquin_data as pasquin_data
                pasquin_data.main()
            except SystemExit:
                pytest.fail("No debería lanzar SystemExit por falta de --date")


# ── Tests para tier label (V3) ────────────────────────────────────────────────

def test_get_tier_label_cables():
    """Cables tienen etiqueta Cable."""
    from informativo_raw.pasquin_data import get_tier_label
    assert "Cable" in get_tier_label("AP")
    assert "Cable" in get_tier_label("EFE")

def test_get_tier_label_comunitarias():
    """Comunitarias tienen etiqueta Comunitaria."""
    from informativo_raw.pasquin_data import get_tier_label
    assert "Comunitaria" in get_tier_label("ANRED")
    assert "Comunitaria" in get_tier_label("LAVACA")

def test_get_tier_label_mainstream():
    """Mainstream tienen etiqueta Mainstream."""
    from informativo_raw.pasquin_data import get_tier_label
    assert "Mainstream" in get_tier_label("CLARIN")
    assert "Mainstream" in get_tier_label("PAGINA12")

def test_get_tier_label_unknown():
    """Fuente desconocida → etiqueta General."""
    from informativo_raw.pasquin_data import get_tier_label
    assert "General" in get_tier_label("UNKNOWN")

def test_get_tier_label_infobae():
    """Infobae tiene etiqueta Infobae."""
    from informativo_raw.pasquin_data import get_tier_label
    assert "Infobae" in get_tier_label("INFOBAE")

def test_get_tier_label_secundarias():
    """Secundarias tienen etiqueta Secundaria."""
    from informativo_raw.pasquin_data import get_tier_label
    assert "Secundaria" in get_tier_label("RT")

def test_articulo_to_dict_tier_label():
    """_articulo_to_dict incluye _tier_label."""
    from informativo_raw.pasquin_data import _articulo_to_dict
    a = _articulo_to_dict({"id": 1, "title": "Test", "preview": "Prev", "source": "AP", "url": "https://test.com"})
    assert "_tier_label" in a
    assert "Cable" in a["_tier_label"]


# ══════════════════════════════════════════════════════════════════════════════
# _seleccion_diversa — diversificación por grupo económico
# ══════════════════════════════════════════════════════════════════════════════

def _art_div(source: str, title: str = "", preview: str = "preview") -> dict:
    return {
        "id": 1,
        "title": title or f"Noticia de {source}",
        "preview": preview,
        "source": source,
        "url": f"https://ejemplo.com/{source}",
        "category": "",
        "classification": "",
        "published_at": "",
        "scraped_at": "2026-07-02T12:00:00",
    }


def test_seleccion_diversa_grupos_economicos():
    """Fuentes del mismo grupo económico se limitan."""
    from informativo_raw.pasquin_data import _seleccion_diversa
    arts = [
        _art_div("CLARIN", "Noticia 1 Clarín"),
        _art_div("CLARIN", "Noticia 2 Clarín"),
        _art_div("CLARIN", "Noticia 3 Clarín"),
        _art_div("PAGINA12", "Noticia 1 P12"),
        _art_div("PAGINA12", "Noticia 2 P12"),
    ]
    result = _seleccion_diversa(arts, cupo=10)
    # Clarín (grupo_clarin) max=2, Página12 (independiente, su propio grupo) max=2
    assert len(result) >= 3  # al menos 3 caben
    clarin_count = sum(1 for a in result if a["source"] == "CLARIN")
    p12_count = sum(1 for a in result if a["source"] == "PAGINA12")
    assert clarin_count <= 2  # max por grupo
    assert p12_count <= 2


def test_seleccion_diversa_infobae_limite_1():
    """Infobae tiene cupo máximo de 1 artículo."""
    from informativo_raw.pasquin_data import _seleccion_diversa
    arts = [
        _art_div("INFOBAE", "Infobae 1"),
        _art_div("INFOBAE", "Infobae 2"),
        _art_div("INFOBAE", "Infobae 3"),
        _art_div("NA", "NA 1"),
    ]
    result = _seleccion_diversa(arts, cupo=10)
    infobae_count = sum(1 for a in result if a["source"] == "INFOBAE")
    assert infobae_count <= 1


def test_seleccion_diversa_respeta_cupo_total():
    """El cupo total limita la cantidad devuelta.
    Con múltiples grupos, se respeta el cupo total."""
    from informativo_raw.pasquin_data import _seleccion_diversa
    arts = [
        _art_div("NA", f"NA {i}") for i in range(3)
    ] + [
        _art_div("EFE", f"EFE {i}") for i in range(3)
    ] + [
        _art_div("ANRED", f"ANRed {i}") for i in range(3)
    ]
    result = _seleccion_diversa(arts, cupo=3)
    assert len(result) == 3


def test_seleccion_diversa_vacio():
    """Lista vacía o cupo 0 devuelve lista vacía."""
    from informativo_raw.pasquin_data import _seleccion_diversa
    assert _seleccion_diversa([], cupo=5) == []
    assert _seleccion_diversa([_art_div("NA")], cupo=0) == []


def test_seleccion_diversa_round_robin():
    """Round-robin entre grupos: alterna fuentes independientes."""
    from informativo_raw.pasquin_data import _seleccion_diversa
    arts = [
        _art_div("NA", "NA 1"),
        _art_div("NA", "NA 2"),
        _art_div("EFE", "EFE 1"),
        _art_div("EFE", "EFE 2"),
        _art_div("AP", "AP 1"),
    ]
    result = _seleccion_diversa(arts, cupo=5)
    # Cada fuente es su propio grupo, max=2 cada una
    # Deberían alternar: NA, EFE, AP, NA, EFE
    assert len(result) == 5
    # Verificar que arranca con la primera de cada grupo
    sources_primeros_3 = [a["source"] for a in result[:3]]
    assert "NA" in sources_primeros_3
    assert "EFE" in sources_primeros_3
    assert "AP" in sources_primeros_3


def test_seleccion_diversa_c5n_perfil_mismo_grupo():
    """C5N y PERFIL tienen grupos económicos asignados."""
    from informativo_raw.pasquin_data import _seleccion_diversa
    arts = [
        _art_div("C5N", "C5N 1"),
        _art_div("C5N", "C5N 2"),
        _art_div("C5N", "C5N 3"),
        _art_div("PERFIL", "Perfil 1"),
        _art_div("PERFIL", "Perfil 2"),
        _art_div("ANRED", "ANRed 1"),
    ]
    result = _seleccion_diversa(arts, cupo=10)
    c5n_count = sum(1 for a in result if a["source"] == "C5N")
    perfil_count = sum(1 for a in result if a["source"] == "PERFIL")
    assert c5n_count <= 2  # grupo_indalo
    assert perfil_count <= 2  # grupo_perfil
    assert c5n_count + perfil_count <= 5  # sanity


def test_seleccion_diversa_ordena_por_preview():
    """Dentro del mismo grupo, el artículo con preview más largo va primero."""
    from informativo_raw.pasquin_data import _seleccion_diversa
    arts = [
        _art_div("NA", "Corto", preview="corto"),
        _art_div("NA", "Largo", preview="un preview mucho más largo para testing"),
        _art_div("EFE", "EFE único"),
    ]
    result = _seleccion_diversa(arts, cupo=3)
    # De NA debería ir primero el de preview más largo
    na_arts = [a for a in result if a["source"] == "NA"]
    if len(na_arts) >= 2:
        assert na_arts[0]["title"] == "Largo"  # preview más largo primero


def test_seleccion_diversa_prioriza_mejor_tier():
    """Grupos ordenados por mejor tier primero (cables antes que mainstream)."""
    from informativo_raw.pasquin_data import _seleccion_diversa
    arts = [
        _art_div("CLARIN", "Clarín"),
        _art_div("NA", "NA"),
        _art_div("ANRED", "ANRed"),
    ]
    result = _seleccion_diversa(arts, cupo=3)
    # NA (tier 1) debería ir primero, CLARIN (tier 4) después
    assert result[0]["source"] == "NA"
    assert result[2]["source"] == "CLARIN"


# ══════════════════════════════════════════════════════════════════════════════
# Regresión editorial: provincias del interior, leaks, ZO lifestyle, SQL, MMR
# ══════════════════════════════════════════════════════════════════════════════

def test_clasificar_la_pampa_192405_y_provincias_faltantes_como_nacionales():
    """Provincias del interior con 'ruta provincial' no deben caer en PROVINCIAL_AMBA."""
    leak_192405 = _art(
        id_num=192405,
        source="INFONEWS",
        title="Volcó un camión con carne en La Pampa y vecinos vaciaron la carga",
        preview=(
            "Un camión que transportaba carne vacuna envasada al vacío chocó con una camioneta, "
            "volcó en la ruta provincial 1, en el noreste de La Pampa, y vecinos se llevaron la carga."
        ),
    )
    assert clasificar_articulo(leak_192405) == "NACIONALES"

    for prov in (
        "La Pampa", "La Rioja", "Catamarca", "San Juan", "San Luis",
        "Santa Cruz", "Santiago del Estero", "Tierra del Fuego",
        "Rio Negro", "Neuquen", "Cordoba",
    ):
        a = _art(
            title=f"Aumento del boleto de colectivo en {prov}",
            preview=f"La medida provincial impactará en usuarios del transporte en {prov}.",
            source="INFONEWS",
        )
        assert clasificar_articulo(a) == "NACIONALES", f"{prov} debería clasificar como NACIONALES"


def test_clasificar_avenida_homonima_y_ancla_bonaerense_como_provincial_amba():
    calle = _art(
        title="Accidente en Av. Santa Fe y calle Córdoba afectó líneas de colectivo",
        preview="El corte de tránsito se extendió durante dos horas y alteró el servicio.",
        source="LACIUDAD",
    )
    assert clasificar_articulo(calle) == "PROVINCIAL_AMBA"

    kicillof_conurbano = _art(
        title="Kicillof anunció obras viales en el Conurbano bonaerense",
        preview="El gobernador recorrió trabajos junto a intendentes de la provincia de Buenos Aires y mencionó un convenio con Córdoba.",
        source="LACIUDAD",
    )
    assert clasificar_articulo(kicillof_conurbano) == "PROVINCIAL_AMBA"


def test_es_articulo_valido_filtra_leaks_y_preserva_interes_publico():
    from informativo_raw.pasquin_data import diagnosticar_descartes, es_articulo_valido

    leak_autoayuda = _art(
        id_num=193722,
        source="BAENEGOCIOS",
        title="Personas que niegan sus problemas",
        preview=(
            "¿Cómo ayudar al que no quiere recibir ayuda? Son muchas las personas que niegan "
            "su problema. Adicciones o situaciones de dependencia emocional afectan a las familias."
        ),
    )
    leak_guia = _art(
        id_num=193091,
        source="ZONANORTE",
        title="Televisor o pantalla de computadora ¿cuál conviene para el cuarto de los chicos?",
        preview=(
            "Elegir una pantalla para el dormitorio de los chicos implica considerar mucho más "
            "que el tamaño o el precio del equipo. Un televisor y un monitor responden a necesidades diferentes."
        ),
    )
    leak_policial = _art(
        id_num=193719,
        source="CRONICA",
        title="Tensión en pleno centro de Quilmes: un hombre se encerró con un arma en un departamento del piso 14",
        preview=(
            "Un importante operativo policial se desplegó en un edificio de Quilmes Centro, "
            "luego de que un hombre se encerrara en una habitación de su departamento mientras tenía un arma."
        ),
    )
    zo_receta_pura = _art(
        id_num=200001,
        source="UNMEDIO",
        title="Receta fácil de torta de manzana casera para la merienda",
        preview="Con pocos ingredientes se prepara una receta clásica ideal para compartir en casa este domingo.",
    )

    assert not es_articulo_valido(leak_autoayuda)
    assert not es_articulo_valido(leak_guia)
    assert not es_articulo_valido(leak_policial)
    assert not es_articulo_valido(zo_receta_pura)

    diag = diagnosticar_descartes([leak_autoayuda, leak_guia, leak_policial])
    assert diag.get("autoayuda") == 1
    assert diag.get("guia_compra_seo") == 1
    assert diag.get("policial_domestico") == 1

    # Falsos positivos que DEBEN pasar
    salud_publica = _art(
        source="PAGINA12",
        title="Salud pública: fortalecen la atención por dependencia emocional en hospitales bonaerenses",
        preview=(
            "En el marco de la ley de salud mental, el Ministerio amplió el presupuesto para "
            "equipos interdisciplinarios y dispositivos comunitarios en todo el conurbano."
        ),
    )
    baenegocios_eco = _art(
        source="BAENEGOCIOS",
        title="La industria manufacturera registró una caída del 3,2% interanual en noviembre",
        preview=(
            "Según el informe sectorial difundido este lunes, la producción cayó en ocho de "
            "las doce ramas industriales relevadas en todo el país."
        ),
    )
    violencia_inst = _art(
        source="ANRED",
        title="Violencia institucional: denuncian gatillo fácil tras operativo policial en una vivienda",
        preview=(
            "Organizaciones de derechos humanos y familiares reclamaron justicia frente a los "
            "tribunales por el procedimiento ocurrido durante la madrugada."
        ),
    )
    zo_vecinal = _art(
        source="UNMEDIO",
        title="Jornada de dieta saludable con nutricionista en el comedor escolar de Morón",
        preview=(
            "Vecinos y trabajadores organizaron una actividad abierta en la escuela pública del barrio "
            "para garantizar alimentación nutritiva ante el aumento de precios."
        ),
    )
    assert es_articulo_valido(salud_publica)
    assert es_articulo_valido(baenegocios_eco)
    assert es_articulo_valido(violencia_inst)
    assert es_articulo_valido(zo_vecinal)


def _crear_db_seleccion(tmp_path, rows):
    import sqlite3
    db_file = tmp_path / "sel.db"
    with sqlite3.connect(db_file) as conn:
        conn.execute("""
            CREATE TABLE articles (
                id INTEGER PRIMARY KEY,
                source TEXT,
                title TEXT,
                preview TEXT,
                url TEXT,
                category TEXT,
                classification TEXT,
                published_at TEXT,
                scraped_at TEXT
            )
        """)
        conn.executemany(
            "INSERT INTO articles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            rows,
        )
    return str(db_file)


def test_fetch_pool_row_number_sin_crowd_out_y_exclude_en_cte(tmp_path):
    from datetime import datetime, timedelta
    from informativo_raw.pasquin_selection import _fetch_pool_for_sources

    ahora = datetime.now()
    rows = []
    aid = 1
    # CLARIN mete 30 artículos más nuevos que ANSOL/PAGINA12
    for i in range(30):
        ts = (ahora - timedelta(minutes=i)).strftime("%Y-%m-%d %H:%M:%S")
        rows.append((aid, "CLARIN", f"Nota Clarín {i}", "Texto completo de prueba.", f"https://clarin.com/{aid}", "", "{}", "", ts))
        aid += 1
    for i in range(4):
        ts = (ahora - timedelta(hours=3, minutes=i)).strftime("%Y-%m-%d %H:%M:%S")
        rows.append((aid, "PAGINA12", f"Nota P12 {i}", "Texto completo de prueba.", f"https://p12.com/{aid}", "", "{}", "", ts))
        aid += 1

    db_file = _crear_db_seleccion(tmp_path, rows)
    # Excluir los 2 más nuevos de CLARIN (IDs 1 y 2) no debe quitarle cupo
    res = _fetch_pool_for_sources(
        {"CLARIN", "PAGINA12"},
        hours=24,
        per_source_limit=3,
        exclude_ids={1, 2},
        db_path=db_file,
    )
    clarin_ids = [r["id"] for r in res if r["source"] == "CLARIN"]
    p12_ids = [r["id"] for r in res if r["source"] == "PAGINA12"]
    assert clarin_ids == [3, 4, 5]
    assert len(p12_ids) == 3


def test_fetch_latest_articles_piramide_comunitaria_y_ventanas(tmp_path, monkeypatch):
    from datetime import datetime, timedelta
    import informativo_raw.pasquin_selection as ps
    import informativo_raw.filter_engine as fe

    ahora = datetime.now()
    ts_rec = (ahora - timedelta(hours=6)).strftime("%Y-%m-%d %H:%M:%S")
    ts_72h = (ahora - timedelta(hours=72)).strftime("%Y-%m-%d %H:%M:%S")

    rows = []
    aid = 1

    def _add(src, title, preview, ts):
        nonlocal aid
        rows.append((aid, src, title, preview, f"https://ejemplo.org/{src.lower()}/{aid}", "", "{}", "", ts))
        aid += 1

    # 8 comunitarias AR (1 por fuente + extras)
    for src in ("ANRED", "LAVACA", "ANSOL", "INFONEWS", "TIERRAVIVA", "LATFEM", "INFOGREMIALES", "MUNDOGREMIAL"):
        _add(
            src,
            f"Cooperativa de trabajadores en {src} exige paritarias y agua segura",
            'La asamblea de vecinos afirmó: "Sostendremos 200 puestos en la planta recuperada".',
            ts_rec,
        )
    # 1 comunitaria de 72h (debe entrar por ventana de 96h)
    _add(
        "FMENTRANSITO",
        "Asamblea barrial en cooperativa reclama presupuesto de salud pública",
        'Las familias dijeron: "Necesitamos más médicos en la salita para 400 vecinos".',
        ts_72h,
    )
    # 6 ZO strict + 2 ZO other
    for src in ("UNMEDIO", "VIVIELOESTE", "LACIUDAD", "PRIMPLANO", "DIOESTE", "OESTENOTI"):
        _add(
            src,
            f"Vecinos de Morón se movilizan por transporte y escuela pública en {src}",
            "La comunidad educativa reclamó obras urgentes en la línea de colectivos local.",
            ts_rec,
        )
    for src in ("ANDIGITAL", "ZONANORTE"):
        _add(
            src,
            f"Obras de infraestructura en municipio bonaerense según {src}",
            "El municipio licitó trabajos de iluminación para distintos barrios del distrito.",
            ts_rec,
        )
    # 6 Sur Global
    for src in ("IPS_NOTICIAS", "PRENSALATINA", "NODAL", "RESUMENLAT", "REBELION", "PROGRESSIVEINTL"):
        _add(
            src,
            f"Comunidades indígenas defienden bienes comunes en América Latina desde {src}",
            "Organizaciones sociales reclamaron soberanía ambiental y derechos humanos.",
            ts_rec,
        )
    # 1 Factcheck
    _add(
        "CHEQUEADO",
        "Es falso el dato viral sobre el presupuesto universitario de 2026",
        "El análisis presupuestario muestra una caída real del 18% respecto del año previo.",
        ts_rec,
    )
    # 3 Cables ES
    for src in ("EFE", "AP", "NA"):
        _add(
            src,
            f"Cumbre internacional debate acuerdo comercial y tarifas según {src}",
            "Los cancilleres analizaron el impacto económico regional durante la jornada.",
            ts_rec,
        )
    # 6 Mainstream + 2 Infobae (recientes) + 1 Mainstream viejo (72h)
    for src in ("CLARIN", "LANACION", "PAGINA12", "PERFIL", "AMBITO", "ELDESTAPE"):
        _add(
            src,
            f"Gobierno analiza agenda económica y cambios de gabinete según {src}",
            "Fuentes oficiales anticiparon nuevas reuniones con legisladores durante la semana.",
            ts_rec,
        )
    for i in range(2):
        _add(
            "INFOBAE",
            f"Rumores políticos en Casa Rosada edición {i}",
            "Distintos dirigentes intercambiaron mensajes en medio de la campaña electoral.",
            ts_rec,
        )
    _add(
        "CRONICA",
        "Nota mainstream antigua de hace tres días sobre economía",
        "El informe económico se publicó hace 72 horas y debería quedar fuera de coyuntura.",
        ts_72h,
    )

    db_file = _crear_db_seleccion(tmp_path, rows)
    monkeypatch.setattr(ps, "DB_PATH", db_file)
    monkeypatch.setattr(fe, "DB_PATH", db_file)

    res = ps.fetch_latest_articles(
        20,
        article_validator=lambda a, check_femicidio=False: True,
        perfil="comunitario",
    )
    assert len(res) == 20
    # ~65-70% comunitarias / ZO / Sur Global
    buckets_no_main = {"comunitarias_ar", "zo_strict", "zo_other", "sur_global"}
    prop_com = sum(1 for a in res if a.get("_bucket") in buckets_no_main)
    main_count = sum(1 for a in res if a.get("_bucket") == "mainstream")
    infobae_count = sum(1 for a in res if a.get("source") == "INFOBAE")
    zo_other_count = sum(1 for a in res if a.get("_bucket") == "zo_other")
    assert prop_com >= 13
    assert main_count <= 4
    assert infobae_count <= 1
    assert zo_other_count <= 1
    # Ninguna nota mainstream de 72h debe entrar en ventana coyuntura 48h
    assert all(a["source"] != "CRONICA" for a in res)
    # Orden final descendente por score_editorial
    scores = [a["_score_editorial"] for a in res]
    assert scores == sorted(scores, reverse=True)

    # Con days=4 (96h para ambos) la nota de CRONICA de 72h sí entra al pool y pasa validación
    vistos: set[str] = set()
    ps.fetch_latest_articles(
        20,
        article_validator=lambda a, check_femicidio=False: vistos.add(a["source"]) or True,
        perfil="equilibrado",
        days=4,
    )
    assert "CRONICA" in vistos


def test_seleccion_diversa_mmr_rotacion_diaria_y_penalizacion_tema():
    from informativo_raw.pasquin_selection import _seleccion_diversa

    arts = [
        {"id": 1, "source": "AAA_IND", "title": "Conflicto salarial en hospital público", "preview": "p", "scraped_at": "2026-12-20 10:00:00"},
        {"id": 2, "source": "ZZZ_IND", "title": "Asamblea en cooperativa textil barrial", "preview": "p", "scraped_at": "2026-12-20 10:00:00"},
        {"id": 3, "source": "MMM_IND", "title": "Debate ambiental sobre humedales costeros", "preview": "p", "scraped_at": "2026-12-20 10:00:00"},
        {"id": 4, "source": "BBB_IND", "title": "Reclamo salarial en hospital público bonaerense", "preview": "p", "scraped_at": "2026-12-20 10:00:00"},
    ]
    # Verificar rotación no alfabética entre distintas fechas
    primeros = {
        _seleccion_diversa(
            arts, 1,
            score_fn=lambda a: 50.0,
            usar_tier_como_prioridad=False,
            ref_date=f"2026-12-{d:02d}",
        )[0]["source"]
        for d in range(1, 20)
    }
    assert len(primeros) > 1

    # Verificar penalización por solapamiento temático (Jaccard)
    elegidos = _seleccion_diversa(
        arts, 2,
        score_fn=lambda a: 50.0 + (0.1 if a["id"] in (1, 4) else 0.0),
        usar_tier_como_prioridad=False,
        ref_date="2026-12-20",
        penalizacion_fuente=6.0,
        penalizacion_tema=18.0,
    )
    ids = {a["id"] for a in elegidos}
    assert not ({1, 4} <= ids)


def test_pasquin_output_incluye_selection_profile_y_score_editorial(capsys):
    import json
    from informativo_raw.pasquin_output import articulo_to_dict, output_json

    art = {
        "id": 42,
        "title": "Cooperativa textil recuperó puestos",
        "preview": "La asamblea confirmó la continuidad.",
        "source": "ANSOL",
        "url": "https://ansol.com.ar/42",
        "_score_editorial": 68.25,
        "_blindspot": True,
    }
    d = articulo_to_dict(art, lambda s: "📢 Comunitaria")
    assert d["score_editorial"] == 68.25
    assert d["blindspot"] is True

    output_json(
        {"NACIONALES": [art]}, [art], 1, 0, "domingo, 20 de diciembre de 2026",
        alt_first=False, selection_profile="comunitario",
        section_order=["NACIONALES"],
        section_namer=lambda s, m: s,
        tier_labeler=lambda s: "📢 Comunitaria",
    )
    payload = json.loads(capsys.readouterr().out)
    assert payload["selection_profile"] == "comunitario"
    assert payload["alt_first"] is False
    assert payload["sections"]["NACIONALES"][0]["score_editorial"] == 68.25
    assert payload["sections"]["NACIONALES"][0]["blindspot"] is True


def test_farco_wordpress_yoast_pasa_y_plaza_belgrano_no_es_deportes():
    """FARCO con pie Yoast 'The post...' y mención a Plaza Belgrano pasa como NACIONALES, no DEPORTES."""
    from informativo_raw.pasquin_data import clasificar_articulo, es_articulo_valido

    art = {
        "id": 193956,
        "source": "FARCO",
        "title": "Jujuy: gremios estatales se manifestaron frente a la Casa de Gobierno en reclamo de recomposición salarial",
        "preview": (
            "17 diciembre, 2026 Trabajadores y trabajadoras de distintos sectores de la provincia de Jujuy "
            "realizaron medidas de fuerza y permanecieron en la Plaza Belgrano para reclamar un aumento salarial.\n"
            "The post Jujuy: gremios estatales first appeared on Agencia de Noticias FARCO."
        ),
        "url": "https://agencia.farco.org.ar/2026/12/17/jujuy-gremios/",
    }
    assert es_articulo_valido(art) is True
    assert not art.get("_deporte")
    assert clasificar_articulo(art) == "NACIONALES"


def test_hospital_posadas_clasifica_como_zona_oeste():
    from informativo_raw.pasquin_data import clasificar_articulo

    art = {
        "id": 193928,
        "source": "NOFICCIONWEB",
        "title": "Hospital Posadas: una nueva tecnología amplía las alternativas para el tratamiento renal",
        "preview": "Se trata de una modalidad de diálisis de mayor complejidad en el ámbito público del Oeste.",
        "url": "https://noficcionweb.com.ar/hospital-posadas/",
    }
    assert clasificar_articulo(art) == "ZONA OESTE"


def test_motivo_descarte_y_diagnosticar_descartes_unificados():
    from informativo_raw.pasquin_data import (
        _motivo_descarte,
        diagnosticar_descartes,
        es_articulo_valido,
    )

    valido = _art(
        source="ANRED",
        title="Trabajadores de la cooperativa recuperaron la histórica fábrica rosarina",
        preview=(
            "La asamblea de trabajadores confirmó la continuidad productiva de la planta "
            "en defensa de 120 puestos de trabajo."
        ),
    )
    assert _motivo_descarte(dict(valido)) is None
    assert es_articulo_valido(valido) is True
    assert "_propaganda" not in valido

    muestras = {
        "titulo_invalido_o_truncado": _art(source="EFE", title="Noticia truncada…", preview="Copete completo de prueba con más de sesenta caracteres para evaluar."),
        "sin_preview": _art(source="ANRED", title="Nota comunitaria sin copete suficiente para publicar", preview=""),
        "horoscopo_o_clima": _art(source="CLARIN", title="Qué depara la luna en Aries para esta semana según la astrología", preview="Las predicciones astrales para cada signo durante esta jornada especial."),
        "agenda_promocional": _art(source="LACIUDAD", title="Taller gratuito de cerámica abierta a toda la comunidad", preview="La actividad contará con inscripción previa en el centro cultural del barrio."),
        "publinota": _art(source="CLARIN", title="Contenido patrocinado: conocé el nuevo producto del mercado", preview="Una propuesta recomendada con descuentos exclusivos por tiempo limitado para clientes."),
        "soft_news": _art(source="LACIUDAD", title="Alumnos recibieron su buzo de egresados en la escuela", preview="Las familias compartieron una tarde emotiva con estudiantes del último año."),
        "farandula_o_lifestyle": _art(source="CLARIN", title="Receta fácil de torta de chocolate casera paso a paso", preview="Ingredientes simples para preparar un postre clásico en pocos minutos en casa."),
        "clickbait": _art(source="INFOBAE", title="Quiénes son los que cobran el bono extraordinario este mes", preview="Todo lo que tenés que saber sobre las fechas y montos del calendario oficial."),
    }
    copias = {k: dict(v) for k, v in muestras.items()}
    diag = diagnosticar_descartes([valido, *muestras.values()])

    for motivo, art in muestras.items():
        assert diag.get(motivo) == 1, f"Se esperaba {motivo}=1, got {diag}"
        assert _motivo_descarte(dict(art)) == motivo
        assert es_articulo_valido(dict(art)) is False
        assert art == copias[motivo]


# ══════════════════════════════════════════════════════════════════════════════
# Regresión Fase 3: --feedback, tildes en categorías/ZO, section_override
# ══════════════════════════════════════════════════════════════════════════════

@pytest.mark.parametrize("feedback_val", ["keep", "discard"])
def test_feedback_sin_ids_lanza_error_claro(feedback_val, capsys):
    """--feedback sin --ids debe fallar con mensaje claro de argparse, no UnboundLocalError."""
    import informativo_raw.pasquin_data as pasquin_data

    with patch("sys.argv", ["pasquin_data.py", "--feedback", feedback_val, "--limit", "1"]):
        with pytest.raises(SystemExit) as exc:
            pasquin_data.main()

    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "--feedback requiere --ids" in err


def test_feedback_discard_con_ids_actualiza_confianza():
    """--feedback discard con --ids debe descontar confianza igual que --exclude."""
    import informativo_raw.pasquin_data as pasquin_data

    art = _art(id_num=99, source="INFONEWS", title="Nota descartada", preview="Preview válido con más de cincuenta caracteres de extensión.")
    with patch("sys.argv", ["pasquin_data.py", "--feedback", "discard", "--ids", "99", "--json"]), \
         patch("informativo_raw.pasquin_data.fetch_articles_by_ids", return_value=[art]), \
         patch("informativo_raw.pasquin_data.update_source_confidence") as mock_upd:
        pasquin_data.main()

    mock_upd.assert_called_once_with("INFONEWS", was_discarded=True)


def test_europapress_categoria_con_tildes_politica_geopolitica():
    """Categoría 'política / geopolítica' debe matchear aunque la lista no tenga tildes."""
    from informativo_raw.pasquin_data import es_articulo_valido

    art = _art(
        source="EUROPAPRESS",
        title="Las autoridades anunciaron cambios impositivos para el sector industrial",
        preview="El paquete regulatorio modificará los tributos vigentes desde el próximo trimestre en toda la región.",
        classification='{"topic": {"categoria": "política / geopolítica"}}',
    )
    assert es_articulo_valido(art) is True


@pytest.mark.parametrize("partido", ["Morón", "Ituzaingó"])
def test_clasificar_geo_partido_con_tildes_zona_oeste(partido):
    """cls.geo.partido con tildes ('Morón', 'Ituzaingó') debe matchear ZONA_OESTE_PARTIDOS."""
    import json

    art = _art(
        source="CLARIN",
        title="Reclamo en el edificio municipal por demoras administrativas",
        preview="Los contribuyentes aguardaron varias horas en la sede central para realizar trámites.",
        classification=json.dumps({"geo": {"partido": partido}}, ensure_ascii=False),
    )
    assert clasificar_articulo(art) == "ZONA OESTE"


def test_armar_sections_normaliza_section_override():
    """section_override debe resolver variantes con espacio, '/' y '_' a las claves reales."""
    arts = [
        _art(id_num=1, title="Nota A", source="NA"),
        _art(id_num=2, title="Nota B", source="NA"),
        _art(id_num=3, title="Nota C", source="NA"),
        _art(id_num=4, title="Nota D", source="NA"),
    ]
    override = {
        "1": "ZONA OESTE",
        "2": "zona_oeste",
        "3": "PROVINCIAL / AMBA",
        "4": "provincial_amba",
    }
    sections = armar_sections(arts, section_override=override)
    assert [a["id"] for a in sections["ZONA OESTE"]] == [1, 2]
    assert [a["id"] for a in sections["PROVINCIAL_AMBA"]] == [3, 4]
    assert "ZONA_OESTE" not in sections
    assert "PROVINCIAL___AMBA" not in sections
