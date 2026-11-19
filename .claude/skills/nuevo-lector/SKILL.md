---
name: nuevo-lector
description: Usar al crear o modificar un lector de documentos (PDF, DOCX, TXT, Markdown) en backend/app/loaders.
---

1. Implementa la interfaz load(file) -> pages de core/interfaces.
2. Cada página o apartado devuelve texto y metadatos: fichero, página
   (PDF) o encabezado (DOCX y Markdown) cuando existan.
3. Si no se puede extraer texto, lanza un error explícito; nunca devuelvas
   una lista vacía en silencio.
4. Registra el lector por extensión en core/registry.py.
5. Añade un fichero de ejemplo pequeño en backend/tests/fixtures/ y un test
   que compruebe texto y metadatos.
