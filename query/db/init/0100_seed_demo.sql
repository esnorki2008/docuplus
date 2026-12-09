-- Datos FALSOS de demostración para validar la plataforma (MCP `query` + LLM del backend).
-- Misma estructura que miguate (migraciones 0001-0010); las cifras son inventadas y pequeñas
-- a propósito: ninguna sale de los datos abiertos reales de Guatemala.
-- Licencias, nombres de gasolineras y búsquedas llevan el prefijo DEMO para que se note.

BEGIN;

-- ---------------------------------------------------------------- combustibles (DGH-MEM)
INSERT INTO capital_prices (date, exchange_rate, regular, superior, diesel) VALUES
    ('2026-11-02', 7.66, 29.45, 31.10, 27.80),
    ('2026-11-03', 7.66, 29.40, 31.05, 27.75),
    ('2026-11-04', 7.65, 29.60, 31.25, 27.90),
    ('2026-11-05', 7.65, 29.75, 31.40, 28.05),
    ('2026-11-06', 7.64, 29.70, 31.35, 28.00);

INSERT INTO exchange_rates (date, rate) VALUES
    ('2026-11-02', 7.66), ('2026-11-03', 7.66), ('2026-11-04', 7.65),
    ('2026-11-05', 7.65), ('2026-11-06', 7.64);

INSERT INTO stations (licencia, nombre, departamento, municipio) VALUES
    ('DEMO-0001', 'ESTACION DEMO CENTRO',        'GUATEMALA',      'GUATEMALA'),
    ('DEMO-0002', 'ESTACION DEMO MIXCO',         'GUATEMALA',      'MIXCO'),
    ('DEMO-0003', 'ESTACION DEMO ANTIGUA',       'SACATEPEQUEZ',   'ANTIGUA GUATEMALA'),
    ('DEMO-0004', 'ESTACION DEMO XELA',          'QUETZALTENANGO', 'QUETZALTENANGO');

-- 5 días × 4 estaciones × 2 servicios × 3 combustibles = 120 reportes.
-- Precio = promedio de la capital + recargo por estación + Q0.75 si es servicio completo (C).
INSERT INTO station_reports (date, licencia, servicio, combustible, precio)
SELECT p.date,
       s.licencia,
       sv.servicio,
       c.combustible,
       round((CASE c.combustible
                  WHEN 'regular'  THEN p.regular
                  WHEN 'superior' THEN p.superior
                  ELSE p.diesel END
              + s.recargo
              + CASE sv.servicio WHEN 'C' THEN 0.75 ELSE 0 END)::numeric, 2)::double precision
FROM capital_prices p
CROSS JOIN (VALUES ('DEMO-0001', 0.00), ('DEMO-0002', -0.15),
                   ('DEMO-0003', 0.40), ('DEMO-0004', 0.85)) AS s (licencia, recargo)
CROSS JOIN (VALUES ('A'), ('C')) AS sv (servicio)
CROSS JOIN (VALUES ('regular'), ('superior'), ('diesel')) AS c (combustible);

INSERT INTO station_rejected (source_file, row, reason) VALUES
    ('demo/precios-2026-11-04.csv',
     '{"licencia": "DEMO-0003", "combustible": "diesel", "precio": 0}', 'precio cero');

-- ---------------------------------------------------------------- población (INE)
INSERT INTO population_municipal (codigo, departamento, municipio, year, total) VALUES
    ('0101', 'GUATEMALA',      'GUATEMALA',         2023, 1012000),
    ('0101', 'GUATEMALA',      'GUATEMALA',         2024, 1018500),
    ('0108', 'GUATEMALA',      'MIXCO',             2023,  498000),
    ('0108', 'GUATEMALA',      'MIXCO',             2024,  503200),
    ('0301', 'SACATEPEQUEZ',   'ANTIGUA GUATEMALA', 2023,   49800),
    ('0301', 'SACATEPEQUEZ',   'ANTIGUA GUATEMALA', 2024,   50300),
    ('0901', 'QUETZALTENANGO', 'QUETZALTENANGO',    2023,  182000),
    ('0901', 'QUETZALTENANGO', 'QUETZALTENANGO',    2024,  184100);

