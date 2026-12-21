"""Output serializers for pasquin data."""

import json


def articulo_to_dict(a: dict, tier_labeler):
    d = {
        "id": a["id"],
        "title": (a.get("title") or "").strip(),
        "preview": (a.get("preview") or "").strip(),
        "source": a.get("source", ""),
        "url": a.get("url", ""),
        "category": a.get("category", ""),
        "published_at": a.get("published_at", ""),
        "_section_key": "",
    }
    if a.get("_posible_ia"):
        d["_posible_ia"] = round(a["_posible_ia"], 2)
    if a.get("_propaganda"):
        d["_propaganda"] = a["_propaganda"]
    if a.get("_desmentido"):
        d["_desmentido"] = {
            "title": a["_desmentido"].get("title", ""),
            "verdict": a["_desmentido"].get("verdict", ""),
        }
    if a.get("_chequeado_ref"):
        d["_chequeado_ref"] = {
            "title": a["_chequeado_ref"].get("title", ""),
            "verdict": a["_chequeado_ref"].get("verdict", ""),
        }
    if a.get("_cobertura_extra"):
        d["_cobertura_extra"] = a["_cobertura_extra"]
    if a.get("_femicidio"):
        d["_femicidio"] = True
    if a.get("_note"):
        d["_note"] = True
    # ── Metadatos de deduplicación ──
    if a.get("_merged"):
        d["_merged"] = True
        d["_cluster_size"] = a["_cluster_size"]
        d["_cluster_sources"] = a.get("_cluster_sources", [])
        d["_cluster_ids"] = a.get("_cluster_ids", [])
    if "_score_editorial" in a and a["_score_editorial"] is not None:
        d["score_editorial"] = round(float(a["_score_editorial"]), 2)
    if "_blindspot" in a:
        d["blindspot"] = bool(a["_blindspot"])
    # ── Etiqueta de transparencia (V3) ──
    label = tier_labeler(a.get("source", ""))
    if label:
        d["_tier_label"] = label
    return d


def output_json(sections: dict, articles: list[dict], raw_count: int,
                filtered_count: int, date_str: str, section_mode: str = "generic",
                blindspots: list | None = None, alt_first: bool = False,
                hitl: dict | None = None,
                selection_profile: str = "comunitario", *,
                section_order: list[str], section_namer, tier_labeler):
    data = {
        "date": date_str,
        "raw_count": raw_count,
        "filtered_count": filtered_count,
        "total_articles": len(articles),
        "section_mode": section_mode,
        "selection_profile": selection_profile,
        "alt_first": alt_first,
        "sections": {},
    }
    if hitl:
        data["_hitl"] = hitl
    if blindspots:
        data["_blindspots"] = blindspots
    for sec_name in section_order:
        sec_articles = sections.get(sec_name, [])
        if not sec_articles:
            continue
        display_name = section_namer(sec_name, section_mode)
        data["sections"][display_name] = [
            articulo_to_dict(a, tier_labeler)
            for a in sec_articles
        ]

    print(json.dumps(data, ensure_ascii=False, indent=2))


def output_human(sections: dict, articles: list[dict], raw_count: int,
                 filtered_count: int, date_str: str, section_mode: str = "generic",
                 blindspots: list | None = None, *, section_order: list[str],
                 section_namer):
    print(f"Fecha: {date_str}")
    print(f"Artículos: {len(articles)} ({raw_count} brutos, {filtered_count} filtrados)")
    print()
    for sec_name in section_order:
        sec_articles = sections.get(sec_name, [])
        if not sec_articles:
            continue
        display_name = section_namer(sec_name, section_mode)
        print(f"── {display_name} ({len(sec_articles)}) ──")
        for a in sec_articles:
            titulo = (a.get("title") or "").strip()
            if len(titulo) > 100:
                titulo = titulo[:97] + "..."
            markers = ""
            if a.get("_propaganda"):
                markers += " ⚠️"
            if a.get("_posible_ia"):
                markers += " 🤖"
            if a.get("_desmentido"):
                markers += " ❌"
            if a.get("_chequeado_ref"):
                markers += " ✅"
            if a.get("_merged") and a.get("_cluster_size", 1) > 1:
                sources = a.get("_cluster_sources", [])
                srcs = ", ".join(sources[:5])
                if len(sources) > 5:
                    srcs += f"…(+{len(sources)-5})"
                markers += f" 🔗({a['_cluster_size']}): {srcs}"
            print(f"  {a['id']:>5}  [{a.get('source',''):<12}] {titulo}{markers}")
        print()
    if blindspots:
        print(f"\n{'─' * 50}")
        print(f"🔍 BLINDSPOTS — {len(blindspots)} temas que mainstream no cubre")
        print(f"{'─' * 50}")
        for bs in blindspots[:5]:
            print(f"  • {bs.get('titulo', '')[:90]}")
            print(f"    Fuente: {bs.get('fuente_alternativa', '?')}")
        if len(blindspots) > 5:
            print(f"  … y {len(blindspots) - 5} más")
        print()

    print("IDs por sección:")
    for sec_name in section_order:
        sec_articles = sections.get(sec_name, [])
        if sec_articles:
            ids = [str(a["id"]) for a in sec_articles]
            display_name = section_namer(sec_name, section_mode)
            print(f"  {display_name}: {', '.join(ids)}")
        print()
