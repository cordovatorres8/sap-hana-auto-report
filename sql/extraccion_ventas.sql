-- Detalle de ventas: cabecera (VBAK) + posiciones (VBAP) + cliente (KNA1)
-- + material (MARA), su texto (MAKT) y el texto del grupo de artículos (T023T).
-- {esquema} se reemplaza por el esquema de SAP HANA (o queda vacío en la demo).
-- Parámetros en orden: idioma (MAKT), idioma (T023T), mandante, tipo de pedido, fecha desde, fecha hasta.
SELECT
    k.VBELN  AS pedido,
    k.ERDAT  AS fecha,
    k.KUNNR  AS cliente,
    c.NAME1  AS nombre_cliente,
    c.ORT01  AS ciudad,
    p.POSNR  AS posicion,
    p.MATNR  AS material,
    t.MAKTX  AS descripcion_material,
    m.MATKL  AS grupo_articulos,
    g.WGBEZ  AS descripcion_grupo,
    p.KWMENG AS cantidad,
    p.NETWR  AS valor_neto,
    p.WAERK  AS moneda
FROM {esquema}VBAK k
JOIN {esquema}VBAP p  ON p.MANDT = k.MANDT AND p.VBELN = k.VBELN
JOIN {esquema}KNA1 c  ON c.MANDT = k.MANDT AND c.KUNNR = k.KUNNR
JOIN {esquema}MARA m  ON m.MANDT = p.MANDT AND m.MATNR = p.MATNR
LEFT JOIN {esquema}MAKT  t ON t.MANDT = m.MANDT AND t.MATNR = m.MATNR AND t.SPRAS = ?
LEFT JOIN {esquema}T023T g ON g.MANDT = m.MANDT AND g.MATKL = m.MATKL AND g.SPRAS = ?
WHERE k.MANDT = ?
  AND k.AUART = ?
  AND k.ERDAT BETWEEN ? AND ?
ORDER BY k.ERDAT, k.VBELN, p.POSNR