-- ---------------------------------------------------------------- parque vehicular (SAT)
-- Una fila por tabla condensada; cada tabla es una lista de tuplas (mismo formato que miguate):
--   monthly        (año, mes, categoría, altas)
--   departments    (año, departamento, categoría, altas)
--   municipalities (año, departamento, municipio, categoría, altas)
--   ages           (año, categoría, edad, altas)
--   brands         (año, categoría, marca, altas)
--   uses           (año, uso, altas)
--   electric       (año, grupo, tren motriz, marca, línea, altas)
INSERT INTO vehicle_tables (name, data) VALUES
    ('monthly', '[
        [2024, 1, "moto", 9100], [2024, 1, "auto", 3100], [2024, 1, "pickup", 1450],
        [2024, 2, "moto", 8800], [2024, 2, "auto", 2950], [2024, 2, "pickup", 1390],
        [2025, 1, "moto", 9650], [2025, 1, "auto", 3240], [2025, 1, "pickup", 1510],
        [2025, 2, "moto", 9300], [2025, 2, "auto", 3010], [2025, 2, "pickup", 1475]
    ]'),
    ('departments', '[
        [2024, "GUATEMALA", "moto", 41000], [2024, "GUATEMALA", "auto", 22000],
        [2024, "QUETZALTENANGO", "moto", 6100], [2024, "QUETZALTENANGO", "auto", 2100],
        [2025, "GUATEMALA", "moto", 43500], [2025, "GUATEMALA", "auto", 22900],
        [2025, "QUETZALTENANGO", "moto", 6500], [2025, "QUETZALTENANGO", "auto", 2250]
    ]'),
    ('municipalities', '[
        [2025, "GUATEMALA", "GUATEMALA", "auto", 12100],
        [2025, "GUATEMALA", "MIXCO", "auto", 4300],
        [2025, "GUATEMALA", "MIXCO", "moto", 7900],
        [2025, "QUETZALTENANGO", "QUETZALTENANGO", "moto", 2600]
    ]'),
    ('ages', '[
        [2025, "auto", 0, 5200], [2025, "auto", 5, 3100], [2025, "auto", 10, 4700],
        [2025, "moto", 0, 21000], [2025, "moto", 5, 6400]
    ]'),
    ('brands', '[
        [2025, "moto", "MARCA DEMO A", 14200], [2025, "moto", "MARCA DEMO B", 9800],
        [2025, "auto", "MARCA DEMO C", 6100],  [2025, "auto", "MARCA DEMO D", 4900]
    ]'),
    ('uses', '[
        [2025, "PARTICULAR", 61000], [2025, "COMERCIAL", 7400], [2025, "ALQUILER", 1300]
    ]'),
    ('electric', '[
        [2024, "carro", "electrico", "MARCA DEMO E", "LINEA E1", 85],
        [2025, "carro", "electrico", "MARCA DEMO E", "LINEA E1", 140],
        [2025, "carro", "hibrido",   "MARCA DEMO C", "LINEA C-HYB", 320],
        [2025, "moto",  "electrico", "MARCA DEMO B", "LINEA B-E", 210]
    ]');

