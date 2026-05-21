# Sistema Inteligente Multiplataforma para el Análisis de Comentarios

## Descripción general

Aplicación que recolecta comentarios de múltiples redes sociales, los almacena en una base de datos en Azure, los analiza con NLP y presenta los resultados mediante visualizaciones estadísticas e interfaz gráfica.

---

## Requerimientos funcionales

### 1. Recolección de datos

- El sistema debe obtener comentarios de **al menos 3 redes sociales** (YouTube, Facebook, Twitter/X u otras).
- Debe extraer como mínimo: título del contenido, autor del comentario y texto del comentario.
- Debe ser capaz de manejar **carga dinámica** (contenido que se carga con JavaScript u otros mecanismos).
- El usuario debe poder ingresar la URL o fuente de datos desde la interfaz.

### 2. Base de datos en Azure

- Los datos recolectados deben almacenarse en una **base de datos dentro de Azure** (SQL Azure u otro gestor disponible en la plataforma).
- El diseño de la base de datos debe ser adecuado para gestionar, consultar y reutilizar los comentarios en análisis posteriores.
- El sistema debe mantener un **historial de análisis** realizados, accesible desde la interfaz.

### 3. Análisis con Inteligencia Artificial / NLP 

- Cada comentario debe ser **clasificado según su sentimiento**: positivo, negativo o neutral.
- El sistema debe **identificar palabras clave y temas recurrentes** en los comentarios.
- Debe ser capaz de **detectar tendencias** en la opinión de los usuarios.
- Se recomienda usar Azure Language Service (Text Analytics) u otro servicio NLP compatible.

### 4. Visualización de datos

- El sistema debe generar **gráficos de barras o pastel** que muestren la distribución de sentimientos.
- Debe generar una **nube de palabras (wordcloud)** para mostrar los términos más frecuentes.
- Opcionalmente: gráfico de evolución temporal de comentarios.
- Las visualizaciones deben ser claras e interpretables.

### 5. Interfaz gráfica 

- La aplicación debe contar con una **interfaz gráfica** (no de línea de comandos).
- La interfaz debe ser limpia, intuitiva y fácil de usar.
- El usuario debe poder:
  - Ingresar la URL o fuente de datos.
  - Seleccionar la red social a analizar.
  - Ejecutar el proceso de recolección y análisis.
  - Visualizar los resultados.

### 6. Integración del sistema 

- Debe existir una **conexión funcional y coherente** entre todas las partes: scraping/APIs → base de datos Azure → análisis NLP → visualizaciones → interfaz.
- El flujo completo debe ejecutarse desde la interfaz sin intervención manual entre pasos.

### 7. Documentación 

- El código debe estar **ordenado y comentado**.
- Debe incluir una explicación clara del sistema: cómo funciona, cómo se instala y cómo se usa.

---

## Resultados esperados en la interfaz

La interfaz debe mostrar:

- Cantidad de comentarios positivos, negativos y neutrales.
- Gráficos estadísticos del análisis de sentimientos.
- Palabras o temas más frecuentes.
- Resumen automático de la percepción general.
- Historial de análisis almacenados en la base de datos.

---

## Valor agregado 

- Integración simultánea de múltiples fuentes.
- Exportación de resultados en CSV, Excel o PDF.
- Uso de modelos de IA más avanzados o preentrenados.
- Dashboard interactivo.

