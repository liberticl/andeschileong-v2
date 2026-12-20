# AGENTS.md - Contexto del Proyecto AndesChileOng / Ciudades Pendientes V2

> **INSTRUCCIÓN OBLIGATORIA:** Cada vez que se realice una modificación al proyecto (nuevos modelos, vistas, apps, cambios de config, etc.), este archivo DEBE actualizarse para reflejar el estado actual del código. Si se agrega una nueva app, se modifica un modelo, se cambia una URL, o se altera la arquitectura, actualizar la sección correspondiente aquí.

---

## 1. Resumen

ONG **Andes Chile** → organización sin fines de lucro dedicada a la movilidad ciclista urbana en Chile y Argentina.

Plataforma web **"Ciudades Pendientes V2"** que permite la visualización inmersiva de datos de movilidad (uso de Strava, flujos ciclistas) mediante mapas interactivos con DeckGL/Pydeck.

Base URL: `https://andeschileong.cl`
Dominio estático (Hugo): `https://andeschileong.cl`

---

## 2. Stack Tecnológico

| Capa | Tecnología |
|---|---|
| Backend | Django 4.2, Django REST Framework 3.16 |
| Frontend (app) | Pydeck 0.9.1, DeckGL 8.9.*, Leaflet, Bootstrap 5 |
| Sitio estático | Hugo Extended 0.121.2, tema hugo-sustain |
| BD relacional | PostgreSQL (psycopg2-binary) |
| BD documental | MongoDB (pymongo 4.3) |
| Geo/espacial | GeoPandas, Shapely, PyProj, Fiona |
| Auth IoT | PyJWT 2.10 |
| Contenedorización | Docker, Docker Compose, Nginx, Gunicorn |
| Python | 3.11+ (`.python-version`: 3.11) |

---

## 3. Arquitectura de Apps Django

| App | Función | Ubicación |
|---|---|---|
| `ciudadespendientes` | Core del sistema: modelos Zone/StravaData, visualización de mapas interactivos, carga de datos Strava, clasificación de flujos | `ciudadespendientes/` |
| `accounts` | Sistema de autenticación custom: Account (custom user), Organization, Permission, RegistrationRequest, AccountActivationToken | `accounts/` |
| `measuring` | API IoT para dispositivos de conteo de tráfico: Device, TrafficCount | `measuring/` |
| `hugo_edit` | CMS para el sitio Hugo: CRUD de Actividades/Noticias/Estudios → genera .md → rebuild Hugo via Celery. Gestión de borradores, soft delete, papelera | `hugo_edit/` |
| `licitaciones` | Dashboard de licitaciones de infraestructura ciclista desde Mercado Público | `licitaciones/` |
| `emails` | Sistema de envío de correos masivos: Celery batch processing, logging, rotación de cuentas Gmail. Envío a usuarios, grupos, o listas externas | `emails/` |
| `apps.refugio` | Refugio Ciclista: asistentes, bicicletas y registro de ingreso/salida por edición. Importación desde Google Sheets + tarjeta pública en tiempo real | `apps/refugio/` |

---

## 4. hugo_site (Sitio Principal Andes Chile ONG)

El sitio público de la ONG, generado con Hugo.

- **Tema:** hugo-sustain (customizado extensivamente)
- **Config:** `hugo_site/config.toml`
- **buildFuture:** `true` (incluye contenido con fechas futuras)
- **buildDrafts:** `false` (oculta borradores en sitio público)
- **Google Analytics:** `G-LQG5PZVGT6`

### Secciones de contenido