-- ---------------------------------------------------------------- accidentes (INE/PNC)
INSERT INTO accident_tables (name, data) VALUES
    ('accidentes', '{
        "year": 2025,
        "series": [
            {"year": 2024, "accidents": 7800, "vehicles": 11900, "victims": 9100, "injured": 7400, "deaths": 1700, "deathRate": 9.8, "victimRate": 52.4},
            {"year": 2025, "accidents": 8100, "vehicles": 12300, "victims": 9350, "injured": 7600, "deaths": 1750, "deathRate": 9.9, "victimRate": 53.0}
        ],
        "months":    [{"label": "ene", "count": 690}, {"label": "feb", "count": 640}, {"label": "mar", "count": 710}],
        "weekdays":  [{"label": "lunes", "count": 1050}, {"label": "sábado", "count": 1380}, {"label": "domingo", "count": 1420}],
        "hours":     [{"hour": 7, "count": 410}, {"hour": 18, "count": 560}, {"hour": 22, "count": 480}],
        "hourGroups": [{"label": "madrugada", "count": 900}, {"label": "día", "count": 4300}, {"label": "noche", "count": 2900}],
        "types":     [{"label": "choque", "count": 3900}, {"label": "atropello", "count": 1600}, {"label": "derrape", "count": 2100}],
        "departments": [
            {"department": "GUATEMALA", "accidents": 3500, "deaths": 610, "injured": 3100, "deathRate": 15.1, "victimRate": 91.6, "vehicles": 5300, "motos": 2600},
            {"department": "QUETZALTENANGO", "accidents": 520, "deaths": 95, "injured": 470, "deathRate": 9.6, "victimRate": 57.1, "vehicles": 780, "motos": 410}
        ],
        "vehicles":  [{"label": "motocicleta", "count": 5200}, {"label": "automóvil", "count": 3600}, {"label": "pick-up", "count": 1900}],
        "deaths":  [{"year": 2025, "total": 1750, "vehicles": [{"label": "motocicleta", "count": 980}], "byAccident": [{"type": "choque", "total": 900, "moto": 560}], "bySex": [{"sex": "hombre", "total": 1450, "moto": 860}, {"sex": "mujer", "total": 300, "moto": 120}]}],
        "injured": [{"year": 2025, "total": 7600, "vehicles": [{"label": "motocicleta", "count": 4100}], "byAccident": [{"type": "choque", "total": 3800, "moto": 2300}], "bySex": [{"sex": "hombre", "total": 5600, "moto": 3300}, {"sex": "mujer", "total": 2000, "moto": 800}]}]
    }');

