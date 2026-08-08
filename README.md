# Descarga y Procesamiento de Landsat 8 C2 L1 — Reflectancia TOA

![Version](https://img.shields.io/badge/version-v1.0.0--validation-orange)
![GEE](https://img.shields.io/badge/Google%20Earth%20Engine-4285F4?logo=google-earth&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)
![Colab](https://img.shields.io/badge/Google%20Colab-F9AB00?logo=google-colab&logoColor=white)

---

## ⚠️ Aviso Importante — Estado del Proyecto

> ⚠️ **AVISO:** Este repositorio y sus scripts se encuentran actualmente en **fase de validación técnica, calibración y ajuste**. No se garantiza su estabilidad para entornos de producción. Los resultados generados deben ser verificados de forma independiente antes de su uso en la toma de decisiones.

---

## 📖 Descripción

Pipeline completo de teledetección para el procesamiento de imágenes **Landsat 8 Collection 2 Level 1** (`LANDSAT/LC08/C02/T1`) en Google Earth Engine (GEE) a través de la API de Python, ejecutable desde Google Colab.

### ¿Qué problema resuelve?

Automatiza el flujo de trabajo de descarga, preprocesamiento y derivación de productos espectrales a partir de imágenes Landsat 8, incluyendo:

- **Escalado a Reflectancia TOA** per-band utilizando coeficientes de calibración embebidos en los metadatos.
- **Enmascaramiento de nubes y sombras** mediante la banda QA_PIXEL (algoritmo CFMask).
- **Cálculo de 7 índices espectrales** a 30 m: NDVI, NDWI, SAVI, PVI, MSI, EVI y NDBI.
- **Pan-sharpening HSV** que fusiona las bandas RGB (30 m) con la banda pancromática B8 (15 m).
- **Remuestreo bicúbico** de bandas NIR/SWIR a 15 m y generación de un Layer Stack completo de 6 bandas a 15 m.
- **Visualización interactiva** con `geemap` (Leaflet) y **exportación batch** de 10 productos GeoTIFF a Google Drive.

### Caso de uso

Análisis multitemporal de coberturas terrestres, monitoreo de vegetación, estrés hídrico, detección de superficies construidas y preparación de insumos para clasificación supervisada/no supervisada en zonas tropicales de Colombia.

---

## ⚙️ Prerrequisitos

| Requisito | Detalle |
|---|---|
| **Cuenta GEE** | Registrada y aprobada en [earthengine.google.com](https://earthengine.google.com/) |
| **Proyecto GCP** | Un `project_id` válido de Google Cloud Platform vinculado a Earth Engine |
| **Google Colab** | Entorno recomendado (incluye autenticación OAuth integrada) |
| **Python** | >= 3.9 |
| **earthengine-api** | >= 0.1.370 |
| **geemap** | >= 0.30.0 |

---

## 🚀 Instrucciones de Uso

### Ejecución en Google Colab (Recomendado)

1. **Clonar o descargar** el repositorio:
   ```bash
   git clone https://github.com/TU_USUARIO/gee-landsat8-toa-toolkit.git
   ```

2. **Abrir el script** `gee_landsat8_toa_toolkit.py` en Google Colab:
   - Subir el archivo manualmente, o
   - Usar el enlace directo desde GitHub: `File → Open Notebook → GitHub`

3. **Configurar credenciales** antes de ejecutar:
   - Buscar `YOUR_GCP_PROJECT_ID` en el código y reemplazarlo con tu `project_id` de Google Cloud.
   - Ajustar las coordenadas del AOI (`AOI_COORDS`) si deseas otra zona de estudio.
   - Modificar `START_DATE`, `END_DATE` y `MAX_CLOUD_COVER` según tus criterios temporales.

4. **Ejecutar las celdas** secuencialmente (`Runtime → Run all`).

5. **Monitorear las exportaciones** en la pestaña Tasks de GEE o en la salida del notebook.

6. **Verificar los resultados** en la carpeta `GEE_Exports` de tu Google Drive.

---

## 🗺️ Entradas y Salidas

### Inputs

| Tipo | Descripción | Valor por defecto |
|---|---|---|
| Colección GEE | `LANDSAT/LC08/C02/T1` (Level 1) | — |
| AOI | Polígono rectangular (coordenadas WGS84) | Norte de Colombia (~Barranquilla) |
| Rango temporal | Filtro `.filterDate()` | `2024-02-01` a `2024-08-30` |
| Nubosidad máx. | Propiedad `CLOUD_COVER` | < 20% |

### Outputs (10 productos GeoTIFF exportados a Google Drive)

| # | Producto | Resolución | Bandas |
|---|---|---|---|
| 1 | Layer Stack multiespectral | 30 m | B2, B3, B4, B5, B6, B7 |
| 2 | NDVI | 30 m | 1 banda |
| 3 | NDWI (McFeeters) | 30 m | 1 banda |
| 4 | SAVI (L=0.25) | 30 m | 1 banda |
| 5 | PVI (a=1.0, b=0.1) | 30 m | 1 banda |
| 6 | MSI | 30 m | 1 banda |
| 7 | EVI | 30 m | 1 banda |
| 8 | NDBI | 30 m | 1 banda |
| 9 | Pan-Sharpened RGB | 15 m | B4, B3, B2 (sharp) |
| 10 | Layer Stack completo | 15 m | B2, B3, B4, B5, B6, B7 |

Adicionalmente se genera un **mapa interactivo** (geemap/Leaflet) con las 10 capas superpuestas y control de visibilidad.

---

## 🔄 Diagrama de Flujo del Pipeline

```mermaid
flowchart TD
    subgraph Configuracion["Bloque 0: Configuración del Entorno"]
        A0(["Autenticación GEE + Montaje Drive"])
    end

    subgraph Parametros["Bloque 1: Parámetros de Entrada"]
        A1(["AOI (Polígono WGS84)"])
        A2(["Filtros: Fechas, Nubosidad"])
        A3(["Config Exportación: CRS, Carpeta"])
    end

    subgraph Adquisicion["Bloque 3: Adquisición y Preprocesamiento"]
        B1["Cargar LANDSAT/LC08/C02/T1"]
        B2["filterBounds + filterDate + CLOUD_COVER"]
        B3{{"¿Escenas disponibles?"}}
        B4["Seleccionar imagen más reciente"]
        B5["apply_toa_scale_factors_l8"]
        B6["mask_l8_clouds (QA_PIXEL)"]
        B7["Clip al AOI"]
    end

    subgraph Proc30m["Bloque 4: Procesamiento a 30 m"]
        C0["Layer Stack B2-B7 (30 m)"]
        C1["NDVI = (B5-B4)/(B5+B4)"]
        C2["NDWI = (B3-B5)/(B3+B5)"]
        C3["SAVI (L=0.25)"]
        C4["PVI (a=1.0, b=0.1)"]
        C5["MSI = B6/B5"]
        C6["EVI (G=2.5)"]
        C7["NDBI = (B6-B5)/(B6+B5)"]
    end

    subgraph Proc15m["Bloque 5: Pan-Sharpening a 15 m"]
        D1["Seleccionar RGB (B4,B3,B2) + PAN (B8)"]
        D2["RGB → HSV"]
        D3["Reemplazar Value por B8 (15 m)"]
        D4["HSV → RGB (Pan-Sharpened)"]
        D5["Remuestreo bicúbico B5,B6,B7 a 15 m"]
        D6["Layer Stack 6 bandas a 15 m"]
    end

    subgraph Visualizacion["Bloque 6: Visualización"]
        E1(("Mapa Interactivo geemap"))
    end

    subgraph Exportacion["Bloque 7: Exportación a Google Drive"]
        F1{{"10 GeoTIFFs a Drive"}}
    end

    A0 --> A1 & A2 & A3
    A1 & A2 & A3 --> B1
    B1 --> B2 --> B3
    B3 -- "Sí" --> B4
    B3 -- "No" --> ERR["⛔ Raise Exception"]
    B4 --> B5 --> B6 --> B7

    B7 --> C0
    C0 --> C1 & C2 & C3 & C4 & C5 & C6 & C7

    B7 --> D1
    D1 --> D2 --> D3 --> D4
    D4 --> D5 --> D6

    C0 & C1 & C2 & C3 & C4 & C5 & C6 & C7 --> E1
    D4 & D6 --> E1

    C0 & C1 & C2 & C3 & C4 & C5 & C6 & C7 --> F1
    D4 & D6 --> F1
```

---

## 📚 Fuentes de Datos y Citación

### Colección Principal

| Atributo | Valor |
|---|---|
| **Nombre del Producto** | USGS Landsat 8 Collection 2 Tier 1 Raw Scenes |
| **ID en GEE** | `LANDSAT/LC08/C02/T1` |
| **Proveedor** | USGS / NASA |
| **Resolución Espacial** | 30 m (multiespectral), 15 m (pancromática), 100 m (térmica) |
| **Resolución Temporal** | 16 días |
| **Catálogo GEE** | [developers.google.com/earth-engine/datasets/catalog/LANDSAT_LC08_C02_T1](https://developers.google.com/earth-engine/datasets/catalog/LANDSAT_LC08_C02_T1) |

### Referencia Bibliográfica

> U.S. Geological Survey, 2024. Landsat 8-9 OLI/TIRS Collection 2 Level-1 Data Format Control Book (DFCB). USGS, Sioux Falls, SD. Disponible en: [https://www.usgs.gov/landsat-missions/landsat-collection-2](https://www.usgs.gov/landsat-missions/landsat-collection-2)

### Índices Espectrales — Referencias

| Índice | Referencia |
|---|---|
| NDVI | Rouse, J.W. et al. (1974). *Monitoring vegetation systems in the Great Plains with ERTS.* |
| NDWI | McFeeters, S.K. (1996). *The use of the Normalized Difference Water Index (NDWI)...* |
| SAVI | Huete, A.R. (1988). *A soil-adjusted vegetation index (SAVI).* |
| PVI | Richardson, A.J. & Wiegand, C.L. (1977). *Distinguishing vegetation from soil background information.* |
| MSI | Rock, B.N. et al. (1986). *Remote detection of forest damage.* |
| EVI | Huete, A.R. et al. (2002). *Overview of the radiometric and biophysical performance of the MODIS vegetation indices.* |
| NDBI | Zha, Y. et al. (2003). *Use of normalized difference built-up index in automatically mapping urban areas from TM imagery.* |

---

## ⚖️ Licencia

Este proyecto está licenciado bajo la **Licencia MIT** — consulta el archivo [LICENSE](LICENSE) para más detalles.

> Copyright (c) 2024 Geog. Mauricio Sarmiento Pancho
>
> Se concede permiso, de forma gratuita, a cualquier persona que obtenga una copia
> de este software y los archivos de documentación asociados, para utilizar el
> Software sin restricción, incluyendo sin limitación los derechos a usar, copiar,
> modificar, fusionar, publicar, distribuir, sublicenciar y/o vender copias del
> Software, sujeto a las condiciones de la licencia MIT.

---

## 🔄 Limitaciones Conocidas y Trabajo Futuro

### Limitaciones Técnicas

1. **Reflectancia TOA vs. Reflectancia de Superficie (SR):** Los índices se calculan sobre TOA, lo cual incluye efectos atmosféricos no corregidos. Para análisis cuantitativos rigurosos se recomienda usar colecciones Level 2 (SR) cuando no se requiera pan-sharpening.
2. **Parámetros PVI/SAVI fijos:** Los coeficientes de la línea del suelo (PVI: `a=1.0, b=0.1`) y el factor L del SAVI (`L=0.25`) son aproximaciones genéricas. Deben calibrarse empíricamente para cada zona de estudio.
3. **Pan-sharpening HSV:** El método HSV es una aproximación. Puede introducir artefactos de color en zonas heterogéneas. No preserva estrictamente la radiometría original.
4. **Remuestreo bicúbico a 15 m:** Las bandas NIR/SWIR remuestreadas no contienen información espacial genuina a 15 m; son interpolaciones suavizadas de los datos originales a 30 m.
5. **Selección de imagen única:** El script selecciona la escena más reciente del rango temporal. No genera composites multi-temporales (medianas, mejores píxeles).
6. **AOI hardcodeado:** Las coordenadas del polígono están embebidas en el código. No hay un mecanismo dinámico para cargar geometrías desde assets o archivos externos.
7. **Máscara de nubes simplificada:** Solo se usan Bit 3 (Cloud Shadow) y Bit 4 (Cloud) de QA_PIXEL. Los bits de Dilated Cloud (Bit 1) y Cirrus (Bit 2) no se utilizan.

### Trabajo Futuro

- [ ] Implementar opción de procesamiento con colección Level 2 (SR) como alternativa.
- [ ] Parametrizar dinámicamente la selección de ROI (desde asset GEE o archivo GeoJSON).
- [ ] Agregar composite temporal (mediana/best-pixel) como opción configurable.
- [ ] Incorporar corrección atmosférica 6S o DOS como paso intermedio.
- [ ] Activar bits adicionales de QA_PIXEL (Cirrus, Dilated Cloud) como parámetro opcional.
- [ ] Validar cuantitativamente los índices contra datos de campo (ground truth).
- [ ] Añadir monitoreo automatizado del estado de las tareas de exportación.

---

## 📁 Estructura del Repositorio Sugerida

```
📦 gee-landsat8-toa-toolkit/
├── 📂 notebooks/          # Scripts de Colab (.ipynb o .py)
│   └── gee_landsat8_toa_toolkit.py
├── 📂 docs/               # Documentación adicional
├── 📂 outputs/            # Resultados de ejemplo (opcional)
├── 📄 README.md
├── 📄 requirements.txt
└── 📄 LICENSE
```

---

## 👤 Autor

> **Geog. Mauricio Sarmiento Pancho**
>
> 📧 Contacto: msarmientop@unal.edu.co

### 🤖 Asistencia IA

La documentación técnica y estructuración de este repositorio fue desarrollada con asistencia del agente de IA **Gemini** (Google DeepMind), utilizado como herramienta de apoyo al desarrollo. La lógica geoespacial, el diseño metodológico y la validación técnica son responsabilidad exclusiva del autor.

---

*Documentación generada el 2026-08-07. Versión del script: v1.0.0-validation.*
