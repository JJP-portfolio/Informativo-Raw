"""Tests para filter_engine.py — funciones de filtrado y detección."""

from contextlib import closing
from informativo_raw.filter_engine import (
    es_farandula,
    es_lifestyle,
    es_publinota,
    es_soft_news,
    es_clickbait,
    es_deporte_importante,
    es_geopolitica,
    es_femicidio,
    es_junk_title,
    es_posible_ia,
    es_propaganda,
    es_evento_cultural_relevante,
    _extraer_terminos_clave,
    get_source_confidence,
    tier_de_fuente,
    max_por_fuente,
    get_scrape_frequency,
    get_credibility_threshold,
    cargar_keywords,
    recargar_keywords,
)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _art(title: str = "", preview: str = "", source: str = "NA", url: str = "") -> dict:
    return {
        "id": 0,
        "title": title,
        "preview": preview,
        "source": source,
        "url": url,
    }


# ══════════════════════════════════════════════════════════════════════════════
# es_farandula
# ══════════════════════════════════════════════════════════════════════════════

def test_farandula_url_teleshow():
    a = _art(title="Algo", url="https://clarin.com/teleshow/nota")
    assert es_farandula(a)

def test_farandula_url_exitoina():
    a = _art(title="Algo", url="https://exitoina.perfil.com")
    assert es_farandula(a)

def test_farandula_content():
    a = _art(title="El romance secreto de la celebrity", url="https://ejemplo.com")
    assert es_farandula(a)

def test_no_farandula():
    a = _art(title="Milei anunció nuevo paquete económico")
    assert not es_farandula(a)


# ══════════════════════════════════════════════════════════════════════════════
# es_lifestyle
# ══════════════════════════════════════════════════════════════════════════════

def test_lifestyle_receta():
    a = _art(title="Receta de pan casero paso a paso")
    assert es_lifestyle(a)

def test_lifestyle_url_cocina():
    a = _art(title="Cocina fácil", url="https://clarin.com/cocina/receta")
    assert es_lifestyle(a)

def test_lifestyle_url_tendencias():
    a = _art(title="Tendencias verano", url="https://clarin.com/tendencias/ropa")
    assert es_lifestyle(a)

def test_no_lifestyle():
    a = _art(title="Diputados debate la ley de presupuesto")
    assert not es_lifestyle(a)


# ══════════════════════════════════════════════════════════════════════════════
# es_publinota
# ══════════════════════════════════════════════════════════════════════════════

def test_publinota_contenido_patrocinado():
    a = _art(title="Contenido patrocinado: beneficios de la nueva app")
    assert es_publinota(a)

def test_publinota_sorteo():
    a = _art(title="Sorteo exclusivo para suscriptores")
    assert es_publinota(a)

def test_publinota_quiniela():
    a = _art(title="Resultados de la lotería de hoy")
    assert es_publinota(a)

def test_no_publinota():
    a = _art(title="El Congreso aprobó la ley de alquileres")
    assert not es_publinota(a)


# ══════════════════════════════════════════════════════════════════════════════
# es_soft_news (actos escolares, egresados)
# ══════════════════════════════════════════════════════════════════════════════

def test_soft_buzo_egresados():
    a = _art(title="Alumnos recibieron su buzo de egresados")
    assert es_soft_news(a)

def test_soft_colacion():
    a = _art(title="Acto de colación de grado en la escuela")
    assert es_soft_news(a)

def test_no_soft():
    a = _art(title="El gobierno anunció nuevas medidas económicas")
    assert not es_soft_news(a)


# ══════════════════════════════════════════════════════════════════════════════
# es_clickbait
# ══════════════════════════════════════════════════════════════════════════════

def test_clickbait_quienes_cobran():
    a = _art(title="Quiénes son los que cobran el bono en junio")
    assert es_clickbait(a)

def test_clickbait_cuando_cobro():
    a = _art(title="Cuándo cobro el aguinaldo 2026")
    assert es_clickbait(a)

def test_clickbait_atencion():
    a = _art(title="Atención conductores: la nueva multa que llega")
    assert es_clickbait(a)

def test_no_clickbait():
    a = _art(title="El Senado debate la reforma previsional")
    assert not es_clickbait(a)


# ══════════════════════════════════════════════════════════════════════════════
# es_deporte_importante (argentino)
# ══════════════════════════════════════════════════════════════════════════════

def test_deporte_seleccion_argentina():
    a = _art(title="Argentina clasificó al Mundial 2026")
    assert es_deporte_importante(a)

def test_deporte_boca():
    a = _art(title="Boca Juniors ganó el clásico")
    assert es_deporte_importante(a)

def test_deporte_colapinto():
    a = _art(title="Colapinto terminó séptimo en el GP de Australia")
    assert es_deporte_importante(a)

def test_no_deporte_extranjero():
    a = _art(title="Real Madrid ganó la Champions League")
    assert not es_deporte_importante(a)
    a2 = _art(title="Alcaraz venció a Zverev y jugará la final contra Sinner en Turín")
    assert not es_deporte_importante(a2)
    a3 = _art(title="España derrotó a Francia en las semifinales de la Liga de Naciones")
    assert not es_deporte_importante(a3)

# Nombres ambiguos: barrios/calles que son también clubes
# (Temperley, Sarmiento, Chacarita, Banfield, etc.)
# Solo matchean con contexto deportivo claro.

def test_no_deporte_temperley_laboral():
    a = _art(title="Express Beer: 220 despidos en la fábrica de Temperley")
    assert not es_deporte_importante(a)

def test_no_deporte_temperley_comedor():
    a = _art(title="Comedor comunitario de Temperley abrió sus puertas")
    assert not es_deporte_importante(a)

def test_no_deporte_sarmiento_estacion():
    a = _art(title="Sarmiento: nueva estación de tren inaugurada")
    assert not es_deporte_importante(a)

def test_no_deporte_banfield_localidad():
    a = _art(title="Banfield: la localidad celebró su fiesta patronal")
    assert not es_deporte_importante(a)

def test_no_deporte_tigre_nautico():
    a = _art(title="Tigre: el club náutico abrió sus puertas para el verano")
    assert not es_deporte_importante(a)