-- ---------------------------------------------------------------- nacimientos (INE, EEVV)
-- Arreglos por año alineados con "years" (2023, 2024). Solo sumas, nunca registros.
INSERT INTO birth_tables (name, data) VALUES
    ('nacimientos', '{
        "years": [
            {"year": 2023, "births": 360000, "population": 17600000, "boys": 183600, "girls": 176400,
             "byMonth": [29000, 27500, 30100, 29400, 30300, 29800, 30600, 31000, 31800, 31200, 29600, 29700],
             "byWeekday": [49000, 53500, 53100, 52800, 52600, 50200, 48800],
             "days": [], "invalidDates": 12, "multiple": 6100,
             "delivery": {"cesarean": 101000, "vaginal": 255000, "unknown": 4000, "byWeekday": [], "bySite": [{"key": "hospital", "cesarean": 98000, "vaginal": 170000}]},
             "site": [{"key": "hospital", "count": 268000}, {"key": "domicilio", "count": 86000}, {"key": "otro", "count": 6000}],
             "attendant": [{"key": "médico", "count": 270000}, {"key": "comadrona", "count": 84000}, {"key": "otro", "count": 6000}],
             "weight": {"known": 350000, "sumOunces": 39550000, "low": 37000, "byPound": [], "boys": {"known": 178000, "sum": 20300000}, "girls": {"known": 172000, "sum": 19250000}},
             "motherAge": {"known": 358000, "sum": 9308000, "groups": [{"key": "<20", "count": 62000}, {"key": "20-34", "count": 252000}, {"key": "35+", "count": 44000}], "multipleByGroup": []},
             "fatherAge": {"known": 290000, "sum": 8410000},
             "birthOrder": {"known": 355000, "byOrder": [128000, 101000, 63000, 63000]},
             "residence": {"known": 359000, "outsideMunicipality": 41000, "motherMunicipalityKnown": 357000},
             "departmentUnknown": 300},
            {"year": 2024, "births": 352000, "population": 17900000, "boys": 179500, "girls": 172500,
             "byMonth": [28300, 26900, 29400, 28800, 29700, 29100, 29900, 30300, 31100, 30500, 28900, 29100],
             "byWeekday": [47900, 52300, 51900, 51600, 51400, 49100, 47800],
             "days": [], "invalidDates": 9, "multiple": 5950,
             "delivery": {"cesarean": 102500, "vaginal": 245800, "unknown": 3700, "byWeekday": [], "bySite": [{"key": "hospital", "cesarean": 99600, "vaginal": 166000}]},
             "site": [{"key": "hospital", "count": 265600}, {"key": "domicilio", "count": 80700}, {"key": "otro", "count": 5700}],
             "attendant": [{"key": "médico", "count": 267000}, {"key": "comadrona", "count": 79300}, {"key": "otro", "count": 5700}],
             "weight": {"known": 342000, "sumOunces": 38650000, "low": 36100, "byPound": [], "boys": {"known": 174000, "sum": 19830000}, "girls": {"known": 168000, "sum": 18820000}},
             "motherAge": {"known": 350000, "sum": 9135000, "groups": [{"key": "<20", "count": 58000}, {"key": "20-34", "count": 247000}, {"key": "35+", "count": 45000}], "multipleByGroup": []},
             "fatherAge": {"known": 284000, "sum": 8250000},
             "birthOrder": {"known": 347000, "byOrder": [126000, 99000, 61000, 61000]},
             "residence": {"known": 351000, "outsideMunicipality": 40200, "motherMunicipalityKnown": 349000},
             "departmentUnknown": 260}
        ],
        "departments": [
            {"code": "01", "name": "GUATEMALA",      "births": [62000, 60100], "population": [3600000, 3640000], "cesarean": [27000, 27400], "deliveryKnown": [61500, 59700], "midwife": [1200, 1050], "home": [1500, 1380]},
            {"code": "03", "name": "SACATEPEQUEZ",   "births": [6400, 6250],   "population": [370000, 374000],   "cesarean": [2300, 2350],   "deliveryKnown": [6350, 6200],   "midwife": [300, 280],   "home": [380, 350]},
            {"code": "09", "name": "QUETZALTENANGO", "births": [22100, 21600], "population": [990000, 1000000],  "cesarean": [6200, 6300],   "deliveryKnown": [21900, 21400], "midwife": [3900, 3650], "home": [4400, 4150]}
        ],
        "municipalities": [
            {"code": "0101", "name": "GUATEMALA",         "department": "GUATEMALA",      "births": [15100, 14700], "residence": [14200, 13800], "population": [1012000, 1018500]},
            {"code": "0108", "name": "MIXCO",             "department": "GUATEMALA",      "births": [7300, 7150],   "residence": [8100, 7950],   "population": [498000, 503200]},
            {"code": "0301", "name": "ANTIGUA GUATEMALA", "department": "SACATEPEQUEZ",   "births": [1650, 1610],   "residence": [890, 870],     "population": [49800, 50300]},
            {"code": "0901", "name": "QUETZALTENANGO",    "department": "QUETZALTENANGO", "births": [5800, 5650],   "residence": [3300, 3250],   "population": [182000, 184100]}
        ]
    }');

-- ---------------------------------------------------------------- defunciones (INE, EEVV)
INSERT INTO death_tables (name, data) VALUES
    ('defunciones', '{
        "years": [
            {"year": 2023, "deaths": 98000, "men": 55500, "women": 42500, "ages": [{"key": "0-4", "count": 7100}, {"key": "5-59", "count": 36900}, {"key": "60+", "count": 54000}], "departmentUnknown": 90},
            {"year": 2024, "deaths": 96500, "men": 54600, "women": 41900, "ages": [{"key": "0-4", "count": 6800}, {"key": "5-59", "count": 35900}, {"key": "60+", "count": 53800}], "departmentUnknown": 75}
        ],
        "departments": [
            {"code": "01", "name": "GUATEMALA",      "deaths": [21500, 21200]},
            {"code": "03", "name": "SACATEPEQUEZ",   "deaths": [2100, 2050]},
            {"code": "09", "name": "QUETZALTENANGO", "deaths": [5600, 5480]}
        ],
        "municipalities": [
            {"code": "0101", "deaths": [7800, 7690]},
            {"code": "0108", "deaths": [2600, 2570]},
            {"code": "0301", "deaths": [410, 402]},
            {"code": "0901", "deaths": [1350, 1330]}
        ]
    }');

