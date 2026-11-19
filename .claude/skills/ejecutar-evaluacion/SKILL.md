---
name: ejecutar-evaluacion
description: Usar al ejecutar, reanudar o modificar la evaluación en eval/.
---

1. Comprueba qué conjunto se usa: dev para ajustar parámetros, test solo
   para la medición final. Nunca ajustes parámetros mirando resultados de
   test.
2. Lanza eval/run_eval.py por lotes; si se interrumpe por límites de uso,
   reanuda desde el último resultado guardado.
3. Cada ejecución guarda en eval/results/<fecha>_<hash-config>/: la
   configuración completa, el proveedor y modelo, las respuestas, las
   fuentes y las métricas.
4. Usa la caché de respuestas en desarrollo; desactívala en la medición
   final y anótalo.
5. Resume las métricas en una tabla y no saques conclusiones
   estadísticas que el tamaño de muestra no permita.
