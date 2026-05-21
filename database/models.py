"""
DDL para las tablas de Azure SQL Database.
Equivale a CREATE TABLE IF NOT EXISTS usando IF NOT EXISTS de SQL Server.
"""

SQL_CREATE_SESIONES = """
IF NOT EXISTS (
    SELECT * FROM sysobjects WHERE name='analisis_sesiones' AND xtype='U'
)
CREATE TABLE analisis_sesiones (
    id                  INT IDENTITY(1,1) PRIMARY KEY,
    fuente              NVARCHAR(50)        NOT NULL,
    url_fuente          NVARCHAR(500)       NOT NULL,
    titulo_contenido    NVARCHAR(500)       NOT NULL,
    fecha_analisis      DATETIME            DEFAULT GETDATE(),
    total_comentarios   INT                 DEFAULT 0,
    pct_positivo        FLOAT               DEFAULT 0.0,
    pct_negativo        FLOAT               DEFAULT 0.0,
    pct_neutral         FLOAT               DEFAULT 0.0,
    resumen_percepcion  NVARCHAR(MAX)
);
"""

SQL_CREATE_COMENTARIOS = """
IF NOT EXISTS (
    SELECT * FROM sysobjects WHERE name='comentarios' AND xtype='U'
)
CREATE TABLE comentarios (
    id                  INT IDENTITY(1,1) PRIMARY KEY,
    sesion_id           INT             NOT NULL,
    autor               NVARCHAR(200),
    texto               NVARCHAR(MAX)   NOT NULL,
    sentimiento         NVARCHAR(20),
    score_positivo      FLOAT           DEFAULT 0.0,
    score_negativo      FLOAT           DEFAULT 0.0,
    score_neutral       FLOAT           DEFAULT 0.0,
    fecha_comentario    NVARCHAR(100),
    palabras_clave      NVARCHAR(500),
    CONSTRAINT FK_comentarios_sesion
        FOREIGN KEY (sesion_id) REFERENCES analisis_sesiones(id)
        ON DELETE CASCADE
);
"""
