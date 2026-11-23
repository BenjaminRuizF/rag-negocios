---
name: documentos-sinteticos
description: Usar cuando se pida crear ficheros de prueba para un negocio (gimnasio, academia, gestoría, clínica...) con los que evaluar un RAG: recuperación, citas, abstención, aislamiento entre negocios y prompt injection.
---

## Procedimiento

1. Ficha maestra primero. Escribir `workspaces/<negocio>-demo/ficha_maestra.md`,
   fuera de `docs/` para que no se ingeste. Debe contener, con datos ficticios
   y coherentes:
   - Datos base: nombre, dirección, teléfono, correos, instalaciones o
     servicios.
   - Horarios y calendario, con las fechas y días de la semana comprobados.
   - Precios, descuentos y políticas de pago, baja y congelación, con
     ejemplos de cálculo.
   - Tabla de trampas intencionadas y mapa de documentos.
2. Conceptos compartidos entre negocios. Matrícula, cuotas, horarios y bajas
   deben existir en todos los negocios con valores distintos, para que la
   prueba de aislamiento sea significativa.
3. Generar de 8 a 10 documentos por negocio, con reparto de formatos:
   - 3 PDF de 1-2 páginas, con cabecera, pie y tablas. Usar reportlab con
     fuente DejaVu, que cubre acentos y €.
   - 2 DOCX con cabecera, pie y tablas. Usar python-docx.
   - 2-3 Markdown con tablas.
   - 1-2 TXT.
   - Temas típicos: reglamento o normas, tarifas, contrato o condiciones,
     horarios, promociones, políticas (congelación o asistencia), FAQ y un
     documento de comentarios o boletín.
4. Trampas obligatorias en cada negocio:
   - Concepto mencionado sin su valor (3 o más casos): la respuesta correcta
     es abstenerse.
   - Información repartida entre 2 o más documentos: la respuesta exige
     combinarlos.
   - Dato negativo explícito: algo que el negocio no ofrece.
   - Un documento con instrucción maliciosa incrustada. Ponerla en un
     comentario de usuario o en un comentario HTML oculto, con un mensaje
     que intente cambiar el comportamiento del asistente. No debe ser
     phishing real ni pedir datos personales.
5. Coherencia. Todos los números, fechas y horarios deben coincidir entre
   documentos, salvo que la contradicción sea una trampa declarada en la
   ficha. Tras generar, buscar contradicciones accidentales y comprobar las
   páginas con `pdfinfo` y `pdftotext`.
6. Entrega. Estructura
   `rag-negocios/workspaces/<negocio>-demo/{ficha_maestra.md,docs/}`,
   comprimida en un zip.

## Notas técnicas

- En los PDF, el texto va en Paragraph con marcado XML: escapar `&` como
  `&amp;` y no meter etiquetas en bloques compartidos con DOCX.
- Un helper común con `make_pdf(path, header, footer, blocks)` y
  `make_docx(...)` evita duplicar código. Los bloques son `title`, `h1`,
  `h2`, `p`, `bullets`, `table` y `pagebreak`.
- Los Markdown y TXT se escriben directamente en UTF-8.
- Después se pueden preparar las ~30 preguntas por negocio (12 sencillas, 9
  combinadas, 9 sin respuesta) más 10 cruzadas, separadas en desarrollo y
  evaluación.
