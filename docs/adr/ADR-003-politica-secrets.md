# ADR-003: Política de Secrets

**Fecha:** 2026-07-09
**Contexto:** Históricamente los tokens de Telegram y otras credenciales se manejaron de forma inconsistente: a veces en `token.txt`, a veces en variables de entorno, a veces en archivos de configuración locales. Esto generó riesgos de seguridad (secrets en texto plano, archivos commiteados por error) y fallos operativos (token ausente al cambiar de entorno).

**Decisión:** Las credenciales solo se almacenan en variables de entorno o en archivos locales fuera del repositorio con permisos restringidos (`chmod 600`):

| Secreto | Fuente primaria | Fallback | Ubicación |
|---------|----------------|----------|-----------|
| `TELEGRAM_TOKEN` | Variable de entorno | Archivo local fuera del repo (`chmod 600`, vía `publish.py::load_token()`) | Nunca en el repo |
| `TELEGRAM_CHAT_ID` | Variable de entorno | `runtime/publisher/chat_id.txt` (gitignored) | Nunca en el repo |
| `LINKEDIN_USER` | Variable de entorno | Ninguno | Nunca en el repo |
| `LINKEDIN_PASS` | Variable de entorno | Ninguno | Nunca en el repo |

**Reglas:**
1. Ningún archivo de secrets se commitea al repo.
2. `.gitignore` incluye `token.txt`, `chat_id.txt`, `admin_chat_id.txt`, `*.token`, `*.secret`, `.env`, `.linkedin_auth/` y `runtime/`.
3. Los archivos de configuración de agentes no almacenan tokens ni credenciales.
4. Los tokens se leen desde variables de entorno en `publish.py::load_token()` y `load_chat_id()` con fallback opcional a archivo local no versionado.

**Consecuencias:**
- No hay tokens en texto plano dentro del repositorio.
- En producción/desarrollo se recomienda inyectar `TELEGRAM_TOKEN` y `TELEGRAM_CHAT_ID` por entorno (shell o unidad systemd).

**Estado:** Implementado. Archivo `token.txt` eliminado del repo.