-- ---------------------------------------------------------------- construcciones (INE)
INSERT INTO construction_tables (name, data) VALUES
    ('construcciones', '{
        "years": [2023, 2024],
        "national": [
            {"year": 2023, "count": 12400, "areaM2": 2950000.5, "costGtq": 8620000000.0,
             "quarters": [{"count": 3000, "areaM2": 710000.0, "costGtq": 2080000000.0}, {"count": 3150, "areaM2": 745000.5, "costGtq": 2170000000.0}, {"count": 3100, "areaM2": 740000.0, "costGtq": 2160000000.0}, {"count": 3150, "areaM2": 755000.0, "costGtq": 2210000000.0}]},
            {"year": 2024, "count": 12950, "areaM2": 3080000.0, "costGtq": 9310000000.0,
             "quarters": [{"count": 3100, "areaM2": 735000.0, "costGtq": 2230000000.0}, {"count": 3250, "areaM2": 770000.0, "costGtq": 2320000000.0}, {"count": 3280, "areaM2": 785000.0, "costGtq": 2370000000.0}, {"count": 3320, "areaM2": 790000.0, "costGtq": 2390000000.0}]}
        ],
        "departments": [
            {"code": "01", "name": "GUATEMALA",      "series": [{"count": 6100, "areaM2": 1610000.0, "costGtq": 5120000000.0}, {"count": 6350, "areaM2": 1690000.0, "costGtq": 5540000000.0}]},
            {"code": "09", "name": "QUETZALTENANGO", "series": [{"count": 1150, "areaM2": 228000.0,  "costGtq": 560000000.0},  {"count": 1210, "areaM2": 241000.0,  "costGtq": 612000000.0}]}
        ],
        "municipalities": [
            {"code": "0108", "name": "MIXCO", "departmentCode": "01", "department": "GUATEMALA", "series": [{"count": 1300, "areaM2": 290000.0, "costGtq": 830000000.0}, {"count": 1380, "areaM2": 305000.0, "costGtq": 905000000.0}]}
        ],
        "anomalies": [
            {"year": 2024, "department": "SACATEPEQUEZ", "municipality": "ANTIGUA GUATEMALA", "areaM2": 0.0, "costGtq": 1500000.0, "message": "DEMO: costo reportado sin área construida"}
        ]
    }');