def test_deporte_temperley_con_contexto():
    a = _art(title="Temperley venció a Banfield en el clásico del sur")
    assert es_deporte_importante(a)

def test_deporte_banfield_campeon():
    a = _art(title="Banfield campeón del torneo local")
    assert es_deporte_importante(a)

def test_deporte_chacarita_gano():
    a = _art(title="Chacarita ganó el partido por la zona")
    assert es_deporte_importante(a)

def test_deporte_platense_perdio():
    a = _art(title="Platense perdió contra Vélez en el Monumental")
    assert es_deporte_importante(a)

def test_deporte_tigre_futbol():
    a = _art(title="Tigre del club de fútbol jugó la Copa Argentina")
    assert es_deporte_importante(a)


# ══════════════════════════════════════════════════════════════════════════════
# es_geopolitica
# ══════════════════════════════════════════════════════════════════════════════

def test_geopolitica():
    a = _art(title="Rusia y Ucrania firman tratado de paz en Estambul")
    assert es_geopolitica(a)

def test_geopolitica_diplomacia():
    a = _art(title="China refuerza relaciones diplomáticas con América Latina")
    assert es_geopolitica(a)

def test_geopolitica_onu():
    a = _art(title="La ONU aprobó nuevas sanciones contra Irán")
    assert es_geopolitica(a)

def test_no_geopolitica_local():
    a = _art(title="El intendente de Morón inauguró una plaza")
    assert not es_geopolitica(a)


# ══════════════════════════════════════════════════════════════════════════════
# es_femicidio
# ══════════════════════════════════════════════════════════════════════════════

def test_femicidio():
    a = _art(title="Femicidio en Lanús: mujer asesinada por su pareja")
    assert es_femicidio(a)

def test_no_femicidio():
    a = _art(title="Accidente de tránsito en la ruta 2")
    assert not es_femicidio(a)


# ══════════════════════════════════════════════════════════════════════════════
# es_junk_title
# ══════════════════════════════════════════════════════════════════════════════

def test_junk_efemeride():
    a = _art(title="Efemerides de hoy: que paso un 16 de junio")
    assert es_junk_title(a)

def test_junk_horoscopo():
    a = _art(title="Horoscopo de hoy: que dicen los astros")
    assert es_junk_title(a)

def test_junk_que_paso():
    a = _art(title="Que paso un dia como hoy")
    assert es_junk_title(a)

def test_junk_corto():
    a = _art(title="Corto")
    assert es_junk_title(a)

def test_no_junk():
    a = _art(title="El gobierno anunció un nuevo bono para jubilados")
    assert not es_junk_title(a)


# ══════════════════════════════════════════════════════════════════════════════
# es_posible_ia
# ══════════════════════════════════════════════════════════════════════════════

def test_ia_texto_generico():
    # Texto con patrones IA genéricos y sin metadatos
    # Usar source con confianza neutra (ni muy alta ni muy baja) para no sesgar
    a = _art(
        title="Es importante destacar que en este sentido vale la pena señalar",
        preview="Cabe mencionar que no obstante es fundamental considerar",
        source="ELDESTAPE",
    )
    score = es_posible_ia(a)
    assert score > 0.3, f"Score esperado > 0.3, got {score}"

def test_ia_bajo():
    # Texto normal con datos concretos, source confiable
    a = _art(
        title="Milei anunció un nuevo paquete de medidas económicas",
        preview="El presidente confirmó un bono de $70.000 para jubilados. \"Es un esfuerzo fiscal importante\" dijo el ministro Caputo.",
        source="NA",
    )
    score = es_posible_ia(a)
    assert score < 0.5, f"Score esperado < 0.5, got {score}"

def test_ia_reducida_por_funcionario():
    # Si menciona a Milei, el score se reduce a 0
    a = _art(
        title="Milei anunció nuevas medidas económicas",
        preview="Es importante destacar que en este sentido",
    )
    score = es_posible_ia(a)
    assert score == 0.0, f"Score esperado 0.0 por nombre de funcionario, got {score}"

def test_ia_normal():
    a = _art(
        title="El gobierno anunció un nuevo programa de becas",
        preview="""
            El Ministerio de Educación confirmó hoy la creación de un nuevo
            programa de becas para estudiantes universitarios de todo el país.
            Lo anunció el presidente en una conferencia de prensa.
        """,
    )
    score = es_posible_ia(a)
    assert score < 0.6, f"Score esperado < 0.6, got {score}"


def test_ia_excepcion_no_matchea_substrings_pasado_acusado():
    a = _art(
        title="Es importante destacar que el pasado fue usado por el acusado",
        preview="Cabe mencionar que el procesado no obstante sostiene una narrativa genérica.",
        source="ELDESTAPE",
    )
    score = es_posible_ia(a)
    assert score > 0.0, "Palabras como 'pasado'/'acusado'/'procesado' no deben activar la excepción de funcionarios"


def test_ia_excepcion_si_matchea_funcionario_real():
    a = _art(
        title="Es importante destacar que el pasado discurso de Bullrich",
        preview="Cabe mencionar que no obstante es fundamental considerar lo señalado.",
        source="ELDESTAPE",
    )
    assert es_posible_ia(a) == 0.0


# ══════════════════════════════════════════════════════════════════════════════
# es_propaganda
# ══════════════════════════════════════════════════════════════════════════════

def test_propaganda_lenguaje_emotivo():
    a = _art(title="Escandaloso: el bochornoso episodio del gobierno")
    tecnicas = es_propaganda(a)
    assert "lenguaje_emotivo" in tecnicas

def test_propaganda_etiquetado():
    a = _art(title="La casta populista no entiende la realidad")
    tecnicas = es_propaganda(a)
    assert "etiquetado" in tecnicas

def test_propaganda_conspiracion():
    a = _art(title="Lo que no te cuentan los medios sobre el acuerdo")
    tecnicas = es_propaganda(a)
    assert "conspiracion" in tecnicas

def test_propaganda_exageracion():
    a = _art(title="Sin precedentes: el peor ajuste de la historia")
    tecnicas = es_propaganda(a)
    assert "exageracion" in tecnicas