| Sección | Ruta | Descripción | Gestión |
|---|---|---|---|
| Inicio | `content/_index.md` | Página principal | Manual |
| Actividades | `content/actividades/` | 55 posts (2017-2026): cicletadas, refugios, foros, talleres | **hugo_edit** (Django) |
| Noticias | `content/noticias/` | 15 artículos de prensa y comunicados | **hugo_edit** (Django) |
| Estudios | `content/estudios/` | 2026/bahia-blanca (index.html + 3 mapas MapLibre/deck.gl con FullscreenControl + fix resize en fullscreen; los 3 recrean el `map` de MapLibre entero al estabilizar el resize/fullscreen (`recreateMap()` + `initOverlay()` + `hardRefreshDeck()`: el weightmap del HeatmapLayer de mapa1 quedaba congelado y sobrevivía a recrear overlay/capas)) y 2026/cicloamigable (HTML manual + `mapa-cerros.html` embebido (trackeado con `git add -f`, excepción al gitignore de estudios): réplica del mapa de Ciudades Pendientes para la comuna (polígono + regla + colores + tooltip + controles de la app, sin verdes) con años 2019/2024/2025 y botones zoom/rotar/ángulo/norte/fullscreen/captura PNG compuesta (tiles raster CARTO con CORS + flujos 2D del propio json, sin WebGL para no "tainted canvas"), generado por `oc_files/build_mapa_cp_valpo.py` dentro del contenedor; `map.html` con toolbar propia embebida en el archivo (zoom/rotar/ángulo/norte/fullscreen/captura por re-render oculto, no regenerar con `gen_map_real.py` que usa otro entorno); gráficos Chart.js con ver-grande (modal HD) + capturas PNG sin fondo / JPG fondo blanco en 3x con la proporción del sitio (render separado con datos clonados + opciones limpias sin símbolos + fuentes y anchos ×3 explícitos, `responsive:false`, canvas aparte — no tocar el gráfico vivo; ni `devicePixelRatio` ni `resize()` re-escalan en esta versión de Chart.js porque el resize se difiere si hay animación y el alto queda congelado); 2020/2023 vacíos y 2026/lo-vasquez (peregrinación ciclista Lo Vásquez 7–8 dic 2025 con Strava Metro: `index.html` narrativo con gráficos canvas nativos integrados —NO iframe: series, screenlines, comunas %/abs, dirección, puntos, Av. España, tablas y ficha de cálculo; datos JSON inline + JS `line/stackedBar/area2` con hover sincronizado/tooltip/pantalla completa por tarjeta, generados con `oc_files/gen_estudio_graficos.py` desde `oc_files/dashboard_lo_vasquez.html` + 2 mapas pydeck embebidos por iframe relativo; mapa 1 con panel mínimo (solo selección de capas en menú desplegable abajo-izquierda, contenido analítico en el index) y mapa 2 SIN capa verde (eliminada de raíz del JSON); ambos con barra `oc_files/map_toolbar.py` (zoom +/-, rotar ±15°, ángulo 0°/45°, norte, pantalla completa, captura PNG) que actúa vía `deckInstance.setProps({initialViewState})` + `onAfterRender`→`toBlob` (verificado contra deck.gl 9.3); Mapa 1 minimal vía `MAPA_MINIMAL=1 MAPA_OUT=...` en `gen_mapa_pydeck_v3.py`; test headless `oc_files/test_map_toolbar.py` con playwright+Chrome (vista/zoom/captura/sin errores JS); parcheo reproducible del estudio en `oc_files/patch_estudio_mapas.py`; regenerar mapas oc_files con `gen_mapa_pydeck_v3.py`/`gen_mapa_baron_reloj.py`, luego `cp` a content y public (public/ es root: borrar/copiar vía `docker compose exec`); `dashboard_lo_vasquez.html` NO existe en el estudio (contenido integrado); cada bloque de gráfico lleva su propio `<h3 class="chart-title">` (ahí se inyecta el botón ⛶; el JS del tablero busca `h3, h2` para servir a ambos documentos) con fallback a clase CSS `fs-full` si el navegador niega el fullscreen; leyendas fig6/fig7 = refugio/reloj según data-g6/g7 (el bug estaba en el template del tablero, se corrigió en origen en `gen_dashboard.py`); motor de dibujo con resize idempotente + `clearRect` en cada `draw()` en `ctx2d` (sin el clear, las guías del hover se acumulaban y ensuciaban el gráfico; verificado en Node con stubs; hover posterior SIN redibujar el canvas (a pedido UX 2026-11-16): la guía vertical, los puntos sobre las series y el recuadro de la barra se pintan en una CAPA DOM (`div.chart-overlay` dentro de `.chart-wrap`, estilos inline, `mkOverlay()`/`mkDot()` en `gen_dashboard.py`), no en el canvas — se sigue viendo la guía sin acumulación de guías fantasma ni zoom; la línea guía sigue al mouse y se sincroniza en los 3 gráficos de puntos (fig5/6/7); fig4 (áreas) recibió guía + tooltip; test headless `oc_files/test_guia_hover.py` (guía visible, sincronizada, canvas con bitmap idéntico antes/durante el hover, sin errores JS); las tablas de datos van FUERA de las tarjetas `section.card` (hermanas, no hijas); `gen_estudio_graficos.py` es idempotente (bloques `<!--G:...-->` + TITLES como única fuente del título del gráfico) (verificado); jerarquía de títulos unificada del sitio: h1 página → h2 de sección (`<h2 class="section-title">`, con línea inferior) → h3 del gráfico (`.gbloque h3.chart-title`, 1.1rem/700) → h4 para sub-títulos (Ventana A/B); en este estudio TODOS los títulos comparten el color del h2 (#333,Override local de `.content-section h3` que en el resto del sitio es azul #2241a8); el azul queda solo para acentos interactivos (summary, highlight-box, botón ⛶); los títulos de Mapa 1 / Mapa 2 / "Gráficos" también son `section-title` (antes usaban `.map-section h2` con otro tamaño) y se eliminó el h2 duplicado "Cómo leer estos gráficos" (TITLES["FIG:CALC"] = None); test headless `oc_files/test_titulos_estudio.py` (playwright+Chrome): jerarquía sin saltos, estilo de h3 igual al del sitio, botón ⛶ dentro del h3, sin `section.card` y sin errores de consola; los tres 'puntos fijos' (santuario/refugio/reloj) se publican como CICLISTAS/HORA ESTIMADAS: el cordón suma 6 segmentos troncales y se divide por 6 (quien cruza el cordón pisa los 6), conversión CALIBRADA contra el screenline del santuario (T2, un solo segmento) con desvío mediano 1,00 en 20 h (695/6 = 116 vs 115 medidos) y margen ±2,5 por el redondeo a 5 de Strava; el Reloj de Flores no tiene screenline de control, así que su cifra sirve para leer el desfase (peak 08h, una hora después del peak de Valparaíso 07h: la ola llega a Viña desde Valparaíso por Av. España, no desde Placilla); la conversión vive en el ORIGEN (`gen_dashboard.py`, `DIV_CORDON`/`_a_por_hora`) y `oc_files/patch_estudio_puntos_fijos.py` la propaga al index (NOTA: `gen_estudio_graficos.py` RE-SERIALIZA los bloques <!--G:...--> con el HTML compacto del tablero y borra el reformateo manual del index; por eso los cambios puntuales de contenido se aplican con ese parche quirúrgico, que es idempotente y verifica que el contenido final sea idéntico al del builder salvo espaciado); el gráfico de Av. España (fig8) publica UNA sola serie con el TOTAL de las dos calzadas del punto central ('Total Avenida España (Norte → Viña + Sur → Valparaíso)', peak 8dic - 09hrs con 85/h = 45+40; el detalle por dirección queda en la tabla, que suma la columna 'Total') — cambio pedido UX 2026-11-18, propagado con `oc_files/patch_estudio_av_espana.py`; los títulos que el usuario renombra dentro de bloques generados se alinean en TITLES (p. ej. FIG:4 = 'Sentido de pedaleo entre Lo Vásquez y Valparaíso') para que el builder no los revierta; el texto narrativo del usuario NUNCA se toca (parches solo sobre el contenido generado); el usuario QUITÓ del index los bloques 'Comunas por ventana' (FIG:TABLAS) y 'Cómo leer estos gráficos' (FIG:CALC) al reescribir la narrativa, así que `gen_estudio_graficos.py` ya no los genera (ORDER = FIG:1, FIG:2, FIG:567, FIG:3, FIG:4, FIG:8 + SCRIPTS) y las leyendas que el usuario reescribe dentro de bloques generados se alinean en el ORIGEN (ej. fig8 = 'Viajes con Strava en Avenida España'); 'Conclusiones generales' reescritas 2026-11-18 con el orden que pidió el autor (son las preguntas de la introducción): (1) hacia dónde se desplaza la gente —Casablanca/santuario con permanencia extendida, Valparaíso con base activa toda la noche (los que suben desde el puerto + los que vienen de Santiago sin detenerse), Viña a menor escala y 'otros' ~30% de los viajes activos la mañana del 8, aclarando que la lectura por comuna no es una matriz origen-destino; (2) las horas que ordenan el fenómeno (arranque tarde del 7, T1 270/h 03h, santuario ≈116/h 04h, descenso 05–07h con T3a 170/h y T4 130/h, Valparaíso 07h con el máximo de la red 44.315, desplome pos-mediodía); (3) Avenida España se usa de verdad (85/h a las 09h = 45+40, paridad entre calzadas como validación, corredor Valparaíso–Viña del Mapa 2, por eso Viña se llena desde Valparaíso y no desde Placilla, Reloj 08h una hora después, cifra referencial por la vereda de la calzada norte); (4) el cierre en ambos sentidos + vuelta a Santiago (18h–04h sube volumen desde la costa, T1 gira al este desde las 10h, refugio INSUCO en el eje del retorno ≈120/h a las 07h); (5) método y límite (screenlines, cordones ÷6 calibrados, sin factor de expansión) | el estudio lo-vasquez se publica en su URL pero NO aparece en el listado /estudios/: se logra con `_build: {list: never, render: always, publishResources: true}` en su front matter (lo saca de cualquier colección .Pages y del sitemap, pero la página y sus mapas se siguen publicando: verificado 200 en la URL y en los dos mapas); para volver a mostrarlo en el listado se borra ese bloque `_build` del front matter; OJO al versionar: `.gitignore` ignora `/hugo_site/content/estudios/*/`, así que hay que usar `git add -f hugo_site/content/estudios/2026/lo-vasquez/` (como bahia-blanca) | Manual (HTML) + **hugo_edit** (Django) |
| Nosotros | `content/nosotros/` | Sobre la organización | Manual |
| Registro | `content/registro/` | Registro de locales ciclamigables | Manual |
| Cicletada | `content/cicletada/` | Redirect a tracking GPS en vivo | Manual |

### Layouts y Shortcodes customizados

**Layouts** (`hugo_site/layouts/`):
- `_default/baseof.html` - Base con GA, Bootstrap 5, Font Awesome
- `_default/single.html` - Página individual
- `_default/list.html` - Listado simple
- `_default/actividades.html` - Grid de actividades
- `_default/estudios.html` - Grid de estudios
- `_default/nosotros.html` - About us
- `partials/header.html` - Navbar responsive
- `partials/footer.html` - Footer
- `partials/social.html` - Links redes sociales
- `partials/actividad.html` - Modal Desafío Araucanía
- `partials/foro-nacional.html` - Modal Foro Nacional
- `partials/refugiociclista.html` - Modal Refugio Ciclista
- `partials/listado-activities.html` - Card de actividad con animación pulse

**Shortcodes:**
- `button` - Botón con enlace
- `color-bar` - Barra de color
- `download` - Botón de descarga
- `form` - Embed de Google Forms
- `gallery` - Galería de imágenes con modal
- `google-video` - Embed de Google Drive
- `minitext` - Bloques de texto predefinidos
- `pdf` - Embed de PDFs
- `videogallery` - Galería de videos

### Assets estáticos

- `static/img/` - Imágenes organizadas por año y sección
- `static/docs/` - Documentos PDF (papers, presentaciones)
- `assets/css/main.css` - CSS custom (esquema azul #2241a8)

### Templates Hugo (para intranet)

- `hugo_site/layouts/_default/noticias.html` - Timeline layout para /noticias/
- `hugo_site/layouts/_default/estudios.html` - Grid layout para /estudios/
- `hugo_site/layouts/partials/listado-noticias.html` - Timeline item (sin tags, sin puntos en años)
- `hugo_site/layouts/partials/listado-estudios.html` - Card con imagen opcional, `small.text-muted` fecha
- `hugo_site/layouts/partials/listado-actividades.html` - Card existente

---

## 5. hugo_edit ↔ hugo_site (Flujo de Sincronización)

```
hugo_edit (Django)  ──→  hugo_site/content/{section}/{year}/{slug}.md  ──→  Celery task (rebuild_hugo)  ──→  public/
```

### Modelos (`hugo_edit/models.py`)

#### Activity

| Campo | Tipo | Descripción |
|---|---|---|
| `title` | CharField(200) | Título de la actividad |
| `description` | TextField | Resumen/bajada |
| `date` | DateField | Fecha (requerido) |
| `featured_image` | CharField(255) | Ruta a imagen destacada (ej: `/img/fotos/mi-foto.jpg`) |
| `tags` | CharField(255) | Tags separados por comas |
| `is_published` | BooleanField | Publicado (default=False) |
| `is_deleted` | BooleanField | Soft delete (default=False) |
| `content` | TextField | Cuerpo en Markdown |

#### Noticia

| Campo | Tipo | Descripción |
|---|---|---|
| `title` | CharField(200) | Título de la noticia |
| `description` | TextField | Resumen/bajada (opcional) |
| `date` | DateField | Fecha |
| `tags` | CharField(255) | Tags separados por comas |
| `is_published` | BooleanField | Publicado (default=False) |
| `is_deleted` | BooleanField | Soft delete (default=False) |
| `content` | TextField | Cuerpo en Markdown |

#### Estudio

| Campo | Tipo | Descripción |
|---|---|---|
| `title` | CharField(200) | Título del estudio |
| `description` | TextField | Resumen/bajada (opcional) |
| `date` | DateField | Fecha |
| `featured_image` | CharField(255) | Ruta a imagen destacada |
| `is_published` | BooleanField | Publicado (default=False) |
| `is_deleted` | BooleanField | Soft delete (default=False) |
| `content` | TextField | Cuerpo en Markdown |

### Flujo de guardado

1. `{Model}.save()` → `super().save()` → `self.generate_markdown()`
2. `generate_markdown()` escribe `.md` en `hugo_site/content/{section}/{year}/{slug}.md`
3. `rebuild_hugo.delay()` envía tarea asincrónica a Celery para reconstruir Hugo

### Flujo de soft delete

1. `{Model}.soft_delete()` → `is_deleted = True` → `self.save()` → `self.remove_hugo_file()` → `rebuild_hugo.delay()`
2. El registro **no se elimina** de la DB, solo se oculta de la intranet
3. Se puede restaurar con `{Model}.restore()` → `is_deleted = False` → `self.save()`

### Tarea Celery (`hugo_edit/tasks.py`)

La reconstrucción de Hugo se ejecuta de forma asincrónica via Celery:
- `rebuild_hugo()` ejecuta `hugo --minify` con timeout de 60s
- Broker: Redis (`redis://redis:6379/0`)
- Auto-descubierta por `app.autodiscover_tasks()` en `andeschileong/celery.py`

### Comando de recuperación

```bash
python manage.py sync_hugo
```
Regenera TODOS los `.md` desde la DB (Actividades, Noticias, Estudios) y reconstruye Hugo. Usar si los archivos se pierden o desincronizan.

### Intranet (solo is_staff)

- `/intranet/` → Dashboard con cards de Actividades/Noticias/Estudios
- `/intranet/actividades/` → Listado de actividades (con búsqueda y paginación)
- `/intranet/actividades/add/` → Crear actividad
- `/intranet/actividades/<pk>/edit/` → Editar
- `/intranet/actividades/<pk>/delete/` → Soft delete
- `/intranet/actividades/eliminados/` → Papelera de actividades
- `/intranet/actividades/<pk>/restore/` → Restaurar actividad
- `/intranet/noticias/` → Listado de noticias (con búsqueda y paginación)
- `/intranet/noticias/add/` → Crear noticia
- `/intranet/noticias/<pk>/edit/` → Editar
- `/intranet/noticias/<pk>/delete/` → Soft delete
- `/intranet/noticias/eliminados/` → Papelera de noticias
- `/intranet/noticias/<pk>/restore/` → Restaurar noticia
- `/intranet/estudios/` → Listado de estudios (con búsqueda y paginación)
- `/intranet/estudios/add/` → Crear estudio
- `/intranet/estudios/<pk>/edit/` → Editar
- `/intranet/estudios/<pk>/delete/` → Soft delete
- `/intranet/estudios/eliminados/` → Papelera de estudios
- `/intranet/estudios/<pk>/restore/` → Restaurar estudio

Los listados incluyen:
- Búsqueda por título (`?q=`)
- Paginación (15 ítems/página)
- Botón "Ver eliminados" (solo si hay registros en papelera)
- Tags mostrados como badges individuales

### Control de acceso

- **Acceso a intranet:** `is_staff=True` en el modelo `Account`
- **Superuser:** Solo `francisco@andeschileong.cl` tiene `is_superuser=True`
- **Staff:** 9 usuarios con `@andeschileong.cl` tienen `is_staff=True`
- **Inactivos:** `katherine@andeschileong.cl` tiene `is_active=False`
- **Navbar:** Muestra enlace "INTRANET" solo si `user.is_staff`

### Nota importante

`hugo_edit` gestiona las secciones `actividades/`, `noticias/` y `estudios/` del sitio Hugo. La sección `nosotros/` y demás se editan directamente como archivos `.md` en `hugo_site/content/`.

---

## 6. Bases de Datos

### PostgreSQL (modelos relacionales)

| Modelo | App | Descripción |
|---|---|---|
| `Zone` | ciudadespendientes | Zonas geográficas (país, comuna, regional, particular) con OSM ID y coordenadas |
| `StravaData` | ciudadespendientes | Colecciones de datos Strava por zona/año/mes, flag `on_mongo` |
| `GeoRegionBoundary` | ciudadespendientes | Límites geográficos de comunas chilenas (polígonos GeoJSON en BD local) |
| `Account` | accounts | Custom user (email = username), zonas, permisos, organizaciones |
| `Organization` | accounts | Organizaciones adscritas a la plataforma |
| `Permission` | accounts | Permisos granulares (ej: `view_strava_data`) |
| `RegistrationRequest` | accounts | Solicitudes de registro (status, sección, org, zona, revisión) |
| `AccountActivationToken` | accounts | Tokens UUID para activar cuenta (24h, uso único) |
| `Device` | mediciones | Dispositivos IoT: fingerprint (SHA-256), nombre legible, token JWT, coordenadas (5 dec), user_agent, last_seen |
| `TrafficCount` | mediciones | Registros de conteo vehicular: car, person, bicycle, motorcycle, truck, bus, skater, pet_count (totales) + línea A/B normalizada 0-1 (`line_x1..line_y2`, null = sin línea) + nombres de referencia (`side_a_name`/`side_b_name`) + desglose direccional `*_a_to_b` / `*_b_to_a` (total == A→B + B→A; convención A/B en `docs/api.md` §3 y `docs/guia-dispositivos.md` §7) |
| `Activity` | hugo_edit | Actividades del sitio Hugo (is_published, is_deleted) |
| `Noticia` | hugo_edit | Noticias del sitio Hugo (is_published, is_deleted) |
| `Estudio` | hugo_edit | Estudios del sitio Hugo (is_published, is_deleted) |
| `Licitacion` | licitaciones | Licitaciones de infraestructura ciclista/peatonal de Mercado Público |
| `SyncLog` | licitaciones | Logs de sincronización con API de Mercado Público |
| `SenderAccount` | emails | Cuentas Gmail para envío (email, display_name, daily_limit, is_active) |
| `EmailLog` | emails | Logs de correos enviados: destinatario, asunto, message_body (HTML con |safe), batch_id, estado (pending/sent/failed), error, sent_by, sent_at |
| `Refugio` | apps.refugio | Una edición del evento (2026, 2025...). Configura el folio (prefijo/ancho/correlativo), los cupos (`cupos=0` se publica como infinito), la publicación en tiempo real (`publicar_en_vivo` = la bandera de "en vivo"; `modo_actualizacion`), la `url_inscripciones` (link de la hoja de Google Sheets), el `intervalo_actualizacion` (segundos entre revisiones; 0 la desactiva; solo con `publicar_en_vivo` encendida) y `filas_revisadas` (el cursor: hasta qué fila de la hoja se llegó) |
| `Actualizacion` | apps.refugio | Bitácora de las revisiones de la hoja de inscripción: `gatillo` (periodico/manual), `horario`, `exito`, `mensaje`, `error`, `filas`, `nuevas`, `duracion_ms`, `url`. Solo lectura; `Refugio.limpiar_bitacora()` deja las últimas 200 |
| `Asistente` | apps.refugio | La persona inscrita. **Clave única global: el RUT** (`rut`, unique, formato `NNNNNNNN-D`). El correo es único pero puede cambiar entre ediciones. `telefono` acepta vacío (E.164 con validador); `telefono_dudoso` marca los que no se pudieron normalizar |
| `Account.is_shelter` | accounts | Acceso de refugio: la persona entra a la intranet **solo** para trabajar en el Refugio Ciclista. El resto de la intranet exige `is_staff`, así que queda fuera |
| `Bicicleta` | apps.refugio | La bicicleta de un asistente (1 → N): marca, modelo, color. Si la bici se vende o se presta, el nuevo dueño registra una bicicleta **nueva**; no se reasigna el dueño |
| `Registro` | apps.refugio | **Una estancia por ingreso.** Si una persona entra, sale y vuelve a entrar, es **otro registro** y el anterior se conserva. asistente + bicicleta + folio (`codigo`, ej: "T001", **NULL hasta que la persona ingresa**) + `numero_folio` (el número suelto, para ordenar y para que el correlativo no se repita entre ediciones) + `hora_ingreso`/`hora_salida`. **`hora_ingreso` en NULL = nunca cruzó la puerta** (los importados del formulario nacen así; su fecha de inscripción va en `fecha_inscripcion`) |

### MongoDB (trazas espaciales)

- **Database:** `ciudadespendientes` (configurable via `MONGO_CP_DB`)
- **Collection:** `strava` (configurable via `CP_STRAVA_COLLECTION`)
- **Documentos:** trazas de viajes de Strava con `geometry.coordinates`, `total_trip_count`, `middlePoint` (GeoJSON Point), `year`
- **Índice geoespacial:** `middlePoint` para consultas `$geoIntersects`

### Pipelines de agregación (`ciudadespendientes/mongodb.py`)

- `middle_points_aggregate` - Calcula punto medio de cada traza
- `points_inside` - Filtra trazas dentro de polígonos de ciudades por año
- `points_inside_2` - Variante alternativa con `osmId`
- `map_middle_point` - Punto medio de toda una ciudad

---

## 7. Modelos Clave y Relaciones

```
Organization ──M2M──→ Account ──M2M──→ Zone
                          │                 │
                          │                 └── StravaData (sector FK → Zone)
                          │                       └── get_polygon() → GeoRegionBoundary (local) → OSM (fallback)
                          │
Permission ──M2M──→ Account
                          │
Device (JWT auth) ──FK──→ TrafficCount
                          │
Activity (independiente) ──genera──→ .md en hugo_site/
Noticia (independiente)  ──genera──→ .md en hugo_site/
Estudio (independiente)  ──genera──→ .md en hugo_site/
                          │
RegistrationRequest ──FK──→ Account (reviewed_by)
                     ──FK──→ Zone (zone, optional)
AccountActivationToken ──OneToOne──→ Account (user)
```

### Cuenta custom (AUTH_USER_MODEL)

```python
AUTH_USER_MODEL = "accounts.Account"
```

El email es el campo de usuario (`USERNAME_FIELD = "email"`).

---

## 8. Variables de Entorno (`.env`)

```env
# MongoDB
MONGO_DB="mongodb://..."
MONGO_CP_DB="ciudadespendientes"
CP_STRAVA_COLLECTION="strava"

# PostgreSQL
DB_HOST="..."
DB_PORT="..."
DB_NAME="ciudadespendientes"
DB_USER="postgres"
DB_PASS="..."

# Seguridad
CP_JWT_SECRET="..."       # Secret para tokens JWT de dispositivos IoT
SECRET_KEY="..."          # Django secret key

# Mercado Público
MERCADO_PUBLICO_TICKET="..."

# CARTO Basemaps (https://carto.com/basemaps/apikey)
CARTO_API_KEY="..."           # Clave pública de tiles (sin ella: watermark "API KEY REQUIRED")

# Email (Gmail SMTP)
EMAIL_HOST_USER="contacto@andeschileong.cl"
EMAIL_HOST_PASSWORD="..."

# Email Batch Config (smtp-relay: 10,000/día por cuenta)
EMAIL_BATCH_SIZE=100
EMAIL_BATCH_DELAY_SECONDS=1
EMAIL_DAILY_LIMIT_PER_ACCOUNT=10000

# Config
DECKGL_VERSION="8.9.*"
DATA_DIR="ciudadespendientes/data"
DEBUG="true"
ENV="prod"
```

---

## 9. URLs Principales

| Ruta | Vista | App | Descripción |
|---|---|---|---|
| `/login/` | `CustomLoginView` | accounts | Login |
| `/logout/` | `LogoutView` | accounts | Logout |
| `/accounts/registro/` | `RegistrationRequestCreateView` | accounts | Solicitud de registro (pública) |
| `/accounts/solicitud-exitosa/` | `RegistrationRequestSuccessView` | accounts | Éxito solicitud |
| `/accounts/activar/<token>/` | `ActivateAccountView` | accounts | Activar cuenta con token |
| `/accounts/activacion-completa/` | `ActivationCompleteView` | accounts | Activación completada |
| `/accounts/password-reset/` | `PasswordResetView` | accounts | Formulario de restablecimiento |
| `/accounts/password-reset/done/` | `PasswordResetDoneView` | accounts | Correo enviado |
| `/accounts/password-reset/<uidb64>/<token>/` | `PasswordResetConfirmView` | accounts | Nueva contraseña |
| `/accounts/password-reset-complete/` | `PasswordResetCompleteView` | accounts | Contraseña restablecida |
| `/accounts/api/zonas/` | `ZonesAPIView` | accounts | API JSON zonas (fetch) |
| `/accounts/api/regiones/` | `RegionsAPIView` | accounts | API JSON regiones por país |
| `/accounts/api/comunas/` | `ComunasByRegionAPIView` | accounts | API JSON comunas por región |
| `/accounts/api/organizaciones/` | `OrganizationsAPIView` | accounts | API JSON organizaciones activas |
| `/intranet/correos/` | `email_logs` | emails | Historial de envíos (staff, una fila por batch_id: agrupa solo por batch_id con Min(batch_label/sent_by/created_at)) |
| `/intranet/correos/nuevo/` | `compose_email` | emails | Formulario de envío (staff). Destinatarios (usuarios / todos los activos / organización / lista pegada / **listado guardado**) + **selector de plantilla** con campos de variables dinámicos + vista previa real |
| `/intranet/correos/vista-previa/` | `email_preview` | emails | Renderiza la plantilla con las variables del formulario y devuelve el HTML (JSON). Es el mismo render del envío, así que la vista previa es exacta |
| `/intranet/correos/cuentas/` | `sender_accounts` | emails | Cuentas remitentes configuradas (staff) |
| `/intranet/correos/receptores/` | `recipient_lists` | emails | Listados de receptores guardados (staff) |
| `/intranet/correos/receptores/nuevo/` | `recipient_list_edit` | emails | Alta de listado de receptores (staff) |
| `/intranet/correos/receptores/<pk>/` | `recipient_list_edit` | emails | Edición de listado de receptores (staff) |
| `/intranet/correos/<batch_id>/` | `email_log_detail` | emails | Detalle de un lote de envío (staff, con previsualización iframe sandbox srcdoc del HTML final renderizado: usa `EmailTemplate` por slug si existe, si no `render_to_string(template_name)`; fallback a message_body si el template falla) |
| `/intranet/correos/<batch_id>/reintentar/` | `email_retry_failed` | emails | Reintentar envíos fallidos (staff) |
| `/intranet/solicitudes/` | `RegistrationRequestListView` | hugo_edit | Listado solicitudes (staff) |
| `/intranet/solicitudes/<pk>/` | `RegistrationRequestDetailView` | hugo_edit | Detalle solicitud (staff) |
| `/intranet/solicitudes/<pk>/aprobar/` | `RegistrationRequestApproveView` | hugo_edit | Aprobar solicitud (staff) |
| `/intranet/solicitudes/<pk>/rechazar/` | `RegistrationRequestRejectView` | hugo_edit | Rechazar solicitud (staff) |
| `/recursos/` | `welcome` | ciudadespendientes | Dashboard principal |
| `/recursos/ciudadespendientes/` | `find` | ciudadespendientes | Búsqueda de datos |
| `/recursos/ciudadespendientes/mapa/` | `show_data` | ciudadespendientes | Mapa interactivo DeckGL |
| `/intranet/` | `intranet_dashboard` | hugo_edit | Dashboard CMS (solo is_staff) |
| `/intranet/actividades/` | `ActivityListView` | hugo_edit | Listado actividades |
| `/intranet/actividades/add/` | `ActivityCreateView` | hugo_edit | Crear actividad |
| `/intranet/actividades/<pk>/edit/` | `ActivityUpdateView` | hugo_edit | Editar actividad |
| `/intranet/actividades/<pk>/delete/` | `ActivityDeleteView` | hugo_edit | Soft delete actividad |
| `/intranet/actividades/eliminados/` | `ActivityDeletedView` | hugo_edit | Papelera actividades |
| `/intranet/actividades/<pk>/restore/` | `restore_activity` | hugo_edit | Restaurar actividad |
| `/intranet/noticias/` | `NoticiaListView` | hugo_edit | Listado noticias |
| `/intranet/noticias/add/` | `NoticiaCreateView` | hugo_edit | Crear noticia |
| `/intranet/noticias/<pk>/edit/` | `NoticiaUpdateView` | hugo_edit | Editar noticia |
| `/intranet/noticias/<pk>/delete/` | `NoticiaDeleteView` | hugo_edit | Soft delete noticia |
| `/intranet/noticias/eliminados/` | `NoticiaDeletedView` | hugo_edit | Papelera noticias |
| `/intranet/noticias/<pk>/restore/` | `restore_noticia` | hugo_edit | Restaurar noticia |
| `/intranet/estudios/` | `EstudioListView` | hugo_edit | Listado estudios |
| `/intranet/estudios/add/` | `EstudioCreateView` | hugo_edit | Crear estudio |
| `/intranet/estudios/<pk>/edit/` | `EstudioUpdateView` | hugo_edit | Editar estudio |
| `/intranet/estudios/<pk>/delete/` | `EstudioDeleteView` | hugo_edit | Soft delete estudio |
| `/intranet/estudios/eliminados/` | `EstudioDeletedView` | hugo_edit | Papelera estudios |
| `/intranet/estudios/<pk>/restore/` | `restore_estudio` | hugo_edit | Restaurar estudio |
| `/admin/` | Django admin | - | Admin general |
| `/recursos/mediciones/contador/` | `contador` | mediciones | Contador de tránsito (ONNX + YOLO26n) |
| `/recursos/mediciones/contador/model/` | `contador_model` | mediciones | Modelo ONNX (320/640px según RAM) |
| `/recursos/mediciones/contador-externo/` | `contador_externo` | mediciones | Contador fuente externa (tabs URL/archivo local, MP4/WEBM + HLS .m3u8 via hls.js + MJPEG, no acepta watch?v= YouTube directo: extraer .m3u8 con `yt-dlp -g`) |
| `/api/trafico/` | `TrafficCountAPIView` | mediciones | API IoT (JWT auth). POST totales (backward-compatible) + opcional `line: {x1,y1,x2,y2} \| null` y `direction_counts: {a_to_b, b_to_a}` (valida total == A→B + B→A o lo deriva; `line` requerida con dirección; `line: null` = aparición). Ver `docs/api.md` §3 |
| `/api/trafico/register/` | `DeviceRegisterView` | mediciones | Auto-registro de dispositivos (sin auth) |
| `/api/trafico/device/` | `DeviceNameUpdateView` | mediciones | Renombrar dispositivo (JWT auth) |
| `/recursos/licitaciones/` | `dashboard` | licitaciones | Dashboard licitaciones ciclistas |
| `/recursos/licitaciones/lista/` | `licitaciones_list` | licitaciones | Listado de licitaciones |
| `/recursos/licitaciones/<codigo>/` | `licitacion_detalle` | licitaciones | Detalle + adjudicación (monto/proveedor/acta/diferencia abreviada) + timeline horizontal 5 hitos dd/mm/yyyy, azul=solo fechas pasadas + badge cierre; botón MP responsive |
| `/recursos/licitaciones/api/stats/` | `api_stats` | licitaciones | API JSON para charts |
| `/intranet/refugio/` | `DashboardView` | apps.refugio | Portada del módulo: cifras del refugio + lo que requiere atención |
| `/intranet/refugio/registro/` | `RegistroCreateView` | apps.refugio | **Pantalla de campo**: busca por RUT o correo, elige o crea la bicicleta, asigna folio y registra el ingreso |
| `/intranet/refugio/registros/` | `RegistroListView` | apps.refugio | Listado de estancias (filtros: dentro/retirados/solo inscritos). Se busca por folio |
| `/intranet/refugio/registros/<pk>/` | `RegistroDetailView` | apps.refugio | **Ficha de una estancia.** Se verifica la persona y su bicicleta, y desde aquí se registra la salida |
| `/intranet/refugio/asistentes/` | `AsistenteListView` | apps.refugio | Listado con búsqueda por RUT, correo o nombre |
| `/intranet/refugio/asistentes/nuevo/` | `AsistenteCreateView` | apps.refugio | Alta manual de una ficha |
| `/intranet/refugio/asistentes/<pk>/` | `AsistenteDetailView` | apps.refugio | Ficha: datos, bicicletas e historial por edición |
| `/intranet/refugio/refugios/` | `RefugioListView` | apps.refugio | Ediciones del refugio (folio, cupos, publicación) |
| `/intranet/refugio/importar/` | `ImportarView` | apps.refugio | Importar inscripciones desde la intranet (mismo servicio que el comando) |
| `/intranet/refugio/actualizar/` | `ActualizarInscripcionesView` | apps.refugio | Fuerza la revisión de la hoja de inscripciones (gatillo manual). Devuelve JSON al navegador (el botón "Revisar hoja") y redirige con un mensaje a un POST normal |
| `/intranet/refugio/estado-actualizacion/` | `EstadoActualizacionView` | apps.refugio | JSON con el estado de la última revisión (sin bajar la hoja). Es lo que consulta la pantalla de ingreso |
| `/intranet/refugio/actualizaciones/` | `ActualizacionListView` | apps.refugio | Bitácora de las revisiones: cuándo, gatillo, resultado, filas, nuevas, duración. Filtro "solo errores" |
| `/recursos/refugio/` | `estado_publico_html` | apps.refugio | **Público**: estado del refugio en cifras agregadas. Sin login |
| `/recursos/refugio/estado/` | `estado_publico` | apps.refugio | **Público**: JSON del estado. Solo agregados, ningún dato personal. `Cache-Control: no-store` |

---

## 10. Docker

### Levantar

```bash
docker-compose up --build -d
```

### Hot reload (ver cambios en el navegador sin rebuild)

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build -d web redis
# sitio en http://localhost (Hugo --watch reconstruye public/ al guardar;
# gunicorn --reload recarga Django; basta recargar el navegador)
```

El servicio `web` de `docker-compose.dev.yml` monta `.:/andeschileong/` y corre
`hugo --watch --poll 700ms` en segundo plano (polling porque inotify no cruza el
bind mount), por lo que editar `hugo_site/content/...` (ej. `estudios/2026/cicloamigable/index.html`) se refleja
con solo guardar + recargar. No rebuildear ni reiniciar.

### Estructura del Dockerfile

1. `python:3.11-slim` como base
2. Instala dependencias de Python
3. Instala Nginx + Hugo 0.121.2
4. Compila Hugo (`hugo --minify`)
5. Recolecta estáticos Django
6. CMD: `sync_hugo` → Nginx → Gunicorn (puerto 8000, expuesto vía Nginx en puerto 80)

### Servicios

| Servicio | Puerto | Descripción |
|---|---|---|
| web | 80 (host) → 8000 (interno) | Django + Nginx + Gunicorn |
| redis | 6379 | Redis (broker para Celery) |
| celery-worker | - | Worker de Celery (2 concurrencia) |
| celery-beat | - | Programador de tareas Celery |

---

## 11. Comandos Útiles

```bash
# Migraciones
python manage.py migrate
python manage.py createsuperuser

# Estáticos
python manage.py collectstatic

# Sincronizar Hugo (regenera .md desde la DB)
python manage.py sync_hugo

# Sincronizar licitaciones de Mercado Público
python manage.py sync_licitaciones --dias 7
python manage.py sync_licitaciones --dias 30 --ticket TU_TICKET

# Backfill adjudicación desde raw_data (sin API): monto_adjudicado,
# proveedor, oferentes, acta, reclamos BETA
python manage.py rellenar_adjudicacion
python manage.py rellenar_adjudicacion --dry-run
python manage.py rellenar_adjudicacion --codigo 2483-189-LP26

# Descargar límites geográficos de Chile (comunas)
# Solo necesario en primera instalación o para actualizar datos geográficos
python manage.py download_chile_boundaries --source github
python manage.py download_chile_boundaries --source github --clear  # Reemplazar todos

# Desarrollo
python manage.py runserver

# Docker
docker-compose up --build -d
docker-compose exec web python manage.py <comando>
docker-compose logs -f
docker-compose restart web  # Reiniciar solo el servicio web

# Docker (comandos one-off)
docker-compose run --rm web python manage.py <comando>  # Ejecutar sin iniciar el servicio
docker-compose exec web bash -c "<comando>"  # Ejecutar bash en el contenedor
```

---

## 12. Archivos Importantes

| Archivo | Propósito |
|---|---|
| `andeschileong/settings.py` | Configuración principal (DBs, apps, Hugo, colores capas, CARTO_API_KEY) |
| `andeschileong/context_processors.py` | Expone `CARTO_API_KEY` a los templates (tiles Leaflet) |
| `andeschileong/urls.py` | URL routing principal |
| `ciudadespendientes/models.py` | Zone, StravaData, GeoRegionBoundary |
| `ciudadespendientes/views.py` | show_data, color_ride_map, welcome, find |
| `ciudadespendientes/utils.py` | Funciones geo, MongoDB, DeckGL HTML, `get_carto_map_style()` (devuelve **str** URL del estilo Positron con `?key=`; pydeck 0.9.x revienta si `map_style` es dict) |
| `ciudadespendientes/mongodb.py` | Pipelines de agregación MongoDB |
| `ciudadespendientes/classifier.py` | Clasificación de flujos (SECTRA, general) |
| `ciudadespendientes/choices.py` | Constantes: regiones, países, meses, años |
| `ciudadespendientes/admin.py` | Admin con upload ZIP a MongoDB |
| `ciudadespendientes/external_apis.py` | Geocodificación (local first → OSM fallback), reverse geocoding, parse User-Agent |
| `ciudadespendientes/management/commands/download_chile_boundaries.py` | Descarga polígonos comunas Chile |
| `accounts/models.py` | Account, Organization, Permission, RegistrationRequest, AccountActivationToken |
| `accounts/choices.py` | ORGANIZATION_TYPES, ACCESS_SECTIONS, REQUEST_STATUS |
| `accounts/forms.py` | AccountCreationForm, AccountChangeForm, RegistrationRequestForm, RegistrationRequestRejectForm |
| `accounts/views.py` | CustomLoginView, StaffMixin, RegistrationRequest views, ActivateAccountView, ZonesAPIView, RegionsAPIView, ComunasByRegionAPIView, OrganizationsAPIView |
| `accounts/urls.py` | URLs de registro, activación, solicitudes (staff), API zonas |
| `accounts/utils.py` | Función `send_email()` para envío de emails HTML con templates (usa `emails.text_utils.html_to_text()` para la versión texto plano) |
| `templates/email/base_email.html` | Template base para emails HTML (branding Andes Chile ONG). Expone un bloque `{% block head %}` vacío para que cada template cargue sus fuentes y reglas responsive sin afectar a los demás |
| `templates/email/saved_body.html` | Layout compartido de las plantillas guardadas en la base: inyecta `{{ body|safe }}` en `base_email.html` y aporta el kit responsive (`.em-wrap`, `.em-pad`, `.em-title`, `.em-h2`, `.em-btn`) |
| `templates/email/generic.html` | Template genérico para emails (extiende base_email, renderiza message_body con \|safe) |
| `templates/email/refugio_ciclista.html` | **OJO: obsoleto, ya no se usa.** La plantilla del Refugio Ciclista vive ahora en la base como `EmailTemplate` (slug `refugio_ciclista`), sembrada desde `emails/builtins/refugio_ciclista.html`. El archivo quedó como referencia del diseño original (con línea de tiempo y horarios, que se eliminaron). Ver `emails/builtins/refugio_ciclista.html` y `oc_files/README_refugio_ciclista_email.md` |
| `templates/email/welcome.html` | Email de bienvenida con link de activación |
| `templates/email/registration_rejected.html` | Email de rechazo de solicitud |
| `templates/email/new_registration_request.html` | Email de notificación al admin |
| `templates/email/password_reset.html` | Email de restablecimiento de contraseña |
| `templates/email/password_reset_subject.txt` | Asunto del email de reset |
| `templates/accounts/registration_request.html` | Formulario 2 pasos de solicitud (JS) |
| `templates/accounts/registration_request_list.html` | Listado de solicitudes (staff) |
| `templates/accounts/registration_request_detail.html` | Detalle solicitud + aprobar/rechazar |
| `templates/accounts/activate_account.html` | Formulario para establecer contraseña |
| `templates/accounts/activation_complete.html` | Página de éxito de activación |
| `templates/accounts/password_reset_request.html` | Formulario de solicitud de reset |
| `templates/accounts/password_reset_done.html` | Confirmación de envío de correo |
| `templates/accounts/password_reset_confirm.html` | Formulario de nueva contraseña |
| `templates/accounts/password_reset_complete.html` | Confirmación de reset completado |
| `recursos/mediciones/models.py` | Device, TrafficCount |
| `recursos/mediciones/views.py` | API IoT TrafficCountAPIView, DeviceRegisterView, DeviceNameUpdateView |
| `apps/mediciones/models.py` | Device, TrafficCount (totales + `line_x1..line_y2` nullables 0-1 + `*_a_to_b`/`*_b_to_a`; `has_line`, `has_direction_data`, `get_line_dict()`, `get_direction_counts_dict()`) |
| `apps/mediciones/serializers.py` | TrafficCountSerializer (acepta totales planos + `line`/`direction_counts`/`side_names` anidados o planos; valida total == A→B+B→A o deriva; responde totales + `line` + `direction_counts` + `side_names`) |
| `apps/mediciones/admin.py` | Admin Device + TrafficCount (listado con `direction_summary`/`line_summary`, fieldsets Totales/Línea A→B/Dirección A→B/B→A) |
| `apps/mediciones/migrations/0007_trafficcount_bicycle_a_to_b_and_more.py` | Línea + 16 campos direccionales |
| `apps/mediciones/migrations/0008_trafficcount_side_a_name_trafficcount_side_b_name.py` | Nombres de referencia `side_a_name`/`side_b_name` |
| `recursos/mediciones/templates/mediciones/contador.html` | Aplicación de detección YOLO26n + ONNX (fingerprint, reverse geocoding, sync). Línea A/B: `signedDistance` footPoint ±12px, `A->B` −1→+1; overlay con etiquetas de lado A/B + nombres de referencia configurables (⚙️, van en eventos/CSV/`side_names`); sync envía `line` + `direction_counts` + `side_names` (pending dir en `traffic_pending_dir`, se descarta si la línea cambió) |
| `apps/mediciones/templates/mediciones/contador_externo.html` | Contador externo: tabs URL/archivo local (archivo local via `URL.createObjectURL`, HLS `.m3u8` con hls.js CDN + fallback nativo Safari y `destroy()` en `stopCurrentSource()`, `<video crossorigin="anonymous">` + logs CORS, hint MP4/WEBM/HLS/MJPEG sin `watch?v=` — usar `yt-dlp -g`). Misma lógica A/B + etiquetas de lado + sync direccional que `contador.html` |
| `apps/refugio/models.py` | Refugio (edición + folio + publicación + URL e intervalo de revisión), Asistente (clave: RUT), Bicicleta (1→N), Registro (ingreso/salida), **Actualizacion** (bitácora de las revisiones). `Refugio.generar_folios(n)` asigna n folios en una transacción; el correlativo es **global**, no por edición |
| `apps/refugio/migrations/` | Las migraciones del refugio. **OJO:** la regla `*migrations/` del `.gitignore` las deja fuera del repo, así que hay que agregarlas a mano: `git add -f apps/refugio/migrations/*.py` |
| `apps/refugio/templates/refugio/includes/campo.html` | Un campo con su error al lado. El error nombra el campo y el campo queda marcado (`.mc-field--error`) |
| `apps/refugio/validators.py` | `telefono_validator` (E.164) + `normalizar_telefono()` + `es_telefono_valido()` + `motivo_telefono_invalido()` + `es_telefono_dudoso()`. El móvil chileno sin el prefijo 9 (9 dígitos) se normaliza a `+56`. **Acepta números de cualquier país**: lo que se exige es la forma E.164, no que sean chilenos |
| `apps/refugio/refresh.py` | `revisar_inscripciones()`: baja el CSV y procesa **solo las filas que faltan** (parte de `filas_revisadas`), sin tocar las fichas que ya tienen registro en esta edición. **Solo se usa con el refugio en vivo** (`Refugio.en_vivo` = `publicar_en_vivo`) |
| `apps/refugio/tasks.py` | `actualizar_inscripciones_task()` (Celery, nombre `refugio.actualizar_inscripciones`): revisa la hoja con gatillo `periodico`. Se salta si no hay refugio, si no está en vivo, si no hay URL, si el intervalo es 0 o si la última revisión fue hace poco |
| `apps/refugio/schedule.py` | `RitmoRefugio()`: el ritmo de Celery Beat, leído del modelo en cada disparo (`Refugio.intervalo_actualizacion`). Importable desde `settings.py` sin romper el arranque (los modelos se importan dentro de la función) |
| `apps/refugio/search.py` | `filtro_rut()` y `buscar_asistente()`. La búsqueda tolera cualquier forma del RUT: "17095128-K", "17095128", "17.095.128-k", "186043758" (verificador al final) e incluso un verificador equivocado (busca por el cuerpo) |
| `apps/refugio/import_service.py` | Lógica de importación compartida por el comando y el admin. Normaliza RUT/teléfono/marca/modelo; **el correo se actualiza con la edición más reciente, no con el último archivo**; los importados nacen con `hora_ingreso = None` y **sin folio** |
| `apps/refugio/choices.py` | `COLUMNAS` tiene los encabezados **tal como están en la hoja de Google**, no como los muestra la app. Si se renombran, la importación deja de encontrar la columna |
| `apps/refugio/management/commands/importar_inscripciones.py` | `manage.py importar_inscripciones <url\|archivo.csv> [--refugio ID] [--anio N] [--dry-run]`. Acepta el link de Google Sheets (endpoint `gviz`) o un CSV local. Idempotente por RUT |
| `apps/refugio/management/commands/actualizar_inscripciones.py` | `manage.py actualizar_inscripciones [--refugio ID]`. Revisa la hoja desde la consola y muestra el resultado (equivale al botón "Revisar ahora" y a la tarea periódica) |
| `apps/refugio/static/refugio/refugio.css` | CSS del módulo: `.mc-folio` (monoespaciada), `.mc-panel--state`, estados `--present/--left/--registered/--new`, `.mc-vivo` (tarjeta pública) y la sección "LA CONSOLA DE NOCHE" (escala tipográfica propia del módulo, scopingada en `.mc-page--refugio`). **No toca `intranet.css`** |
| `apps/refugio/static/refugio/refugio.js` | Refresco de 60 s de la tarjeta pública. Solo lo público: la consola funciona sin JS a propósito |
| `apps/refugio/templates/refugio/base_refugio.html` | Base del módulo (extiende `intranet_base.html`) + navegación `.mc-nav` de 5 entradas. Agrega la clase `mc-page--refugio`, que es la que activa la escala tipográfica de la consola de noche |
| `apps/refugio/templates/refugio/actualizaciones.html` | La bitácora de las revisiones de la hoja: cuándo, gatillo, resultado, filas, nuevas, duración. Con filtro "solo errores" y botón "Revisar ahora" |
| `hugo_edit/models.py` | Activity, Noticia, Estudio (genera .md y trigger rebuild Hugo via Celery) |
| `hugo_edit/tasks.py` | Tarea Celery `rebuild_hugo()` — ejecuta `hugo --minify` asincrónicamente |
| `hugo_edit/templatetags/split_tags.py` | Filtro personalizado `{% split "," %}` para separar tags en badges |
| `hugo_edit/management/commands/sync_hugo.py` | Comando sync DB → Hugo (actividades, noticias, estudios) |
| `hugo_edit/admin.py` | Admin custom con SimpleMDE |
| `hugo_edit/views.py` | Vistas de la intranet: dashboard (pila de trabajo), listados/formularios/papeleras de actividades, noticias y estudios, y revisión de solicitudes de registro |
| `hugo_edit/static/hugo_edit/intranet.css` | **Sistema visual único de la intranet** (clases `mc-*`). Absorbe el CSS del módulo de correos y el de `accounts.css`. Tokens de color derivados del esquema del sitio |
| `templates/intranet_base.html` | Base común de toda la intranet (`/intranet/*`): CSS de la sección, encabezado, bloques `title`/`subtitle`/`title_icon`/`head_actions`/`content_body`/`extra_head`/`scripts` |
| `hugo_edit/templates/hugo_edit/includes/toolbar.html` | Barra de herramientas de listado: búsqueda y recuento (include reutilizable) |
| `hugo_edit/templates/hugo_edit/includes/pagination.html` | Paginación de listado (include reutilizable, conserva la búsqueda al cambiar de página) |
| `licitaciones/models.py` | Licitacion (monto_estimado + monto_adjudicado/proveedor_adjudicado/n_oferentes/url_acta/n_reclamos BETA; get_monto_principal = adjudicado si adjudicada), SyncLog |
| `licitaciones/views.py` | Dashboard (KPIs año efectivo: total/publicadas/adjudicadas/monto adjudicado + sub estimado), listado, detalle (timeline horizontal 5 hitos dd/mm/yyyy, azul=solo fechas pasadas, + badge cierre + diferencia abreviada), api_stats |
| `licitaciones/urls.py` | URLs de licitaciones |
| `licitaciones/admin.py` | Admin con filtros y acciones |
| `licitaciones/forms.py` | Formulario de filtros (FiltroLicitacionesForm con comuna, región, año, estado) |
| `licitaciones/management/commands/sync_licitaciones.py` | Sync con API Mercado Público |
| `licitaciones/management/commands/rellenar_adjudicacion.py` | Backfill adjudicación desde raw_data (offline) |
| `licitaciones/migrations/0002_adjudicacion.py` | Campos adjudicación + reclamos BETA |
| `licitaciones/templates/licitaciones/` | Templates del dashboard |
| `emails/models.py` | SenderAccount (cuentas remitentes con límite diario), EmailLog (log por destinatario: batch_id, subject, message_body HTML, template_name, template_context, estado), **EmailTemplate** (plantilla reutilizable: name, slug, description, subject_default, body HTML con sintaxis Django, variables JSONField, source_path, is_active) y **RecipientList** (listado de receptores: name, description, recipients JSONField) |
| `emails/tasks.py` | Tareas Celery: `send_batch_task` (envío por lotes con rotación de cuentas y reintentos), `retry_failed_batch`, `cleanup_stale_pending`. El render usa `EmailTemplate` por slug + `template_context`; si no hay plantilla en la base, cae a `render_to_string(template_name)` |
| `emails/rendering.py` | Punto único de render: `render_body()` (motor propio con autoescape), `render_email_html()` (cuerpo + layout `email/saved_body.html`), `get_template()` (resuelve por slug o ruta de archivo) |
| `emails/recipients.py` | `parse_recipient_lines()` (texto pegado → lista de {email, name}; acepta coma o tab, elimina duplicados) y `recipients_to_text()` (inverso) |
| `emails/text_utils.py` | `html_to_text()`: convierte HTML a texto plano descartando `<style>`/`<script>` y decodificando entidades HTML. Sustituye a `strip_tags()`, que no elimina el CSS |
| `emails/forms.py` | `ComposeEmailForm` (destinatarios, **selector de plantilla con campos de variables dinámicos**, asunto, mensaje, etiqueta de lote) y `RecipientListForm` (alta/edición de listados) |
| `emails/views.py` | Vistas de intranet: compose (guarda template + template_context), **email_preview** (render real para la vista previa), **recipient_lists / recipient_list_edit** (CRUD de listados), listado de lotes, detalle con previsualización iframe, reintento de fallidos, cuentas remitentes |
| `emails/builtins/` | Cuerpos semilla de las plantillas (`libre.html`, `refugio_ciclista.html`). Se cargan a la base con `load_builtin_templates`; después el cuerpo se edita desde el admin o la intranet |
| `emails/management/commands/load_builtin_templates.py` | Siembra las plantillas de `emails/builtins/` en la base (get_or_create; `--overwrite` fuerza desde el archivo y pisa ediciones) |
| `hugo_site/config.toml` | Configuración de Hugo |
| `hugo_site/layouts/` | Layouts y partials customizados |
| `hugo_site/content/` | Contenido Markdown del sitio |
| `hugo_site/assets/css/main.css` | CSS custom del sitio |
| `templates/` | Templates Django (base con mapa Leaflet + `?key={{ CARTO_API_KEY }}`, navbar, 404, 403) |
| `Dockerfile` | Configuración de Docker |
| `entrypoint.sh` | Arranque: si recibe comando (compose dev) lo ejecuta en vez del flujo prod — así corre `hugo --watch` + `gunicorn --reload`. Sin comando: sync_hugo → nginx → gunicorn |
| `docker-compose.yml` | Orquestación Docker |
| `requirements.txt` | Dependencias Python |
| `.env` | Variables de entorno |
| `docs/api.md` | Documentación de API para endpoints de tránsito (§3: totales + `line`/`direction_counts` A→B/B→A, curl con/sin dirección) |
| `docs/guia-dispositivos.md` | Guía completa para dispositivos de conteo (§7: convención A/B, signedDistance ±12px, etiquetas overlay, `line: null` = aparición) |

---

## 13. Convención de Botones

El botón estándar del sitio se define en `ciudadespendientes/static/ciudadespendientes/main.css` (línea 128):

| Propiedad | Valor |
|---|---|
| Clase | `class="btn"` |
| Fondo | `white` |
| Borde | `2px solid #2241a8` |
| Texto | `black` |
| Border-radius | `0.375rem` (Bootstrap 5 default) |
| Hover - fondo | `#2241a8` |
| Hover - texto | `white` |

**No usar** `ac-btn-primary` (fondo azul sólido). Usar siempre `class="btn"` para botones principales.

**Excepción intranet/correos:** `log_list.html` usa `btn-primary` (Nuevo envío) y `btn-outline-primary` (eye). El hover blanco se fuerza en `main.css` (bloque "Intranet button hover"): `.btn-primary:hover` y `.btn-outline-primary:hover` (+ hijos `.fa` y variantes `a.btn-...`) con `color:#fff !important` y `background/border-color:#2241a8 !important` para outline-primary. No tocar el estilo de Volver (`btn-outline-secondary`, ya bien).

---

## 14. Sistema visual de la intranet

Toda la intranet (`/intranet/*`) comparte **un solo sistema visual**, definido en
`hugo_edit/static/hugo_edit/intranet.css` (clases `mc-*`), sobre la base
`templates/intranet_base.html`. Antes coexistían tres sistemas (Bootstrap crudo en
`hugo_edit`, `accounts.css` con clases `ac-*`, y el CSS propio del módulo de correos);
ahora hay uno solo.

### Tokens

| Rol | Variable | Valor | Origen |
|---|---|---|---|
| Azul institucional | `--mc-blue` | `#2241a8` | sitio |
| Azul profundo | `--mc-blue-deep` | `#1a3380` | `accounts.css` |
| Azul lavanda | `--mc-blue-wash` | `#eef1fb` | derivación |
| Borde lavanda | `--mc-blue-line` | `#d8def5` | derivación |
| Tinta | `--mc-ink` | `#333` | sitio |
| Gris | `--mc-muted` | `#6b6b6b` | navbar del sitio |
| Verde / rojo / ámbar | `--mc-ok` / `--mc-err` / `--mc-warn` | `#1e7a4d` / `#b3261e` / `#8a6100` | estado |

### Patrones

| Patrón | Clases | Para qué |
|---|---|---|
| Panel | `mc-panel`, `mc-panel__head/body/title/hint` | Contenedor base de todo |
| Encabezado | `mc-head`, `mc-title`, `mc-subtitle`, `mc-title__icon` | Título de página |
| Navegación | `mc-nav`, `mc-nav__link--active` | Secciones del módulo |
| Barra de herramientas | `mc-toolbar`, `mc-toolbar__search` | Búsqueda y recuento en listados |
| Tabla | `mc-table`, `mc-table--stack`, `mc-table__main/sub/actions` | Listados (en móvil se apila) |
| Estado | `mc-status--sent/failed/pending/draft` + `mc-status__dot` | Punto de color en vez de badge |
| Barra de proporción | `mc-split`, `mc-split__seg--sent/failed/pending` | Resultado de un envío en un vistazo |
| Cifra | `mc-figure`, `mc-figure__label` | Números grandes (peso 300) |
| Pila de trabajo | `mc-queue`, `mc-queue__item--todo` | Lo que requiere atención en el dashboard |
| Accesos | `mc-section` | Secciones del sitio en el dashboard |
| Formulario | `mc-input`, `mc-select`, `mc-textarea`, `mc-label`, `mc-help`, `mc-check` | Campos |
| Botón | `mc-btn--primary/ghost/quiet/danger` | Acciones |
| Estado vacío | `mc-empty`, `mc-empty__icon/title/text` | Cuando no hay nada que mostrar |

### Módulo Refugio Ciclista: clases propias

`intranet.css` es el sistema compartido y **no se toca**. Lo que el módulo
`apps.refugio` necesita de más vive en
`apps/refugio/static/refugio/refugio.css`, con los mismos tokens:

| Clase | Para qué |
|---|---|
| `mc-folio` | El folio (`REF-2026-0042`) en monoespaciada con tracking: se dicta por radio, tiene que distinguirse de un nombre |
| `mc-panel--state--present/left/inscrito/new` | Borde izquierdo de color en la ficha de una persona |
| `mc-status--present/left/inscrito/new` | Los cuatro estados de una persona en el refugio (el punto de color ya existía) |
| `mc-registro__grupo/__acciones/__folio` | La pantalla de campo: grupos, acciones y el folio que se asignará |
| `mc-vivo` | La tarjeta pública de ocupación en `/recursos/` (define sus propios tokens, porque esa página no carga `intranet.css`) |
| `mc-page--refugio` | La clase que activa la escala de la consola de noche (la letra más grande). Va en el contenedor de la página, no en un elemento suelto |
| `mc-refresco__linea/__cuenta/__item/__nota` | El panel "Cómo cuadran las cuentas", que arma el JavaScript de la pantalla de ingreso |

La clave de estado es la de `choices.ESTADO`: `presente`, `retirada`,
`inscrito`, `nuevo`. El CSS debe usar esos nombres, no otros.

### La pantalla de ingreso: una sola lectura

Los datos de la persona se muestran **una sola vez**: en la tarjeta de
arriba (RUT, correo, teléfono, cómo se enteró). El panel "Persona" de abajo
solo tiene los campos editables, que aparecen al pedir la edición (o
solos, si hay un error). Repetir los datos en los dos lados era ruido: el
volunteer leía lo mismo dos veces.

La bicicleta elegida se muestra **en el mismo formato que la persona**
(marca, modelo y color en una ficha `.mc-facts`), para que el volunteer
compare sin cambiar de lectura. Los datos de cada opción viajan en los
atributos `data-marca`, `data-modelo` y `data-color` del radio (los pone
`BicicletaRadio`, en `forms.py`), y el JavaScript arma la ficha.

La bicicleta se preselecciona cuando no hay nada que decidir: una sola
bicicleta → esa; ninguna → "otra bicicleta (escribir)". Con dos o más no se
preselecciona ninguna: la elección es del volunteer.

### El folio

El folio es **letra + número**: "T001", o "T-001" si el prefijo trae el guion
(es el prefijo tal cual, sin separador aparte). Sale de
`Refugio.prefijo_folio` + `Refugio.ancho_folio`.

**El folio se genera en el ingreso, no en la importación.** El folio
identifica a la persona dentro del recinto, así que se entrega cuando cruza
la puerta. Los registros importados nacen con `codigo` en NULL: un inscrito
que todavía no llegó no tiene folio, y no gasta número.

El correlativo es **global, no por edición**: si dos ediciones usaran el
mismo prefijo, los folios se repetirían. Por eso `generar_folios` compara
siempre con el folio más alto de la base (`Registro.numero_folio`), no solo
con el de la edición.

La edición 2026 viene con la migración `0003_reformatea_folios`, que pasó
los folios de "REF-2026-0001" a "T001", y `0004_saca_casillero_y_folio_en_el_ingreso`,
que los borra (quedan para el ingreso) y saca el campo `casillero`.

### El buscador no busca por nombre

En el ingreso/salida y en los listados se busca por **folio, RUT o correo**.
No por nombre: el nombre se escribe de varias formas ("Johanna lissette Diaz
Gonzalez" y "Johanna lissette Diaz gonzalez" son la misma persona) y da
resultados que no son.

El folio se busca por los dígitos, así que "T001", "T-001" y "t001" encuentran
lo mismo. El R.U.T. con la K final también: la búsqueda no distingue
mayúsculas de minúsculas (en la base, `icontains` no lo hace).

### Una estancia por ingreso

Una persona puede entrar y salir varias veces en la misma noche. Cada
estancia es **su propio registro**, con su folio y sus horas, y el anterior
se conserva: el historial de la ficha muestra todas las pasadas.

Al ingresar, el registro que se usa es el **pendiente** (el que importó el
formulario, sin `hora_ingreso`); si no hay ninguno, se crea uno nuevo. Un
registro abierto bloquea el ingreso: si la persona ya está dentro, se avisa.

Los contadores del refugio cuentan **personas**, no estancias
(`presentes`, `ingresados`, `retirados`, `inscritos` usan `distinct` sobre
el asistente). `Refugio.estancias` cuenta las pasadas.

### La barra vertical del nav

El enlace activo del nav se adelanta 1px (`margin-bottom: -1px`) para que su
borde de 2px tape el borde del nav. Ese desborde, con `overflow-x: auto`,
sacaba una barra de scroll vertical de 1px en **todos** los módulos (correos,
hugo_edit, refugio). Por eso `.mc-nav` lleva `overflow-y: hidden`: el
desborde se recorta en vez de desplazarse, y el scroll horizontal (que sí
hace falta en pantallas angostas) sigue funcionando.

### Los prefijos de los formularios

**El formulario que se dibuja y el que se valida tienen que usar el mismo
prefijo.** Si el GET dibuja `AsistenteForm()` (campos `first_name`) y el POST
valida `AsistenteForm(request.POST, prefix='persona')` (campos
`persona-first_name`), el navegador manda un campo que la vista no encuentra:
el POST se cae siempre en validación y **no pasa nada, sin error visible**
(el formulario vuelve a dibujarse como si nada).

En la pantalla de ingreso los prefijos son: `persona` (la ficha),
`registro` (la bicicleta) y `bici` (la bicicleta nueva). `_contexto()` los
fija, y el POST usa los mismos.

Relacionado: cuando un POST falla por validación, la pantalla tiene que
**dejar visible el bloque con el error**. Si el bloque de edición se dibuja
oculto (lo hace el JS al abrirlo) y el error vive adentro, el error queda
escondido y de nuevo parece que no pasó nada. Por eso `_contexto()` lleva
`mostrar_edicion`.

### La salida se registra desde la ficha del registro

La salida **no** tiene pantalla propia. El flujo es:

1. En la sección **Registros**, se busca el folio.
2. Se abre la ficha del registro (`/intranet/refugio/registros/<pk>/`): ahí se ve
   la persona (nombre, RUT, correo, teléfono) y su bicicleta (marca, modelo,
   color), con las horas de ingreso y salida.
3. Recién ahí se pulsa "Registrar salida".

La pantalla de ingreso (ingresar) **no** registra salidas: si la persona ya
tiene un ingreso abierto, muestra el folio y un enlace a su ficha.

Esto es por la recepción: a la hora de salir hay que confirmar que el folio es
de la persona correcta antes de anotar que se fue.

### Los avisos de mensaje

Django produce las etiquetas `info`, `success`, `warning` y `error`. El sistema
visual tiene `--info`, `--error` y `--ok`, así que:
- `success` se mapea a `--ok` (lo hace `refugio/includes/alerta.html`).
- `--warning` se agregó al CSS compartido: sin él, el aviso salía sin fondo.

### Quién ve qué

| | Staff | Acceso de refugio | Superusuario |
|---|---|---|---|
| Portada de la intranet | toda | solo la sección del refugio | toda |
| Módulo del refugio | sí | sí | sí |
| Los otros módulos (correos, hugo_edit) | sí | no | sí |
| Sección "Refugios" (folio, cupos, publicación) e importación | no | no | sí |

`ShelterMixin` (en `accounts/views.py`) deja entrar al staff y a los de refugio;
`SuperuserMixin` deja solo al superusuario. La sección "Refugios" desaparece del
nav y de la portada del módulo para los que no son superusuario, y sus vistas
redirigen.

### El teléfono se revisa al ingresar

El teléfono es el único canal para avisarle a alguien cuando su bicicleta
esté lista, así que se revisa **al ingresar**, sobre lo que está guardado (que
puede venir de la importación o de una edición en el momento):

- **Vacío, no cumple el estándar, o dudoso** → el ingreso **no se registra**.
  Es bloqueante: el teléfono es el único canal para avisarle a alguien
  cuando su bicicleta esté lista. La pantalla abre el bloque de edición con
  el campo marcado y el motivo a la vista, para corregirlo ahí mismo.

  Corregir el número y volver a confirmar el ingreso lo registra. La marca
  de "dudoso" se recalcula desde lo que la persona escribió: si alguien está
  en la pantalla y el número está a la vista, lo que hizo fue confirmarlo.

`es_telefono_valido()` acepta **números de cualquier país**: lo que se exige
es la forma E.164 (+, código de país, número de 8 a 15 cifras), no que sean
chilenos. Para Chile se es más estricto: 9 cifras después del 56 (móvil) u 8
(fijo con área 2x o 3x).

El código de país no se puede leer con una expresión regular: "+569…" puede
ser Chile (56) con el 9 del móvil o un país de tres cifras. Se resuelve
probando Chile primero.

`Asistente.telefono_problema` devuelve el motivo en palabras; es lo que
muestra la pantalla.

### El folio nunca se repite

Varias personas pueden estar registrando ingresos al mismo tiempo (en la
puerta del refugio hay más de un电脑上). La unicidad está garantizada por
**tres cosas a la vez**:

1. **Bloqueo de fila.** `Refugio.generar_folios()` bloquea **todas** las
   ediciones del refugio con `select_for_update()`, siempre en orden por id.
   Como el correlativo es global, dos ediciones asignando folios al mismo
   tiempo se serializan igual. Sin este bloqueo, dos personas leerían el
   mismo correlativo y sacarían el mismo folio.
2. **Restricción `unique` en la base.** `Registro.codigo` es unique, y el
   índice existe (`refugio_registro_codigo_key`). Aunque la lógica fallara,
   la base no acepta dos registros con el mismo folio: el ingreso se cae
   con un error en vez de duplicarlo.
3. **Bloqueo del registro.** `Registro.registrar_ingreso()` bloquea el
   registro **antes** que el refugio (siempre en ese orden, para no
   deadlockear). Si dos personas registran a la misma persona a la vez, la
   segunda ve que la estancia ya está abierta y **no gasta un folio al
   aire**.

Verificado con pruebas de concurrencia real contra la base remota
(`oc_files/prueba_concurrencia_folio.py` y `prueba_misma_persona.py`):
8 ingresos simultáneos → 8 folios distintos y sin huecos; 4 registros
simultáneos de la misma persona → 1 sola estancia y 1 solo folio.

### Las cuentas tienen que cerrar

El archivo y la base **no dan el mismo número**, y no es un error:

- **298 filas** en el formulario
- **2** filas sin RUT legible → no se importan (la persona queda sin ficha)
- **1** RUT repetido → la misma persona en dos filas (dos correos)
- = **295 personas** del formulario
- **+1** ficha que llegó directo a la recepción, sin inscripción previa
- = **296 fichas** en la base

Por eso el botón "Actualizar" devuelve el desglose y la pantalla muestra
**"295 personas del formulario y 1 que llegaron directo a la recepción = 296
fichas en la base"**, con el detalle de las que no se pudieron importar (con su
RUT tal como lo escribieron) y de las que vinieron duplicadas.

`Refugio.rut_sin_leger` y `Refugio.rut_repetidos` guardan esas anomalías: son
un hecho de la última importación, y tienen que poder mostrarse aunque no se
vuelva a importar.

### La revisión de las inscripciones

La revisión la hace el **servidor**, no el navegador: la baja el modelo
(`Refugio.actualizar()`), que la deja anotada en la bitácora
(`Actualizacion`). La pantalla de ingreso ya no baja la hoja: solo
pregunta cómo va, que es barato (`/intranet/refugio/estado-actualizacion/`).

El ritmo lo marca el modelo: `Refugio.intervalo_actualizacion` (en
segundos, 60 por omisión, 0 desactiva la revisión automática). Celery Beat
lo lee en cada disparo (`apps/refugio/schedule.py`, la clase `RitmoRefugio`),
así que cambiarlo en el admin surte efecto en el siguiente disparo, sin
reiniciar nada.

**El intervalo solo vale con la publicación en tiempo real encendida.**
`Refugio.en_vivo` es exactamente eso (`publicar_en_vivo`): es la bandera que
el staff enciende cuando empieza la noche del refugio. Con la bandera
apagada no se revisa nada: ni la tarea ni el ritmo (el beat pregunta cada
minuto y la tarea se sale sin hacer nada). El botón "Revisar ahora" sí
funciona siempre: es una acción explícita del staff.

La revisión es barata cuando no hay nada nuevo: baja el CSV, cuenta las filas
y compara con `Refugio.filas_revisadas`. Si no grew, no importa nada
(1 s contra los 6 s de una importación completa).

`Refugio.url_inscripciones` es el link de la hoja de Google Sheets (o la ruta
del CSV). Lo deja anotado la propia importación, así que el comando de
management también lo guarda. **OJO:** el campo se llama `url_inscripciones`
(antes `fuente_inscripciones`, renombrado en la migración 0009 con
`RenameField`, sin perder los datos).

### El cursor de filas: lo que ya se revisó no se vuelve a escribir

`Refugio.filas_revisadas` (antes `inscripciones_importadas`, renombrado en
la migración 0010) es **hasta qué fila de la hoja se llegó**. La revisión
parte de la fila siguiente:

- las filas viejas no se leen, así que **las fichas que ya existen no se
  actualizan**: si el volunteer corrigió un teléfono en recepción, la hoja
  no lo pisa;
- el corte es por **registro de esta edición**, no por ficha: alguien que
  vino en 2023 y se reinscribió en 2026 tiene ficha vieja, pero su
  inscripción de 2026 hay que crearla igual. Lo que se salta es la persona
  que ya tiene un registro en este refugio.

Si la hoja se acorta (alguien borró filas), la revisión avisa y no procesa
nada: reprocesar podría volver a escribir fichas que ya están. Para
rehacerlo a mano está la pantalla de importación, con la casilla
**"Reprocesar toda la hoja"** (y el comando, con `--todo`).

`importar_inscripciones()` tiene los tres parámetros que lo controlan:
`filas` (las filas ya leídas, para no bajar la hoja dos veces),
`solo_nuevas` (no tocar lo que ya tiene registro en esta edición) y
`marcar_revisadas` (si se mueve el cursor).

### La bitácora de las revisiones

Cada intento de revisar la hoja deja una fila en `Actualizacion`: el
gatillo (`periodico` o `manual`), la hora, si salió bien, el mensaje, el
error, cuántas filas tenía la hoja, cuántas personas nuevas se importaron y
cuánto tardó. Sin esto, una revisión que viene fallando hace rato es
indistinguible de una que nunca corrió.

- `/intranet/refugio/actualizaciones/` la muestra (con filtro "solo errores").
- La portada del módulo muestra la última revisión y avisa si falló.
- El admin la deja en solo lectura.

La bitácora **no crece sin parar**: `Refugio.limpiar_bitacora()` deja las
últimas 200 revisiones de cada edición (con el refugio en vivo se anota una
por minuto).

Los dos gatillos:

| | Quién lo pide | Cómo se marca |
|---|---|---|
| `periodico` | la tarea de Celery (`refugio.actualizar_inscripciones`) | automático, cada `intervalo_actualizacion` segundos |
| `manual` | el botón "Revisar hoja" / "Revisar ahora" | a mano, en el momento |

El comando `python manage.py actualizar_inscripciones` hace lo mismo desde
la consola (para probar la URL antes de dejar que corra sola).

### La consola de noche

El módulo del refugio tiene **su propia escala tipográfica**, más grande que
la del resto de la intranet: se usa de noche, de pie, con la fila de gente
esperando. Vive en `apps/refugio/static/refugio/refugio.css`, en la sección
"LA CONSOLA DE NOCHE", y va scopingada en `.mc-page--refugio` (la clase que
agrega `base_refugio.html`): **`intranet.css` no se toca**.

| Qué | Tamaño |
|---|---|
| Título de la página | 2,1 rem |
| Títulos de panel | 1,2 rem |
| Valores de los campos | 1,05 rem |
| Texto corriente | 1,02 rem |
| Dato de una ficha (`.mc-facts__row`) | 1,12 rem |
| Texto secundario | 0,94 rem |
| Lo mínimo (etiquetas) | 0,86 rem |

Además: el gris de los textos secundarios se oscurece (`--mc-muted: #5c5c5c`,
7:1 sobre blanco en vez de 5,3:1), los botones y campos miden 48 px de alto
por ombre, y las casillas y radios crecen.

**Los campos de los formularios necesitan la clase `mc-input`**: sin ella
salen con el tamaño del navegador (chicos y con la letra menuda). La pone
`_estilo_campos()` en `apps/refugio/forms.py`, que se llama en el `__init__`
de cada formulario del módulo.

### Quién ve qué

La **edición del refugio** (folio, cupos, publicación) es solo del
superusuario: el staff ve el módulo pero no los botones de editar. El gate
está en los templates (`{% if request.user.is_superuser %}`), no en las
vistas: es una cuestión de qué se muestra, no de qué se puede hacer.

### Reglas

1. **Una sola fuente de verdad.** Todo lo nuevo en la intranet usa clases `mc-*`. No
   introducir `card`, `btn-outline-secondary` ni estilos inline: la coherencia entre
   módulos depende de que el vocabulary sea el mismo.
2. **Las pantallas públicas no se tocan.** `templates/accounts/*.html` (login, registro,
   recuperación de contraseña) son el cara a cara con quien pide cuenta: mantienen su
   propio lenguaje y su mapa. Solo cambian si hay una razón de negocio para ello.
3. **El dashboard ordena por urgencia, no por módulo.** Lo que requiere atención va
   arriba (`.mc-queue`), con borde ámbar si hay algo pendiente; las secciones, abajo.
4. **Las acciones llevan texto**, no solo iconos. Un botón sin etiqueta obliga a
   adivinar.
5. **La vista previa es real.** `/intranet/correos/vista-previa/` usa el mismo render que
   el envío: lo que se ve antes de mandar es lo que se manda.

---

## 15. Plantillas de correo y listados de receptores

Las plantillas de correo para envíos masivos viven en la base (`EmailTemplate`), no como
archivos. Se editan desde el admin de Django o desde la intranet, de modo que agregar un
evento nuevo no requiere código.

### Anatomía de una plantilla

| Campo | Para qué sirve |
|---|---|
| `name` | Nombre visible en el selector del formulario de envío |
| `slug` | Identificador único; es lo que guarda `EmailLog.template_name` |
| `description` | Se muestra bajo el selector para orientar al staff |
| `subject_default` | Asunto prellenado en el formulario (editable) |
| `body` | HTML con sintaxis de plantilla Django (`{{ variable }}`, `{% if %}`) |
| `variables` | JSONField: declaración de los campos que pide el formulario |
| `source_path` | Archivo del que se sembró (informativo) |
| `is_active` | Si aparece en el selector |

Cada variable se declara así:

```json
{
  "name": "year",
  "label": "Año",
  "type": "number",
  "required": true,
  "default": 2026,
  "help_text": "Texto de ayuda bajo el campo"
}
```

Tipos admitidos: `text`, `textarea`, `number`, `url`, `lines` (un valor por línea; se
convierte en lista al renderizar).

### Flujo de una plantilla

1. El staff elige la plantilla en `/intranet/correos/nuevo/`. El formulario crea los
   campos de variables en el momento (`ComposeEmailForm.__init__`), con el slug como
   prefijo interno (`{slug}__{variable}`) para que dos plantillas puedan usar el mismo
   nombre de variable sin chocar.
2. La vista guarda `template_name` (slug) y `template_context` (JSON con los valores) en
   cada `EmailLog` del lote. Con eso el envío queda auditable: se sabe con qué variables
   se mandó.
3. `emails/tasks.py` renderiza con `render_email_html(template, context)`, que combina el
   contexto guardado con `subject` y `message`.
4. La vista previa (`/intranet/correos/vista-previa/`) usa exactamente el mismo render, así
   que lo que se ve antes de enviar es lo que se envía.

### Semilla desde archivos

Los archivos de `emails/builtins/` son la semilla inicial de las plantillas built-in:

```bash
python manage.py load_builtin_templates              # crea si no existe
python manage.py load_builtin_templates --overwrite  # fuerza desde el archivo
```

Sin `--overwrite`, las ediciones hechas desde el admin o la intranet se conservan: **la
base es la fuente autoritativa** y el archivo es solo el punto de partida. Con
`--overwrite` se pisa el cuerpo con el del archivo.

### Listados de receptores

`RecipientList` guarda listas reutilizables (`recipients`: lista de `{email, name}`). Se
gestionan en `/intranet/correos/receptores/` y se eligen como destinatario en el compose
(opción "Listado de receptores guardado"). El texto pegado acepta `correo@x.cl`,
`correo@x.cl, Nombre` o `correo@x.cl<TAB>Nombre`; los duplicados se eliminan por correo.

### Plantillas de archivo (transaccionales)

`email/generic.html`, `email/welcome.html`, `email/password_reset.html` y el resto siguen
siendo archivos y se usan con `accounts/utils.send_email()`. El app de correos solo usa
`EmailTemplate` cuando el `template_name` de un log coincide con un slug existente; si no,
cae a `render_to_string(template_name)`.

---

## 16. Constantes de Configuración

### Capas de colores (DeckGL)

```python
LAYERS = {
    'green':  {'color': '[0, 128, 0, 150]',   'width': 3, 'label': 'Flujo bajo'},
    'orange': {'color': '[255, 165, 0, 190]', 'width': 5, 'label': 'Flujo medio'},
    'red':    {'color': '[255, 0, 0, 210]',   'width': 5, 'label': 'Flujo alto'}
}
```

### Años disponibles

```python
ALLOWED_YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025]
```

### Zonas (choices.py)

- **Tipos:** País, Comuna, Zona Regional, Particular
- **Países:** Chile, Argentina
- **Meses:** Enero-Diciembre + "Todo el año"
- **Regiones Chile:** Arica y Parinacota → Magallanes (16 regiones)
- **Regiones Argentina:** Buenos Aires, Tucumán, Santa Fe

---

## 17. Bucket de archivos (Railway) y proxy

El proyecto tiene un **bucket de Railway** (`andeschileong-media`, nombre S3 real
`andeschileong-media-tj5u4b`, región `sjc`, entorno `production`) que es el **espejo de
`hugo_site/static/`**, con las claves en el prefijo `site/`:

```
clave = site/<ruta relativa a hugo_site/static/>
```

Ejemplos: `site/img/actividades/2026/refugio2026.jpeg`, `site/docs/2022/puntoprensa.pdf`,
`site/img/favicon.ico`.

### El proxy (`apps/bucket`)

El bucket es **privado** (no hay URLs públicas) y el HTML de Hugo queda horneado en el build,
así que no puede llevar URLs firmadas (expiran). La solución es un proxy en Django:

| URL pública | Clave en el bucket | Quién lo sirve |
|---|---|---|
| `/img/<ruta>` | `site/img/<ruta>` | `apps.bucket.views.archivo` |
| `/docs/<ruta>` | `site/docs/<ruta>` | ídem |
| `/estudios/<ruta>` | `site/estudios/<ruta>` | ídem |

- El proxy firma la petición (SigV4) con `boto3`, responde en streaming y respeta `Range`
  (para buscar en los PDF) y `If-None-Match` (responde 304 sin bajar el archivo).
- **nginx no necesita cambios**: su `try_files $uri $uri/ @django` cae al proxy cuando el
  archivo no está en el disco.
- La ruta que llega a Django ya viene decodificada (gunicorn decodifica `PATH_INFO` según
  PEP 3333), y boto3 percent-encoda la clave al armar la petición. Por eso funciona con los
  nombres acentuados (`índice3.jpeg`) y con los que tienen espacios (`DNSA GORE.pdf`).
- Configuración: `settings.py` (`BUCKET_NAME`, `BUCKET_ENDPOINT`, `BUCKET_REGION`,
  `BUCKET_ADDRESSING_STYLE`), que leen del entorno.

### Estado actual

- **222 objetos** en el bucket (221 del repo + el favicon), verificados contra el inventario.
- Los servicios `andeschileong-v2` y `Celery worker` tienen las variables `AWS_ACCESS_KEY_ID`,
  `AWS_SECRET_ACCESS_KEY`, `AWS_S3_ENDPOINT_URL`, `AWS_S3_REGION_NAME` y
  `AWS_STORAGE_BUCKET_NAME`, todas como **referencias** al bucket
  (`${{andeschileong-media.ACCESS_KEY_ID}}`, etc.). Cambiar las credenciales del bucket no
  obliga a tocar el repo.
- Del repo se borró el **carril A** (los archivos referenciados por nombre, 86 archivos): ahora
  los sirve el proxy. El **carril B** (las carpetas de galería) sigue en el repo, porque
  `readDir` los lee del disco.
- `hugo_site/static` quedó con 135 archivos (134 de galería + `andes_logo_bco.png`).

### El emulador local

`docker-compose.dev.yml` levanta un **RustFS** (servidor de objetos compatible con S3) en el
servicio `bucket`, con los mismos 221 objetos. Las variables `AWS_*` del `web` y del
`celery-worker` apuntan a `http://bucket:9000`. Para hablar contra el bucket de verdad, sacar
esas cinco variables del compose.

Consola del emulador: <http://localhost:9001> (`andeschileong` / `andeschileong-local`).

### Cómo se sube y se verifica

```bash
# credenciales (no se imprimen)
railway bucket credentials --bucket andeschileong-media --json > /tmp/creds.json

# subida (la clave = site/<ruta>)
aws s3 sync hugo_site/static s3://<bucket>/site/ \
  --endpoint-url https://t3.storageapi.dev --exclude ".DS_Store" --no-progress

# contra el emulador local
aws s3 sync hugo_site/static s3://andeschileong-media/site/ \
  --endpoint-url http://localhost:9000 --exclude ".DS_Store" --no-progress
```

El bucket es **privado**: hay que firmar cada petición. El egress **desde** el bucket es gratis;
el del servicio, no.

### Advertencia: las galerías leen el disco

Los shortcodes `hugo_site/layouts/shortcodes/gallery.html` y `videogallery.html` usan
`readDir (print "/static" $dir)` sobre el **sistema de archivos**, no sobre el bucket. Por eso
**las carpetas de galería no se pueden borrar del repo** hasta que el rebuild de Hugo se
ejecute en el contenedor web y sincronice antes las imágenes desde el bucket.

Y si `gallery_dir` apunta a una carpeta que no existe, **el build de Hugo falla entero**
(`error calling readDir`), no solo la galería: el sitio se queda sin actividades, noticias ni
estudios. La ruta se comprueba contra `hugo_site/static/` antes de publicar.

### Archivos de apoyo (en `oc_files/`)

- `prueba_proxy.py` → prueba del proxy (200, `Range`, 304, 404, acentos, espacios). Corre
  contra el emulador o contra el bucket real, según las variables del entorno.
- `guia_pruebas_bucket.md` → cómo levantar el emulador, correr las pruebas y probar a mano
  con curl (incluye la prueba de fuego: subir una imagen y verla sin redeploy).
- `fase0_inventario/inventario.py` → inventariar los archivos y cruzar todas las rutas
  referenciadas (layouts, contenido y base de datos). Genera `inventario_static.csv`,
  `referencias.csv`, `faltantes.txt`, `galerias.txt` y `huerfanos.txt`.
- `fase0_inventario/regenerar_md.py` → regenerar los `.md` locales desde la base. Los que
  genera el contenedor Docker son de `root` y no se pueden sobrescribir: hay que desvincularlos
  antes.
- `fase0_inventario/informe_fase0.md` → el análisis completo y las decisiones tomadas.