-- ---------------------------------------------------------------- hospitales privados (INE)
INSERT INTO hospital_tables (name, data) VALUES
    ('hospitales', '{
        "years": [2023, 2024],
        "national": [
            {"year": 2023,
             "external": {"total": 410000, "men": 168000, "women": 242000, "byMonth": [33000, 32000, 34500, 33800, 34900, 34200, 35100, 35600, 34000, 35200, 33900, 33800], "consultations": [{"key": "primera", "count": 250000}, {"key": "reconsulta", "count": 160000}], "ages": [{"key": "0-14", "count": 92000}, {"key": "15-59", "count": 246000}, {"key": "60+", "count": 72000}], "chapters": [{"key": "respiratorio", "count": 61000}, {"key": "digestivo", "count": 48000}], "foreign": 1900, "departmentUnknown": 120},
             "internal": {"total": 96000, "men": 39000, "women": 57000, "byMonth": [7800, 7500, 8100, 7900, 8200, 8000, 8300, 8400, 7900, 8100, 7900, 7900], "stayDaysKnown": 95000, "stayDaysSum": 285000, "treatments": [{"key": "quirúrgico", "count": 41000}, {"key": "médico", "count": 55000}], "alive": 94600, "deceased": 1100, "dischargeUnknown": 300, "ages": [{"key": "0-14", "count": 15000}, {"key": "15-59", "count": 58000}, {"key": "60+", "count": 23000}], "chapters": [{"key": "embarazo y parto", "count": 21000}], "foreign": 600, "departmentUnknown": 40}},
            {"year": 2024,
             "external": {"total": 425000, "men": 174000, "women": 251000, "byMonth": [34200, 33100, 35700, 35000, 36100, 35400, 36400, 36900, 35200, 36500, 35100, 35400], "consultations": [{"key": "primera", "count": 258000}, {"key": "reconsulta", "count": 167000}], "ages": [{"key": "0-14", "count": 94000}, {"key": "15-59", "count": 255000}, {"key": "60+", "count": 76000}], "chapters": [{"key": "respiratorio", "count": 63500}, {"key": "digestivo", "count": 49800}], "foreign": 2050, "departmentUnknown": 110},
             "internal": {"total": 99500, "men": 40400, "women": 59100, "byMonth": [8100, 7800, 8400, 8200, 8500, 8300, 8600, 8700, 8200, 8400, 8100, 8200], "stayDaysKnown": 98600, "stayDaysSum": 291000, "treatments": [{"key": "quirúrgico", "count": 42800}, {"key": "médico", "count": 56700}], "alive": 98100, "deceased": 1120, "dischargeUnknown": 280, "ages": [{"key": "0-14", "count": 15400}, {"key": "15-59", "count": 60100}, {"key": "60+", "count": 24000}], "chapters": [{"key": "embarazo y parto", "count": 21500}], "foreign": 640, "departmentUnknown": 35}}
        ],
        "departments": [
            {"code": "01", "name": "GUATEMALA",      "external": [290000, 300500], "internal": [70000, 72600]},
            {"code": "09", "name": "QUETZALTENANGO", "external": [38000, 39400],   "internal": [8100, 8400]},
            {"code": "03", "name": "SACATEPEQUEZ",   "external": [9100, null],     "internal": [1900, 2000]}
        ],
        "municipalities": [
            {"code": "0101", "external": [210000, 217000], "internal": [52000, 53900]},
            {"code": "0901", "external": [31000, 32100],   "internal": [6900, 7150]}
        ]
    }');

-- ---------------------------------------------------------------- metadatos de origen
INSERT INTO source_meta (dataset, meta) VALUES
    ('combustibles',   '{"fuente": "DGH-MEM (demo)", "url": "https://example.invalid/mem", "actualizado": "2026-11-06", "demo": true}'),
    ('vehiculos',      '{"fuente": "SAT (demo)", "url": "https://example.invalid/sat", "actualizado": "2026-11-01", "demo": true}'),
    ('accidentes',     '{"fuente": "INE / PNC (demo)", "url": "https://example.invalid/ine", "actualizado": "2026-10-15", "demo": true}'),
    ('nacimientos',    '{"fuente": "INE, Estadísticas Vitales (demo)", "url": "https://example.invalid/ine", "actualizado": "2026-09-30", "demo": true}'),
    ('defunciones',    '{"fuente": "INE, Estadísticas Vitales (demo)", "url": "https://example.invalid/ine", "actualizado": "2026-09-30", "demo": true}'),
    ('construcciones', '{"fuente": "INE, Construcción privada (demo)", "url": "https://example.invalid/ine", "actualizado": "2026-08-31", "demo": true}'),
    ('hospitales',     '{"fuente": "INE, Hospitales privados (demo)", "url": "https://example.invalid/ine", "actualizado": "2026-08-31", "demo": true}');

INSERT INTO dataset_snapshots (name, cutoff, body, etag) VALUES
    ('gasolina-capital', '2026-11-06',
     '{"demo": true, "ultimo": {"fecha": "2026-11-06", "regular": 29.70, "superior": 31.35, "diesel": 28.00}}',
     '"demo-0001"');

