# ADRs de arquitectura e integración

Un ADR registra contexto, alternativas, decisión y consecuencias. Complementan
los [ADRs del procesamiento](../../../docs/adr/); no los sustituyen ni cambian su
numeración. El prefijo `F` identifica decisiones de integración y visualización.

- [F001: módulos y adaptación al frontend](F001-modulos-y-adaptador.md).
- [F002: persistencia e intercambio local](F002-persistencia-local.md).
- [F003: ejecución local y evolución a cloud](F003-ejecucion-y-cloud.md).
- [F004: paquete reproducible de entrada](F004-paquete-reproducible-de-entrada.md).
- [F005: contenedores y despliegue privado](F005-contenedores-y-despliegue-privado.md).
- [F006: observabilidad y respaldo local](F006-observabilidad-y-respaldo-local.md).
- [F007: predictor reproducible, publicación y monitoreo](F007-predictor-reproducible-y-publicacion.md).

Los apartados de evolución conservan los contextos originales y explican los
cambios implementados para E3. El [índice de decisiones y pruebas](../../../docs/entrega3/decisiones.md)
reúne estos ADRs con los del dominio. F007 documenta el modelo efectivamente
publicado por Joaquín; no introduce otro algoritmo ni modifica sus cálculos.