def test_propaganda_sin_falsos_positivos_ddhh_y_cooperativas():
    assert es_propaganda(_art(
        title="Trabajadores recuperaron la histórica fábrica rosarina tras un fallo histórico",
        preview="La cooperativa sostuvo los puestos de trabajo en la planta.",
    )) == []
    assert es_propaganda(_art(
        title="Reclaman justicia por los desaparecidos durante la dictadura",
        preview="Organismos de derechos humanos pidieron avanzar en la causa por delitos de la dictadura cívico-militar.",
    )) == []

def test_no_propaganda():
    a = _art(title="El índice de inflación de mayo fue del 3,2%")
    assert es_propaganda(a) == []


# ══════════════════════════════════════════════════════════════════════════════
# es_evento_cultural_relevante
# ══════════════════════════════════════════════════════════════════════════════

def test_cultural_relevante():
    a = _art(title="Coldplay vuelve a Buenos Aires en 2026")
    assert es_evento_cultural_relevante(a)

def test_cultural_artista_local():
    a = _art(title="La banda local Los Simios toca en el teatro")
    assert not es_evento_cultural_relevante(a)


# ══════════════════════════════════════════════════════════════════════════════
# _extraer_terminos_clave
# ══════════════════════════════════════════════════════════════════════════════

def test_extraer_terminos():
    terminos = _extraer_terminos_clave("Femicidio en Lanús: mujer asesinada por su pareja")
    assert len(terminos) >= 1
    # Debe incluir palabras significativas > 4 letras (excluyendo stopwords)
    assert "femicidio" in terminos or "asesinada" in terminos or "pareja" in terminos

def test_extraer_terminos_corto():
    # "mundo" tiene 5 letras, pasa el filtro de > 4
    terminos = _extraer_terminos_clave("Hola mundo")
    assert terminos == ["mundo"]

def test_extraer_terminos_solo_stopwords():
    # Solo palabras cortas y stopwords → sin resultados
    terminos = _extraer_terminos_clave("El y la en un")
    assert len(terminos) == 0


# ══════════════════════════════════════════════════════════════════════════════
# get_source_confidence / tier / max_por_fuente
# ══════════════════════════════════════════════════════════════════════════════

def test_confidence_ap():
    assert get_source_confidence("AP") == 10

def test_confidence_infobae():
    assert get_source_confidence("INFOBAE") == 4

def test_confidence_unknown():
    assert get_source_confidence("UNKNOWN") == 5

def test_tier_cables():
    assert tier_de_fuente("AP") == 1
    assert tier_de_fuente("EFE") == 1
    assert tier_de_fuente("NA") == 1

def test_tier_factcheck():
    assert tier_de_fuente("CHEQUEADO") == 2

def test_tier_comunitarias():
    assert tier_de_fuente("ANRED") == 3

def test_tier_mainstream():
    assert tier_de_fuente("CLARIN") == 4

def test_tier_infobae():
    assert tier_de_fuente("INFOBAE") == 5

def test_tier_secundarias():
    assert tier_de_fuente("RT") == 6

def test_tier_unknown():
    assert tier_de_fuente("NOEXISTE") == 9

def test_max_por_fuente_infobae():
    assert max_por_fuente("INFOBAE") == 1

def test_max_por_fuente_normal():
    assert max_por_fuente("CLARIN") == 2
    # NA y cables retornan 3 (tier con cupo más alto)
    assert max_por_fuente("NA") == 3


# ══════════════════════════════════════════════════════════════════════════════
# clasificar_desinformacion
# ══════════════════════════════════════════════════════════════════════════════

def test_desinformacion_sin_contenido():
    """Articulo vacio no clasifica."""
    from informativo_raw.filter_engine import clasificar_desinformacion
    result = clasificar_desinformacion({"title": "", "preview": "", "source": "NA"})
    assert result["tipo"] is None

def test_desinformacion_satira():
    """Fuente BARCELONA siempre se clasifica como satira."""
    from informativo_raw.filter_engine import clasificar_desinformacion
    result = clasificar_desinformacion({"title": "Noticia", "preview": "", "source": "BARCELONA"})
    assert result["tipo"] == "satira_parodia"

def test_desinformacion_contenido_enganoso():
    from informativo_raw.filter_engine import clasificar_desinformacion
    result = clasificar_desinformacion({
        "title": "Esto es lo que no te dijeron sobre la vacuna",
        "preview": "",
        "source": "NA",
    })
    assert result["tipo"] == "contenido_enganoso"
    assert result["severidad"] >= 3

def test_desinformacion_fabricado():
    from informativo_raw.filter_engine import clasificar_desinformacion
    result = clasificar_desinformacion({
        "title": "Noticia normal de politica",
        "preview": "",
        "source": "NA",
    })
    # Sin patrones de desinformacion → None
    assert result["tipo"] is None

def test_desinformacion_conexion_falsa():
    from informativo_raw.filter_engine import clasificar_desinformacion
    result = clasificar_desinformacion({
        "title": "No vas a creer lo que paso en el congreso",
        "preview": "",
        "source": "NA",
    })
    assert result["tipo"] == "conexion_falsa"


# ══════════════════════════════════════════════════════════════════════════════
# get_credibility_score
# ══════════════════════════════════════════════════════════════════════════════

def test_credibility_score_ap():
    """Cable internacional tiene score alto."""
    from informativo_raw.filter_engine import get_credibility_score
    result = get_credibility_score({"title": "News", "preview": "", "source": "AP"})
    assert result["score"] >= 8
    assert result["tier"] in ("wire", "wire_en")

def test_credibility_score_infobae_con_clickbait():
    from informativo_raw.filter_engine import get_credibility_score
    result = get_credibility_score({
        "title": "Atención conductores: la nueva multa que llega",
        "preview": "",
        "source": "INFOBAE",
    })
    assert result["score"] < 5
    assert "clickbait" in result["penalties"]

def test_credibility_score_publinota():
    from informativo_raw.filter_engine import get_credibility_score
    result = get_credibility_score({
        "title": "Contenido patrocinado: beneficios de la nueva app",
        "preview": "",
        "source": "CLARIN",
    })
    assert "publinota" in result["penalties"]

def test_credibility_score_desconocida():
    from informativo_raw.filter_engine import get_credibility_score
    result = get_credibility_score({
        "title": "Noticia generica",
        "preview": "",
        "source": "NOEXISTE",
    })
    assert 0 <= result["score"] <= 10
    assert result["tier"] == "desconocida"