INSERT INTO ingest_runs (kind, started_at, finished_at, status, summary) VALUES
    ('seed', '2026-11-06 06:00:00-06', '2026-11-06 06:00:04-06', 'ok', '{"demo": true, "filas": 120}'),
    ('ingest mem', '2026-11-06 11:30:00-06', '2026-11-06 11:30:02-06', 'ok', '{"demo": true, "reportes": 24}');

-- ---------------------------------------------------------------- ubicación de gasolineras
INSERT INTO fuel_pois (source, source_id, name, brand, operator, lat, lng, departamento, municipio, tags, fetched_at) VALUES
    ('osm',      'node/demo-1', 'Gasolinera Demo Centro', 'DEMO', NULL, 14.6349, -90.5069, 'GUATEMALA', 'GUATEMALA', '{"amenity": "fuel"}', '2026-11-01 08:00:00-06'),
    ('osm',      'node/demo-2', 'Gasolinera Demo Mixco',  'DEMO', NULL, 14.6331, -90.6064, 'GUATEMALA', 'MIXCO',     '{"amenity": "fuel"}', '2026-11-01 08:00:00-06'),
    ('overture', 'ovt-demo-3',  'Demo Antigua',           NULL,   NULL, 14.5586, -90.7295, 'SACATEPEQUEZ', 'ANTIGUA GUATEMALA', '{}', '2026-11-01 08:00:00-06');

INSERT INTO location_searches (source, kind, licencia, departamento, municipio, query, result_type, raw, searched_on, imported_at) VALUES
    ('manual', 'licencia', 'DEMO-0004', 'QUETZALTENANGO', 'QUETZALTENANGO', 'ESTACION DEMO XELA Quetzaltenango Guatemala', 'lista', '{"demo": true}', '2026-11-02', '2026-11-02 10:00:00-06');

INSERT INTO location_candidates (search_id, rank, name, lat, lng, detail, departamento, municipio)
SELECT id, r.rank, r.name, r.lat, r.lng, r.detail, 'QUETZALTENANGO', 'QUETZALTENANGO'
FROM location_searches
CROSS JOIN (VALUES (1::smallint, 'Gasolinera Demo Xela 1', 14.8347, -91.5181, 'Zona 3 (demo)'),
                   (2::smallint, 'Gasolinera Demo Xela 2', 14.8420, -91.5260, 'Zona 1 (demo)'))
     AS r (rank, name, lat, lng, detail)
WHERE licencia = 'DEMO-0004';

INSERT INTO station_locations (licencia, lat, lng, source, poi_source, poi_id, match_method, match_score, status, precision, advertencia, notes, updated_at, aproximacion, search_id, candidate_rank)
VALUES
    ('DEMO-0001', 14.6349, -90.5069, 'osm', 'osm', 'node/demo-1', 'nombre+distancia', 0.97, 'verified', 'punto', '', 'demo', '2026-11-02 09:00:00-06', 'exacta', NULL, NULL),
    ('DEMO-0002', 14.6331, -90.6064, 'osm', 'osm', 'node/demo-2', 'nombre+distancia', 0.81, 'auto', 'direccion', '', 'demo', '2026-11-02 09:00:00-06', 'direccion', NULL, NULL),
    ('DEMO-0004', 14.8347, -91.5181, 'manual', NULL, NULL, 'busqueda', NULL, 'auto', 'aproximada', 'DEMO: dos candidatos a 1 km', 'demo', '2026-11-02 10:05:00-06', 'gasolinera_probable',
        (SELECT id FROM location_searches WHERE licencia = 'DEMO-0004'), 1),
    ('DEMO-0003', NULL, NULL, 'manual', NULL, NULL, 'revision', NULL, 'rejected', NULL, '', 'demo: no se pudo ubicar', '2026-11-02 11:00:00-06', NULL, NULL, NULL);

COMMIT;
