-- Qué marca la coordenada de cada licencia: la gasolinera misma o lo que se usó en su lugar
-- (dirección, gasolinera probable, centro de la aldea o del municipio). `locations seed` solo
-- reemplaza una fila `auto` con una aproximación igual o mejor, en este orden. Va en una migración
-- aparte porque 0006 ya está aplicada en producción. Aditiva: el código anterior no la lee.
ALTER TABLE station_locations
    ADD COLUMN IF NOT EXISTS aproximacion TEXT CHECK (aproximacion IN (
        'exacta', 'direccion', 'gasolinera_probable', 'lugar_poblado', 'centro_municipio'
    ));
