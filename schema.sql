CREATE TABLE IF NOT EXISTS empleadores (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    nombre TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE empleadores ADD COLUMN IF NOT EXISTS rut TEXT;
ALTER TABLE empleadores ADD COLUMN IF NOT EXISTS representante TEXT;

CREATE TABLE IF NOT EXISTS vacantes (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    empleador_id BIGINT NOT NULL REFERENCES empleadores(id),
    titulo TEXT NOT NULL,
    descripcion TEXT NOT NULL,
    requisitos TEXT NOT NULL,
    creada_en TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS vacantes_empleador_idx ON vacantes (empleador_id);

CREATE TABLE IF NOT EXISTS ejercicios (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    vacante_id BIGINT REFERENCES vacantes(id) ON DELETE CASCADE,
    titulo TEXT NOT NULL,
    enunciado TEXT NOT NULL,
    criterios TEXT NOT NULL,
    habilidades TEXT NOT NULL,
    origen TEXT NOT NULL CHECK (origen IN ('base', 'ia')),
    CHECK (vacante_id IS NOT NULL OR origen = 'base')
);
CREATE INDEX IF NOT EXISTS ejercicios_vacante_idx ON ejercicios (vacante_id);
ALTER TABLE ejercicios ADD COLUMN IF NOT EXISTS categoria TEXT NOT NULL DEFAULT 'general';
ALTER TABLE ejercicios ADD COLUMN IF NOT EXISTS excel_case TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS ejercicios_excel_base_idx
    ON ejercicios (excel_case) WHERE vacante_id IS NULL AND excel_case IS NOT NULL;

CREATE TABLE IF NOT EXISTS candidatos (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    nombre TEXT NOT NULL,
    cv TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS postulaciones (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    vacante_id BIGINT NOT NULL REFERENCES vacantes(id),
    candidato_id BIGINT NOT NULL REFERENCES candidatos(id),
    estado TEXT NOT NULL DEFAULT 'borrador'
        CHECK (estado IN ('borrador', 'enviada')),
    respuestas JSONB NOT NULL DEFAULT '{}'::jsonb,
    intentos JSONB NOT NULL DEFAULT '{}'::jsonb,
    feedback JSONB,
    puntaje NUMERIC(5,2) CHECK (puntaje BETWEEN 0 AND 100),
    enviada_en TIMESTAMPTZ,
    UNIQUE (vacante_id, candidato_id)
);
CREATE INDEX IF NOT EXISTS postulaciones_ranking_idx
    ON postulaciones (vacante_id, puntaje DESC) WHERE estado = 'enviada';