# ══════════════════════════════════════════════════════════════════════════════
# detectar_blindspots
# ══════════════════════════════════════════════════════════════════════════════

def test_detectar_blindspots_no_alternativa():
    """Articulo mainstream no se evalua como blindspot."""
    from informativo_raw.filter_engine import detectar_blindspots
    articulos = [{
        "title": "Noticia mainstream cualquiera",
        "preview": "",
        "source": "CLARIN",
    }]
    result = detectar_blindspots(articulos, horas=72)
    assert len(result) == 0

def test_detectar_blindspots_titulo_corto():
    """Titulo con menos de 2 terminos clave no genera blindspot."""
    from informativo_raw.filter_engine import detectar_blindspots
    articulos = [{
        "title": "Hola mundo",
        "preview": "",
        "source": "ANRED",
    }]
    result = detectar_blindspots(articulos, horas=72)
    assert len(result) == 0


# ── Tests para source pooling ────────────────────────────────────────────────

class TestSourcePooling:
    def test_frecuencia_cables(self):
        """Cables se scrapean cada ciclo."""
        assert get_scrape_frequency("AP") == 1
        assert get_scrape_frequency("EFE") == 1
        assert get_scrape_frequency("BBCMUNDO") == 1

    def test_frecuencia_comunitarias(self):
        """Comunitarias cada 2 ciclos."""
        assert get_scrape_frequency("ANRED") == 2
        assert get_scrape_frequency("LAVACA") == 2
        assert get_scrape_frequency("INFONEWS") == 2

    def test_frecuencia_zonawest(self):
        """Zona Oeste cada 3 ciclos."""
        assert get_scrape_frequency("UNMEDIO") == 3
        assert get_scrape_frequency("VIVIELOESTE") == 3

    def test_frecuencia_secundarias(self):
        """Secundarias cada 4 ciclos."""
        assert get_scrape_frequency("RT") == 4
        assert get_scrape_frequency("SPUTNIK") == 4

    def test_frecuencia_mainstream(self):
        """Mainstream cada ciclo."""
        assert get_scrape_frequency("CLARIN") == 1
        assert get_scrape_frequency("PAGINA12") == 1

    def test_frecuencia_infobae(self):
        assert get_scrape_frequency("INFOBAE") == 1

    def test_frecuencia_factcheck(self):
        assert get_scrape_frequency("CHEQUEADO") == 1

    def test_frecuencia_default(self):
        """Fuente desconocida usa default."""
        from informativo_raw.config import TIER_SCRAPE_FREQUENCY
        assert get_scrape_frequency("UNKNOWN") == TIER_SCRAPE_FREQUENCY["default"]


# ── Tests para credibility threshold (Q3) ─────────────────────────────────

class TestCredibilityThreshold:
    def test_threshold_cables(self):
        """Cables tienen threshold bajo."""
        assert get_credibility_threshold("AP") < 0.4
        assert get_credibility_threshold("EFE") < 0.4

    def test_threshold_mainstream(self):
        """Mainstream threshold medio."""
        t = get_credibility_threshold("CLARIN")
        assert 0.3 < t < 0.6

    def test_threshold_secundarias(self):
        """Secundarias threshold alto."""
        assert get_credibility_threshold("RT") >= 0.5

    def test_threshold_comunitarias(self):
        """Comunitarias tolerancia."""
        t = get_credibility_threshold("ANRED")
        assert t < 0.5

    def test_threshold_default(self):
        """Desconocida usa default."""
        assert get_credibility_threshold("UNKNOWN") == 0.5


# ── Tests para YAML keywords (T1) ──────────────────────────────────────────

class TestYamlKeywords:
    def test_cargar_keywords_existente(self, tmp_path):
        """Carga YAML si existe."""
        import yaml
        data = {"farandula": {"keywords": ["wanda nara"], "patterns": []}}
        kw_path = tmp_path / "keywords.yaml"
        kw_path.write_text(yaml.dump(data), encoding="utf-8")
        kws = cargar_keywords(str(kw_path))
        assert "farandula" in kws
        assert kws["farandula"]["keywords"] == ["wanda nara"]

    def test_cargar_keywords_inexistente(self):
        """Ruta inexistente → dict vacío sin error."""
        import informativo_raw.filter_engine as filter_engine
        old_cache = filter_engine._KEYWORDS_CACHE
        filter_engine._KEYWORDS_CACHE = None
        kws = cargar_keywords("/no/existe/keywords.yaml")
        assert kws == {}
        filter_engine._KEYWORDS_CACHE = old_cache

    def test_cargar_keywords_malformed(self, tmp_path):
        """YAML inválido → dict vacío sin error."""
        import informativo_raw.filter_engine as filter_engine
        filter_engine._KEYWORDS_CACHE = None
        kw_path = tmp_path / "bad_keywords.yaml"
        kw_path.write_text("{{{ not yaml: [}\n", encoding="utf-8")
        kws = cargar_keywords(str(kw_path))
        assert kws == {}

    def test_recargar_keywords(self):
        """recargar_keywords() invalida el cache previo y recarga desde disco."""
        import informativo_raw.filter_engine as filter_engine

        filter_engine._KEYWORDS_CACHE = {"stale": {"keywords": ["centinela_viejo"]}}
        reloaded = recargar_keywords()
        assert "stale" not in reloaded
        assert reloaded is filter_engine._KEYWORDS_CACHE
        assert cargar_keywords() is reloaded

    def test_yaml_keywords_activas_en_filtros(self):
        """Keywords de filter_keywords.yaml participan en es_farandula y es_publinota."""
        recargar_keywords()
        assert es_farandula(_art(title="Lizy Tagliani habló sobre su nuevo programa"))
        assert es_publinota(_art(title="Mercedes Benz presentó su nuevo modelo eléctrico"))


# ══════════════════════════════════════════════════════════════════════════════
# Regresión editorial: autoayuda, guía compra SEO, policial doméstico, interna
# ══════════════════════════════════════════════════════════════════════════════

