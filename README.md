# Social Sentiment Analyzer

Sistema Inteligente Multiplataforma para Análisis de Comentarios de Redes Sociales con Azure AI.

## Descripción

Aplicación de escritorio desarrollada en Python que extrae comentarios de YouTube, Twitter/X y Facebook, los analiza con **Azure Language Service** para determinar su sentimiento (positivo, negativo, neutral), visualiza los resultados con gráficos interactivos y almacena el historial en **Azure SQL Database**.

---

## Arquitectura

```
┌─────────────────────────────────────────────────────────────┐
│                      GUI (PyQt5)                            │
│   ┌──────────────┐  ┌─────────────┐  ┌───────────────────┐ │
│   │ Panel Control│  │  Dashboard  │  │   Tabs: Wordcloud │ │
│   │  (entrada)   │  │  (métricas) │  │   Comentarios     │ │
│   └──────┬───────┘  └──────┬──────┘  │   Comparativa     │ │
│          │                 │         └───────────────────┘ │
└──────────┼─────────────────┼────────────────────────────────┘
           │  QThread        │ señales
           ▼                 ▼
┌──────────────────────┐  ┌──────────────────────────────────┐
│      Scrapers        │  │         Visualizaciones          │
│  ┌────────────────┐  │  │  matplotlib + seaborn + wordcloud│
│  │ youtube_scraper│  │  └──────────────────────────────────┘
│  │ twitter_scraper│  │
│  │facebook_scraper│  │  ┌──────────────────────────────────┐
│  └────────────────┘  │  │            NLP                   │
└──────────────────────┘  │  Azure Language Service          │
           │              │  NLTK (keywords, stopwords)      │
           ▼              └──────────────────────────────────┘
┌──────────────────────┐
│   Azure SQL Database │  ┌──────────────────────────────────┐
│  analisis_sesiones   │  │           Exportación            │
│  comentarios         │  │  CSV · Excel (openpyxl)          │
└──────────────────────┘  │  PDF (reportlab)                 │
                          └──────────────────────────────────┘
```

---

## Requisitos Previos

- **Python 3.10+**
- **ODBC Driver 18 for SQL Server** — [descargar aquí](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server)
- Cuentas y credenciales para:
  - Azure Cognitive Services (Language)
  - Azure SQL Database
  - YouTube Data API v3
  - Twitter/X Developer Account (API v2)
  - Facebook Graph API (opcional)

---

## Instalación Paso a Paso

### 1. Clonar el repositorio

```bash
git clone https://github.com/tu-usuario/social-sentiment-analyzer.git
cd social-sentiment-analyzer
```

### 2. Crear entorno virtual

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 4. Configurar variables de entorno

```bash
cp .env.example .env
```

Edita el archivo `.env` con tus credenciales reales (ver sección siguiente).

### 5. Descargar recursos de NLTK (automático al primer inicio)

El sistema descarga automáticamente `stopwords`, `punkt` y `wordnet` en el primer uso.

### 6. Ejecutar la aplicación

```bash
python main.py
```

---

## Configuración del .env

| Variable | Descripción |
|---|---|
| `AZURE_LANGUAGE_ENDPOINT` | URL del recurso de Azure Language (Cognitive Services) |
| `AZURE_LANGUAGE_KEY` | Clave de acceso del servicio |
| `AZURE_SQL_SERVER` | Servidor Azure SQL (ej: `mibd.database.windows.net`) |
| `AZURE_SQL_DATABASE` | Nombre de la base de datos |
| `AZURE_SQL_USERNAME` | Usuario SQL |
| `AZURE_SQL_PASSWORD` | Contraseña SQL |
| `AZURE_SQL_DRIVER` | Driver ODBC (por defecto: `ODBC Driver 18 for SQL Server`) |
| `YOUTUBE_API_KEY` | Clave de la YouTube Data API v3 (Google Cloud Console) |
| `TWITTER_BEARER_TOKEN` | Bearer Token de Twitter/X Developer Portal |
| `FACEBOOK_ACCESS_TOKEN` | Token de acceso de la Graph API (opcional) |

---

## Uso de la Aplicación

1. **Selecciona la fuente** en el panel izquierdo (YouTube, Twitter/X o Facebook)
2. **Ingresa la URL** del video/post o un término de búsqueda
3. Pulsa **"Analizar"** — la barra de progreso indicará el avance
4. Los resultados aparecen en los tabs:
   - **Dashboard**: métricas y gráficos de sentimiento
   - **Wordcloud**: nube de palabras más frecuentes
   - **Comentarios**: tabla con filtros y búsqueda
   - **Comparativa**: comparación entre múltiples fuentes
5. Exporta los resultados con los botones **CSV / Excel / PDF**
6. Consulta análisis anteriores con **"Ver Historial"**

---

## Estructura del Proyecto

```
social-sentiment-analyzer/
├── .env.example          # Plantilla de variables de entorno
├── .gitignore
├── requirements.txt
├── README.md
├── main.py               # Punto de entrada
├── config/
│   └── settings.py       # Carga y valida variables de entorno
├── scraper/
│   ├── youtube_scraper.py
│   ├── twitter_scraper.py
│   └── facebook_scraper.py
├── database/
│   ├── models.py         # DDL de las tablas
│   └── db_manager.py     # CRUD y conexión Azure SQL
├── nlp/
│   ├── sentiment.py      # Azure Language Service
│   └── keywords.py       # Extracción de palabras clave (NLTK)
├── visualizations/
│   ├── charts.py         # Matplotlib: barras, pastel, línea, comparativa
│   └── wordcloud_gen.py  # Nube de palabras
├── export/
│   └── exporter.py       # CSV, Excel y PDF
└── gui/
    ├── app.py            # Ventana principal y worker thread
    ├── dashboard.py      # Cards de métricas + gráficos embebidos
    └── history.py        # Diálogo de historial
```

---

## Tecnologías Utilizadas

| Capa | Tecnología |
|---|---|
| GUI | PyQt5 |
| Análisis NLP | Azure AI Language Service |
| Base de datos | Azure SQL Database + pyodbc |
| Scrapers | google-api-python-client, Tweepy, requests |
| Visualización | matplotlib, seaborn, wordcloud |
| Exportación | openpyxl, reportlab, pandas |
| Configuración | python-dotenv |
| NLP local | NLTK (stopwords, tokenización, lematización) |

---

## Criterios de Evaluación Cubiertos

- Integración con **Azure Language Service** para análisis de sentimientos en lotes
- Persistencia en **Azure SQL Database** con esquema relacional (sesiones + comentarios)
- Scraping de **3 redes sociales** con manejo de errores y paginación
- **GUI profesional** con PyQt5, threading no bloqueante y señales de progreso
- **Exportación** a CSV, Excel con formato condicional y PDF con gráficos
- Gestión segura de credenciales exclusivamente mediante **variables de entorno**
- Código **comentado en español** con logging estructurado

---

## Seguridad

- **NUNCA** se hardcodean credenciales en el código fuente
- El archivo `.env` está excluido del control de versiones en `.gitignore`
- Todas las credenciales se acceden mediante `os.getenv()` a través de `config/settings.py`
