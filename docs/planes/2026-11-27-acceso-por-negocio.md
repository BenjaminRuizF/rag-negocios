# Acceso por negocio: clave por workspace y clave de administrador

- **Fecha de aprobación:** 2026-11-27
- **Rama:** `feature/acceso-por-negocio` (desde `master` `7e8bd25`). Se
  fusiona a `master` solo con la confirmación del usuario; si no se
  termina, `master` conserva la versión evaluada intacta.
- **Commit:** `a9c75e7` — Acceso por negocio: clave por workspace y clave de administrador

## Contexto

El frontend mostraba todos los negocios juntos: un selector permitía
saltar de uno a otro y el panel de administración (crear negocios,
subir y borrar documentos) estaba en la misma pantalla que el chat, sin
autenticación. Para un TFM que quiere demostrar aislamiento entre
negocios, eso transmite lo contrario. Una separación real exige que la
imponga el backend: un login solo de frontend sería decorado.

SDD 13: "para el MVP, una clave de API por espacio puede servir como
mecanismo sencillo, siempre que se valide en el backend. No equivale a un
sistema completo de usuarios y roles" (que SDD 3.2 deja fuera). Este
bloque implementa exactamente eso.

## Diseño

**Dos papeles.**
- **Clave del negocio** (la empresa): acceso solo a su workspace —
  preguntar y gestionar sus documentos.
- **Clave de administrador** (la plataforma): crear negocios.
  `ADMIN_API_KEY` en `.env` (fuera del repositorio). Si no está
  configurada, la administración queda deshabilitada.

**Backend.**

| Endpoint | Acceso |
|---|---|
| `GET /health`, `GET /workspaces` | Públicos (la pantalla de entrada necesita la lista de negocios: id y nombre) |
| `POST /workspaces` | Administrador; devuelve la clave del negocio nuevo una sola vez |
| `GET /workspaces/{id}/config`, `GET/POST/DELETE /workspaces/{id}/documents`, `POST /workspaces/{id}/chat` | Clave de ese negocio |

- Dependencia de FastAPI que valida en cada petición
  `Authorization: Bearer <clave>` contra el workspace de la ruta. Primero
  se comprueba que el workspace existe (404, como hasta ahora: la lista
  ya es pública); después la clave. Una clave válida de otro negocio se
  rechaza igual que una inválida (401 genérico): el identificador del
  cliente nunca es autorización.
- Claves aleatorias de 256 bits (`secrets.token_urlsafe`). En SQLite
  (`backend/data/`, fuera del repositorio) solo se guarda su SHA-256 (las
  claves son aleatorias y de alta entropía, así que no hace falta un hash
  lento); comparación en tiempo constante.
- `backend/scripts/claves.py --workspace <id>` / `--all`: genera o
  regenera la clave de negocios existentes y la muestra una vez en la
  terminal (invalida la anterior). Lo ejecuta el usuario: las claves no
  deben pasar por el chat del asistente.
- `run_eval.py` e `ingest.py` llaman al pipeline directamente, no a la
  API: la evaluación y los resultados de `test` no se ven afectados.

**Frontend.**
- Pantalla de entrada: elegir negocio e introducir su clave; se
  comprueba contra el backend y se guarda solo en la sesión del
  navegador.
- Vista del negocio: nombre del negocio, chat, "Mis documentos" y botón
  Salir; sin selector.
- Vista "Administración" aparte, con la clave de administrador: crear un
  negocio y ver su clave una sola vez.

## Límites declarados

- Clave compartida por negocio, sin usuarios ni roles (SDD 13).
- Sobre HTTP en local no protege frente a quien observe la red:
  protección de prototipo.
- La lista de negocios (id y nombre) es pública.

## Verificación

Tests (sin clave, clave errónea y clave de otro negocio → 401; el
administrador crea negocios y la clave de un negocio no; la clave nunca
se guarda en claro; script de claves); suite completa;
`revisor-aislamiento`; prueba en el navegador; documentación
(`.env.example`, `docs/despliegue-local.md`, README).

## Resultado

- Suite: 199 tests en verde (19 nuevos: control de acceso real sin
  sustituciones en `tests/api/test_auth.py`, script de claves y un test
  estructural que recorre todas las rutas y falla si alguna de un
  workspace no lleva el control de acceso). Los tests de comportamiento
  de la API sustituyen el control de acceso mediante `tests/api/conftest.py`.
- Contra el backend real: sin clave → 401; clave del gimnasio → 200;
  clave del gimnasio contra la academia → 401.
- Navegador: la pantalla de entrada rechaza una clave incorrecta ("Clave
  incorrecta para este negocio"). La entrada con la clave correcta no la
  pudo probar el asistente: el entorno le impidió leer la clave de prueba
  (correcto: las claves no deben pasar por el chat). Queda para el
  usuario.
- Build y lint del frontend sin errores.

## Revisión (`revisor-aislamiento`)

Sin hallazgos críticos ni altos: ninguna ruta de workspace sin
protección, ninguna clave de un negocio da acceso a otro, comparación en
tiempo constante, claves nunca en claro fuera de su creación, el
`conftest.py` no enmascara el control real. Aplicado:

- Test estructural de rutas (antes la lista de rutas protegidas del test
  era manual). Detalle: esta versión de FastAPI anida los routers
  incluidos (`_IncludedRouter`), así que el test los aplana.
- `require_workspace_access` comprueba solo que existe la carpeta del
  workspace, sin cargar ni validar su YAML antes de autenticar (un
  `config.yaml` roto daba 500 a una petición sin autenticar).

Sin cambios: el 403 de administración no configurada nombra la variable
`ADMIN_API_KEY` (no su valor); la clave viaja en claro sobre HTTP en
local (límite declarado).

### Archivos críticos
- `backend/app/services/access_keys.py`, `backend/app/api/auth.py`
- `backend/app/api/{chat,config,documents,workspaces}.py`, `backend/app/main.py`
- `backend/app/services/db.py`, `backend/app/core/config.py`
- `backend/scripts/claves.py`
- `frontend/src/` (entrada, vista del negocio, administración)