class TestNuevosFiltrosEditorial:
    def test_autoayuda_leak_193722_baenegocios(self):
        from informativo_raw.filter_engine import es_autoayuda
        art = _art(
            title="Personas que niegan sus problemas",
            preview=(
                "¿Cómo ayudar al que no quiere recibir ayuda? Son muchas las personas que niegan "
                "su problema. Enfermedades, trastornos mentales, adicciones o situaciones de "
                "dependencia emocional."
            ),
            source="BAENEGOCIOS",
            url="https://www.baenegocios.com/columnistas/personas-que-niegan-sus-problemas/",
        )
        assert es_autoayuda(art)

    def test_autoayuda_variantes_y_falsos_positivos(self):
        from informativo_raw.filter_engine import es_autoayuda
        assert es_autoayuda(_art(title="Cómo mejorar la autoestima en 5 pasos"))
        assert es_autoayuda(_art(title="Qué significa dormir mal según la psicología"))
        assert es_autoayuda(_art(title="Personas que no pueden decir que no en sus vínculos"))
        assert es_autoayuda(_art(title="Cinco malos hábitos que debés evitar para cuidar tu salud"))
        assert es_autoayuda(_art(title="Guía de desarrollo personal y apego emocional"))

        # No usar \bautoestima\b suelto
        assert not es_autoayuda(_art(
            title="Un estudio analizó la autoestima escolar en estudiantes secundarios",
            preview="El relevamiento midió resultados educativos en diez distritos.",
        ))
        # Excepción de interés público
        assert not es_autoayuda(_art(
            title="Salud pública: fortalecen la atención por dependencia emocional en hospitales",
            preview="El presupuesto provincial ampliará equipos en el marco de la ley de salud mental.",
        ))
        assert not es_autoayuda(_art(
            title="SEDRONAR advirtió por consumos problemáticos sin política pública",
            preview="Señalan cómo ayudar al que no quiere asistir sin dispositivos estatales.",
        ))
        # Frase económica con 'personas que no pueden pagar'
        assert not es_autoayuda(_art(
            title="El tarifazo golpea a personas que no pueden pagar la luz",
            preview="Vecinos presentaron un amparo colectivo en el juzgado federal.",
        ))
        # Columna económica válida de BAENEGOCIOS
        assert not es_autoayuda(_art(
            title="La industria manufacturera cayó 3,2% interanual en noviembre",
            preview="El informe sectorial registró contracción en el empleo formal y exportaciones.",
            source="BAENEGOCIOS",
        ))

    def test_guia_compra_seo_leak_193091_zonanorte(self):
        from informativo_raw.filter_engine import es_guia_compra_seo
        art = _art(
            title="Televisor o pantalla de computadora ¿cuál conviene para el cuarto de los chicos?",
            preview=(
                "Elegir una pantalla para el dormitorio de los chicos implica considerar mucho más "
                "que el tamaño o el precio del equipo. Un televisor y un monitor responden a "
                "necesidades diferentes."
            ),
            source="ZONANORTE",
        )
        assert es_guia_compra_seo(art)
        assert es_guia_compra_seo(_art(
            title="Regalar un celular en Navidad: qué tener en cuenta antes de elegir el equipo ideal",
            source="VIVIELOESTE",
        ))
        assert es_guia_compra_seo(_art(
            title="Guía de compra: cómo elegir la mejor notebook para trabajar desde casa",
        ))
        assert not es_guia_compra_seo(_art(
            title="Los precios de televisores y celulares subieron 12% tras la devaluación",
            preview="El consumo masivo registró una fuerte caída durante el último trimestre.",
        ))

    def test_policial_domestico_leak_193719_y_excepcion_institucional(self):
        from informativo_raw.filter_engine import es_policial_domestico
        leak = _art(
            title="Tensión en pleno centro de Quilmes: un hombre se encerró con un arma en un departamento del piso 14",
            preview=(
                "Un importante operativo policial se desplegó en un edificio de Quilmes Centro, "
                "luego de que un hombre se encerrara en una habitación de su departamento mientras "
                "tenía un arma de fuego."
            ),
            source="CRONICA",
        )
        assert es_policial_domestico(leak)
        assert es_policial_domestico(_art(title="Se atrincheró en su casa tras una discusión familiar"))
        assert es_policial_domestico(_art(title="Motochorros asaltaron una despensa: quedó registrado en video"))
        assert es_policial_domestico(_art(title="Ladrones asaltaron un supermercado chino y hay dos detenidos"))

        # Excepciones institucionales y sociales
        assert not es_policial_domestico(_art(
            title="Violencia institucional: denuncian gatillo fácil tras operativo policial en una vivienda",
            preview="Organizaciones de derechos humanos acompañan el reclamo de justicia.",
        ))
        assert not es_policial_domestico(_art(
            title="Femicidio en Quilmes: operativo policial en un departamento y marcha por justicia",
            preview="La familia convocó a una protesta frente a los tribunales.",
        ))
        assert not es_policial_domestico(_art(
            title="Motín y denuncia de torturas en una comisaría tras detenciones arbitrarias",
            preview="Interviene un organismo de DD.HH. en la causa federal.",
        ))
        assert not es_policial_domestico(_art(
            title="Desbaratan taller clandestino vinculado a trata de personas en operativo policial en un edificio",
            preview="La causa federal investiga además lavado de dinero.",
        ))

    def test_interna_partidaria_vacia_sin_falso_positivo_produccion_interna(self):
        from informativo_raw.filter_engine import es_interna_partidaria_vacia
        assert es_interna_partidaria_vacia(_art(title="El dirigente abrió la puerta a una nueva candidatura"))
        assert es_interna_partidaria_vacia(_art(title="Estalló la interna en el PJ por el armado de listas"))
        assert es_interna_partidaria_vacia(_art(title="Rumores de gabinete y pase de factura tras los cruces en redes"))
        assert es_interna_partidaria_vacia(_art(title="El legislador le respondió en X con dureza"))
        # Caso real 184991: "producción interna en tres sectores"
        assert not es_interna_partidaria_vacia(_art(
            title="Expansión de sectores clave contribuyen a soberanía de Etiopía",
            preview="Etiopía impulsa la expansión de la producción interna en tres sectores vitales.",
            source="PRENSALATINA",
        ))

    def test_yaml_incluye_nuevas_categorias(self):
        kws = recargar_keywords()
        assert "autoayuda" in kws
        assert "guia_compra_seo" in kws
        assert "policial_domestico" in kws


