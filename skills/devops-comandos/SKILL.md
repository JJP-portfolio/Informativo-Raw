---
name: devops-comandos
description: Guia de comandos para monitoreo, logs, diagnostico y mantenimiento del sistema de noticias. Cargar cuando haya que diagnosticar errores, revisar logs o verificar el estado del pipeline.
---

# devops-comandos — Monitoreo y diagnóstico

> **Uso:** Cargar este skill cuando el usuario reporte errores, el pipeline falle o se necesite verificar el estado del sistema. Todos los comandos se ejecutan desde la raíz del repositorio y los datos operativos viven en `runtime/`.

## 📋 Comandos de diagnóstico

### 1. Revisar logs y salud de fuentes del scraper
```bash
tail -50 runtime/scraper.log
cat runtime/source_health.json
journalctl --user -u noticias-batch-enrich.service --no-pager -n 30
```

### 2. Verificar servicios y timers systemd
```bash
systemctl --user status noticias-batch-enrich.service
systemctl --user status noticias-batch-enrich.timer
systemctl --user list-timers --no-pager
```

### 3. Salud de la BD (`runtime/noticias.db`)
```bash
sqlite3 runtime/noticias.db "SELECT COUNT(*) as total FROM articles;"
sqlite3 runtime/noticias.db "SELECT source, COUNT(*) as cant FROM articles WHERE scraped_at >= datetime('now', '-24 hours') GROUP BY source ORDER BY cant DESC LIMIT 20;"
sqlite3 runtime/noticias.db "SELECT run_id, status, created_at, approved_at FROM hitl_runs ORDER BY created_at DESC LIMIT 5;"
```

### 4. Estado del scrape cycle y confianza por fuente
```bash
cat runtime/.scrape_counter.json
cat runtime/confidence_cache.json
```

### 5. Reportes rápidos y diagnóstico de descartes (`pasquin_data.py`)
```bash
.venv/bin/python pasquin_data.py --quality --quality-hours 72
.venv/bin/python pasquin_data.py --coverage --coverage-hours 72
.venv/bin/python pasquin_data.py --limit 20 --enrich --diagnose --dry-run
```