# ══════════════════════════════════════════════════════════════════════════════
# detectar_blindspots con DB temporal (formato fecha YYYY-MM-DD HH:MM:SS e id)
# ══════════════════════════════════════════════════════════════════════════════

def test_detectar_blindspots_formato_fecha_y_id(tmp_path, monkeypatch, fixed_now):
    import sqlite3
    from datetime import datetime, timedelta
    import informativo_raw.filter_engine as fe

    class _FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_now

    monkeypatch.setattr(fe, "datetime", _FrozenDatetime)

    db_file = tmp_path / "test_bs.db"
    reciente = (fixed_now - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
    vieja = (fixed_now - timedelta(hours=120)).strftime("%Y-%m-%d %H:%M:%S")

    with closing(sqlite3.connect(db_file)) as conn, conn:
        conn.execute("""
            CREATE TABLE articles (
                id INTEGER PRIMARY KEY,
                source TEXT,
                title TEXT,
                preview TEXT,
                url TEXT,
                scraped_at TEXT
            )
        """)
        conn.execute(
            "INSERT INTO articles VALUES (1, 'ANRED', 'Asamblea de trabajadores en fábrica recuperada Quilmes', 'Texto.', 'https://anred.org/1', ?)",
            (reciente,),
        )
        conn.execute(
            "INSERT INTO articles VALUES (2, 'CLARIN', 'Conflicto de minería en Jáchal moviliza comunidades', 'Texto.', 'https://clarin.com/2', ?)",
            (reciente,),
        )
        conn.execute(
            "INSERT INTO articles VALUES (3, 'PAGINA12', 'Asamblea de trabajadores en fábrica recuperada Quilmes', 'Texto.', 'https://p12.com/3', ?)",
            (vieja,),
        )

    monkeypatch.setattr(fe, "DB_PATH", str(db_file))
    assert "PROGRESSIVEINTL" in fe.BLINDSPOT_ALTERNATIVAS
    for zo in fe.TIER_ZO:
        assert zo not in fe.BLINDSPOT_ALTERNATIVAS

    arts = [
        {"id": 10, "source": "ANRED", "title": "Asamblea de trabajadores en fábrica recuperada Quilmes"},
        {"id": 11, "source": "PROGRESSIVEINTL", "title": "Conflicto de minería en Jáchal moviliza comunidades"},
    ]
    res = fe.detectar_blindspots(arts, horas=48)
    ids = [r["id"] for r in res]
    assert 10 in ids  # el de CLARIN no coincide y el de P12 es viejo (120h > 48h)
    assert 11 not in ids  # CLARIN sí cubrió dentro de 48h


# ══════════════════════════════════════════════════════════════════════════════
# score_noticiabilidad_comunitaria
# ══════════════════════════════════════════════════════════════════════════════

class TestScoreNoticiabilidadComunitaria:
    def test_cooperativa_concisa_vence_mainstream_largo(self):
        from informativo_raw.filter_engine import score_noticiabilidad_comunitaria
        coop = _art(
            title="Cooperativa textil recuperó 120 puestos de trabajo en Berazategui",
            preview=(
                'La asamblea de trabajadores sostuvo: "No vamos a cerrar la planta". '
                "El proyecto productivo sostiene ingresos para 120 familias."
            ),
            source="ANSOL",
        )
        mainstream_largo = _art(
            title="Interna en el oficialismo por los rumores de gabinete",
            preview=("El espacio político atraviesa días intensos de negociaciones y llamados telefónicos. " * 12).strip(),
            source="CLARIN",
        )
        bd_coop = score_noticiabilidad_comunitaria(coop, return_breakdown=True)
        bd_main = score_noticiabilidad_comunitaria(mainstream_largo, return_breakdown=True)
        assert bd_coop["score"] > bd_main["score"] + 30
        assert bd_coop["base_fuente"] == 16.0
        assert bd_coop["procesos"] > 0
        assert bd_coop["protagonismo"] > 0
        assert bd_main["calidad"] <= 14.0
        assert bd_main["penalizaciones"] <= -12.0

    def test_caps_duros_y_blindspot(self):
        from informativo_raw.filter_engine import score_noticiabilidad_comunitaria
        art = {
            "id": 77,
            "source": "ANRED, LAVACA",
            "title": (
                "Cooperativa de trabajadores exige agua segura, derechos humanos, "
                "hospital público y vivienda digna en asamblea de vecinos mapuche"
            ),
            "preview": (
                'El sindicato junto a 500 familias denunció: "Exigimos presupuesto para la escuela pública". '
                "La movilización contra el tarifazo y los despidos sumó organizaciones barriales."
            ),
        }
        bd = score_noticiabilidad_comunitaria(art, blindspot_ids={77}, return_breakdown=True)
        assert bd["base_fuente"] == 16.0
        assert bd["procesos"] == 32.0
        assert bd["protagonismo"] == 20.0
        assert bd["blindspot"] == 18.0
        assert bd["is_blindspot"] is True
        assert 0.0 <= bd["score"] <= 100.0

    def test_penalizacion_anula_blindspot_y_protege_con_procesos(self):
        from informativo_raw.filter_engine import score_noticiabilidad_comunitaria
        policial = {
            "id": 99,
            "source": "ANRED",
            "title": "Un hombre se encerró con un arma en un departamento",
            "preview": "Un importante operativo policial se desplegó en un edificio de Quilmes Centro durante varias horas.",
        }
        bd_pol = score_noticiabilidad_comunitaria(policial, is_blindspot=True, return_breakdown=True)
        assert bd_pol["penalizaciones"] <= -25.0
        assert bd_pol["blindspot"] == 0.0
        assert bd_pol["is_blindspot"] is False

        auto = {
            "id": 100,
            "source": "BAENEGOCIOS",
            "title": "Personas que niegan sus problemas",
            "preview": "¿Cómo ayudar al que no quiere recibir ayuda? Situaciones de dependencia emocional.",
        }
        assert score_noticiabilidad_comunitaria(auto, return_breakdown=True)["penalizaciones"] <= -25.0

        guia = {
            "id": 101,
            "source": "ZONANORTE",
            "title": "Televisor o pantalla de computadora ¿cuál conviene para el cuarto de los chicos?",
            "preview": "Elegir el equipo ideal implica mirar el tamaño y las conexiones disponibles para estudiar.",
        }
        assert score_noticiabilidad_comunitaria(guia, return_breakdown=True)["penalizaciones"] <= -25.0

        # Lifestyle NO penaliza si hay proceso social / protagonismo
        comedor_receta = {
            "id": 102,
            "source": "UNMEDIO",
            "title": "Receta solidaria en el comedor comunitario con vecinos del barrio",
            "preview": "Trabajadores y familias prepararon 300 porciones en la olla popular del distrito.",
        }
        bd_com = score_noticiabilidad_comunitaria(comedor_receta, return_breakdown=True)
        assert "lifestyle" not in bd_com["penalizaciones_detalle"]


def test_ssot_subconjuntos_tiers_exportados_e_infobae_base_cero():
    import informativo_raw.source_policy as sp
    import informativo_raw.filter_engine as fe
    import informativo_raw.pasquin_selection as ps
    from informativo_raw.filter_engine import _base_fuente_score

    for nombre in (
        "SUR_GLOBAL_SOURCES",
        "COMUNITARIAS_AR",
        "ZO_STRICT",
        "ZO_OTHER",
        "MAINSTREAM_CONTRASTE",
        "CABLES_REF_ES",
        "CABLES_REF_EN",
    ):
        assert getattr(fe, nombre) is getattr(sp, nombre)
        assert getattr(ps, nombre) is getattr(sp, nombre)

    assert _base_fuente_score("INFOBAE") == 0.0
    assert _base_fuente_score("CLARIN") == 2.0
    assert _base_fuente_score("ANRED") == 16.0
    assert _base_fuente_score("NODAL") == 14.0


# ══════════════════════════════════════════════════════════════════════════════
# es_horoscopo / es_clima_forecast / es_agenda
# ══════════════════════════════════════════════════════════════════════════════

class TestFiltrosHoroscopoClimaAgenda:
    def test_es_horoscopo(self):
        from informativo_raw.filter_engine import es_horoscopo

        assert es_horoscopo(_art(title="Horóscopo semanal para cada signo"))
        assert es_horoscopo(_art(title="Luna en Aries: qué energía trae"))
        assert es_horoscopo(_art(title="Cómo interpretar tu carta astral y numerología"))
        assert not es_horoscopo(_art(title="", preview=""))
        assert not es_horoscopo(_art(title="Debate parlamentario sobre tarifas públicas"))

    def test_es_clima_forecast(self):
        from informativo_raw.filter_engine import es_clima_forecast

        assert es_clima_forecast(_art(title="Clima en AMBA: jornada fresca y nublada"))
        assert es_clima_forecast(_art(title="Pronóstico del tiempo para mañana en la ciudad"))
        assert es_clima_forecast(_art(title="Clima en Morón para este fin de semana"))
        assert not es_clima_forecast(_art(title="", preview=""))
        assert not es_clima_forecast(_art(title="La sequía prolongada impacta la cosecha regional"))

    def test_es_agenda(self):
        from informativo_raw.filter_engine import es_agenda

        assert es_agenda(_art(title="Convocatoria abierta para el nuevo ciclo anual"))
        assert es_agenda(_art(title="Charla gratuita en el centro cultural barrial"))
        assert es_agenda(_art(title="Feria con entrada libre y gratuita este sábado"))
        assert not es_agenda(_art(title="Trabajadores convocaron a una asamblea por salarios"))


# ══════════════════════════════════════════════════════════════════════════════
# Cobertura cross-source sobre temp_store real
# ══════════════════════════════════════════════════════════════════════════════

def _insert_article_with_ts(store, *, source: str, title: str, url: str, scraped_at: str, preview: str = "Cobertura informativa amplia con datos concretos."):
    import sqlite3

    with closing(sqlite3.connect(store.db_path)) as conn, conn:
        conn.execute(
            "INSERT INTO articles (source, title, url, preview, scraped_at) VALUES (?, ?, ?, ?, ?)",
            (source, title, url, preview, scraped_at),
        )
        conn.commit()


class TestCoberturaCrossSource:
    def test_tiene_cobertura_suficiente(self, temp_store, tmp_path, monkeypatch, fixed_now):
        from datetime import datetime, timedelta
        import informativo_raw.filter_engine as fe
        import informativo_raw.source_policy as sp

        class _FrozenDatetime(datetime):
            @classmethod
            def now(cls, tz=None):
                return fixed_now

        monkeypatch.setattr(fe, "datetime", _FrozenDatetime)
        monkeypatch.setattr(fe, "DB_PATH", temp_store.db_path)
        monkeypatch.setattr(sp, "DB_PATH", temp_store.db_path)
        monkeypatch.setattr(sp, "CONFIDENCE_CACHE_PATH", str(tmp_path / "conf.json"))

        reciente = (fixed_now - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%S")
        vieja = (fixed_now - timedelta(hours=120)).strftime("%Y-%m-%dT%H:%M:%S")

        titulo = "Femicidio en Quilmes conmociona a la comunidad local"
        assert not fe.tiene_cobertura_suficiente(_art(title="Hola", source="ANRED"))

        _insert_article_with_ts(
            temp_store, source="CLARIN", title=titulo,
            url="https://clarin.com/nota-1", scraped_at=reciente,
        )
        _insert_article_with_ts(
            temp_store, source="PAGINA12", title=titulo,
            url="https://pagina12.com.ar/nota-2", scraped_at=reciente,
        )
        # No debe contar: URL excluida por /teleshow/
        _insert_article_with_ts(
            temp_store, source="INFOBAE", title=titulo,
            url="https://infobae.com/teleshow/nota-3", scraped_at=reciente,
        )
        # No debe contar: fuera de la ventana de 72h
        _insert_article_with_ts(
            temp_store, source="LANACION", title=titulo,
            url="https://lanacion.com.ar/nota-4", scraped_at=vieja,
        )

        # Solo 2 fuentes válidas + actual = 3 < min_medios=4
        assert not fe.tiene_cobertura_suficiente(_art(title=titulo, source="ANRED"), min_medios=4, horas=72)

        _insert_article_with_ts(
            temp_store, source="TELAM", title=titulo,
            url="https://telam.com.ar/nota-5", scraped_at=reciente,
        )
        # Ahora 3 fuentes válidas + actual = 4 >= 4
        assert fe.tiene_cobertura_suficiente(_art(title=titulo, source="ANRED"), min_medios=4, horas=72)

    def test_cobertura_multifuente(self, temp_store, tmp_path, monkeypatch, fixed_now):
        from datetime import datetime, timedelta
        import informativo_raw.filter_engine as fe
        import informativo_raw.source_policy as sp

        class _FrozenDatetime(datetime):
            @classmethod
            def now(cls, tz=None):
                return fixed_now

        monkeypatch.setattr(fe, "datetime", _FrozenDatetime)
        monkeypatch.setattr(fe, "DB_PATH", temp_store.db_path)
        monkeypatch.setattr(sp, "DB_PATH", temp_store.db_path)
        monkeypatch.setattr(sp, "CONFIDENCE_CACHE_PATH", str(tmp_path / "conf.json"))

        reciente = (fixed_now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%S")
        titulo = "Conflicto ferroviario paraliza ramal Sarmiento en Merlo"

        # ZO y fuentes con confianza >= 5 pasan directo
        assert fe.cobertura_multifuente(_art(title=titulo, source="UNMEDIO")) == (True, [])
        assert fe.cobertura_multifuente(_art(title=titulo, source="CLARIN")) == (True, [])

        # Baja confianza (RT=3) con < 2 términos clave
        assert fe.cobertura_multifuente(_art(title="Hola", source="RT")) == (False, [])

        # RT (3) sin fuentes extra confiables
        assert fe.cobertura_multifuente(_art(title=titulo, source="RT")) == (False, [])

        # Fuente de MENOR confianza (SPUTNIK=2) no valida a RT (3)
        _insert_article_with_ts(
            temp_store, source="SPUTNIK", title=titulo,
            url="https://sputnik.test/1", scraped_at=reciente,
        )
        assert fe.cobertura_multifuente(_art(title=titulo, source="RT")) == (False, [])

        # Fuente de MAYOR confianza (NA=10) sí valida a RT (3)
        _insert_article_with_ts(
            temp_store, source="NA", title=titulo,
            url="https://na.test/1", scraped_at=reciente,
        )
        pasa, fuentes = fe.cobertura_multifuente(_art(title=titulo, source="RT"))
        assert pasa is True
        assert fuentes == ["NA"]


# ══════════════════════════════════════════════════════════════════════════════
# update_source_confidence y get_source_confidence (persistencia y clamp)
# ══════════════════════════════════════════════════════════════════════════════

class TestAdaptiveConfidence:
    def test_descarte_y_retencion_con_topes_y_persistencia(self, tmp_path, monkeypatch):
        import json
        import informativo_raw.source_policy as sp

        cache_file = tmp_path / "confidence_cache.json"
        monkeypatch.setattr(sp, "CONFIDENCE_CACHE_PATH", str(cache_file))

        # Menos de 5 muestras no ajusta todavía
        for _ in range(4):
            sp.update_source_confidence("CLARIN", was_discarded=True)
        assert json.loads(cache_file.read_text(encoding="utf-8"))["CLARIN"]["ajuste"] == 0

        # Con total >= 5 y ratio >= 0.6 decrementa ajuste hasta tope -5
        for _ in range(6):
            sp.update_source_confidence("CLARIN", was_discarded=True)
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        assert data["CLARIN"]["ajuste"] == -5
        assert data["CLARIN"]["total"] == 10
        assert data["CLARIN"]["discard"] == 10

        # Recompensa de retención cuando total >= 5 sube +0.5 hasta tope +5
        for _ in range(15):
            sp.update_source_confidence("NA", was_discarded=False)
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        assert data["NA"]["ajuste"] == 5

    def test_get_source_confidence_clamp_uno_a_diez(self, tmp_path, monkeypatch):
        import json
        import informativo_raw.source_policy as sp

        cache_file = tmp_path / "confidence_cache.json"
        cache_file.write_text(
            json.dumps({
                "SPUTNIK": {"ajuste": -5, "total": 10, "discard": 10, "feedback": 0},
                "AP": {"ajuste": 5, "total": 10, "discard": 0, "feedback": 0},
            }),
            encoding="utf-8",
        )
        monkeypatch.setattr(sp, "CONFIDENCE_CACHE_PATH", str(cache_file))

        # Base SPUTNIK=2 + (-5) -> clamp a 1
        assert sp.get_source_confidence("SPUTNIK") == 1
        # Base AP=10 + 5 -> clamp a 10
        assert sp.get_source_confidence("AP") == 10


# ══════════════════════════════════════════════════════════════════════════════
# get_credibility_score: penalización por posible_ia y propaganda
# ══════════════════════════════════════════════════════════════════════════════

def test_credibility_score_penaliza_posible_ia_y_propaganda(tmp_path, monkeypatch):
    import informativo_raw.filter_engine as fe
    import informativo_raw.source_policy as sp

    monkeypatch.setattr(sp, "CONFIDENCE_CACHE_PATH", str(tmp_path / "conf.json"))

    art_ia = _art(
        title="Es importante destacar que en este sentido vale la pena señalar",
        preview="Cabe mencionar que no obstante es fundamental considerar por otra parte.",
        source="ELDESTAPE",
    )
    res_ia = fe.get_credibility_score(art_ia)
    assert "posible_ia" in res_ia["penalties"]
    assert res_ia["score"] == 4.0

    art_prop = _art(
        title="Escandaloso: la casta populista en el peor de la historia",
        preview=(
            'Milei afirmó: "El acuerdo de 2026 es histórico". '
            "Lo que no te cuentan los medios y todos saben sobre el debate."
        ),
        source="CLARIN",
    )
    res_prop = fe.get_credibility_score(art_prop)
    assert "posible_ia" not in res_prop["penalties"]
    assert any(p.startswith("propaganda:") for p in res_prop["penalties"])
    assert res_prop["score"] == 5.0
