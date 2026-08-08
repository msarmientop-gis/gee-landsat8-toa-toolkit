# -*- coding: utf-8 -*-
"""
===============================================================================
Descarga y Procesamiento de Landsat 8 C2 L1 (Reflectancia TOA)
con Cálculo de Índices Espectrales, Pan-Sharpening y Exportación a Drive
===============================================================================

Autor:      Geog. Mauricio Sarmiento Pancho (msarmientop@unal.edu.co)
Versión:    v1.0.0-validation
Fecha:      2024 (creación) | 2026-08-07 (documentación)
Plataforma: Google Colab + Google Earth Engine (GEE) Python API
Licencia:   MIT License

Asistencia IA:
    La documentación técnica y estructuración de este script fue desarrollada
    con asistencia del agente de IA Gemini (Google DeepMind), utilizado como
    herramienta de apoyo al desarrollo. La lógica geoespacial, el diseño
    metodológico y la validación técnica son responsabilidad del autor.

Descripción General:
    Pipeline completo de teledetección sobre imágenes Landsat 8 Collection 2
    Level 1 (LANDSAT/LC08/C02/T1). El flujo incluye:
      1. Configuración del entorno (autenticación GEE, montaje de Drive).
      2. Definición del Área de Interés (AOI) y filtros temporales/nubosidad.
      3. Escalado a Reflectancia Top-of-Atmosphere (TOA) per-band.
      4. Enmascaramiento de nubes y sombras vía QA_PIXEL.
      5. Cálculo de 7 índices espectrales a 30 m (NDVI, NDWI, SAVI, PVI,
         MSI, EVI, NDBI).
      6. Pan-sharpening HSV a 15 m (banda pancromática B8).
      7. Remuestreo bicúbico de bandas NIR/SWIR a 15 m y generación de
         Layer Stack completo de 6 bandas a 15 m.
      8. Visualización interactiva con geemap.
      9. Exportación de 10 productos GeoTIFF a Google Drive.

    Justificación de la colección L1: Se utiliza Level 1 (T1) en lugar de
    Level 2 (T1_L2) porque la banda pancromática (B8) requerida para el
    pan-sharpening NO está disponible en la colección Level 2.

Dependencias Principales:
    - earthengine-api >= 0.1.370
    - geemap >= 0.30.0
    - google-colab (entorno nativo)

⚠️ ============================================================================
   ESTADO: VALIDACIÓN / EN DESARROLLO
   Este script se encuentra en fase de validación técnica y ajuste.
   No está liberado para uso en producción. Los resultados deben ser
   verificados antes de su uso en toma de decisiones.
   Versión: 1.0.0-validation
   ============================================================================
===============================================================================
"""

# ==============================================================================
# # Descripción:
# Este script realiza un flujo de trabajo completo para procesar una escena
# Landsat 8 Collection 2 Level 1 (para incluir banda pancromática).
# Incluye filtrado, enmascaramiento de nubes, cálculo de índices
# (usando Reflectancia TOA), pan-sharpening (fusión de resolución)
# y exportación de resultados a Google Drive.
#
# Requisitos:
# - Cuenta de Google con acceso a Earth Engine.
# - Ejecutar en un entorno Jupyter Notebook o Google Colab.
# - Librerías: earthengine-api, geemap.
#
# Notas:
# - Se ha cambiado la colección a 'LANDSAT/LC08/C02/T1' (Level 1) para
#   poder realizar el pan-sharpening, ya que la banda pancromática (B8)
#   no está presente en la colección Level 2 utilizada originalmente.
# - Se aplica escalado a Reflectancia Top-of-Atmosphere (TOA) para las
#   bandas ópticas y pancromática, ya que la colección L1 proporciona DNs.
# - La máscara de nubes utiliza la banda QA_PIXEL (presente en L1 y L2).
# ==============================================================================

# ------------------------------------------------------------------------------
# Bloque 0: Configuración del Entorno
# ------------------------------------------------------------------------------
# Instalación de librerías necesarias (si no están presentes)
# --- Importación condicional: intenta importar; si falla, instala vía pip ---
try:
    import ee
    import geemap
    import os
    from google.colab import drive
except ImportError:
    print("Instalando librerías necesarias (earthengine-api, geemap)...")
    !pip install earthengine-api geemap
    import ee
    import geemap
    import os
    from google.colab import drive # Importar drive después de la instalación si es necesario

# --- Autenticación e inicialización de Google Earth Engine ---
# ee.Initialize() conecta la sesión con el backend de GEE.
# Si la sesión no está autenticada previamente, lanza ee.Authenticate()
# para abrir el flujo OAuth interactivo.
# TODO: Reemplazar 'YOUR_GCP_PROJECT_ID' con tu project_id de Google Cloud antes de ejecutar.
try:
    ee.Initialize(project='YOUR_GCP_PROJECT_ID')  # SANITIZADO: project_id original reemplazado
except Exception as e:
    print(f"Error al inicializar Earth Engine: {e}. Autenticando...")
    ee.Authenticate()
    ee.Initialize(project='YOUR_GCP_PROJECT_ID')  # SANITIZADO: project_id original reemplazado
    print("Autenticación de Earth Engine completada.")


# --- Montaje de Google Drive (específico para Google Colab) ---
# Permite escribir los productos exportados directamente en el Drive del usuario.
try:
    drive.mount('/content/drive')
    print("Google Drive montado.")
except Exception as e:
    print(f"Error al montar Google Drive: {e}")


print("Entorno configurado.")


# ------------------------------------------------------------------------------
# Bloque 1: Parámetros de Entrada (Ajusta estos valores según tu necesidad)
# ------------------------------------------------------------------------------
# --- Definición del Área de Interés (AOI) ---
# Polígono rectangular definido por coordenadas geográficas (lon, lat) en WGS84.
# Corresponde a una zona en el norte de Colombia (Departamento del Atlántico /
# área metropolitana de Barranquilla, aprox.).
AOI_COORDS = [
    [-75.21826067688706, 10.833741966358662],
          [-75.21826067688706, 10.63540096543561],
          [-74.90515032532456, 10.63540096543561],
          [-74.90515032532456, 10.833741966358662]
]
aoi = ee.Geometry.Polygon(AOI_COORDS)

# --- Filtros temporales y de nubosidad ---
START_DATE = '2024-02-01'
END_DATE = '2024-08-30'
MAX_CLOUD_COVER = 20  # Porcentaje (e.g., 10 para <10%)

# --- Parámetros de exportación ---
EXPORT_FOLDER = 'GEE_Exports'  # Carpeta destino en Google Drive
EXPORT_CRS = 'EPSG:4326'       # Proyección WGS84

print(f"Parámetros definidos: Fechas [{START_DATE} - {END_DATE}], Nubes < {MAX_CLOUD_COVER}%")


# ------------------------------------------------------------------------------
# Bloque 2: Funciones Auxiliares (Modularidad y Reutilización)
# ------------------------------------------------------------------------------

def apply_toa_scale_factors_l8(image):
    """Aplica factores de escala TOA a bandas ópticas, pancromática y térmicas de Landsat 8 C2 L1.

    Convierte los Números Digitales (DN) crudos de la colección
    LANDSAT/LC08/C02/T1 a Reflectancia TOA (bandas ópticas y pancromática)
    y Radiancia (bandas térmicas), utilizando los coeficientes de calibración
    embebidos como propiedades de cada imagen (REFLECTANCE_MULT_BAND_X,
    REFLECTANCE_ADD_BAND_X, RADIANCE_MULT_BAND_X, RADIANCE_ADD_BAND_X).

    La fórmula aplicada es: Reflectance = M_ρ × Q_cal + A_ρ
    donde M_ρ = multiplicador, Q_cal = DN, A_ρ = offset aditivo.

    Args:
        image (ee.Image): Imagen Landsat 8 C2 L1 sin escalar, con todas
            sus bandas originales y propiedades de metadatos intactas.

    Returns:
        ee.Image: Imagen con bandas ópticas (B1-B7, B9) y pancromática (B8)
            en Reflectancia TOA, bandas térmicas (B10, B11) en Radiancia
            at-sensor, y la banda QA_PIXEL preservada sin modificación.
    """
    # TOA reflectance scaling for Landsat 8 C2 L1
    # Based on GEE documentation for LANDSAT/LC08/C02/T1
    # Reflectance = M * Qcal + A

    optical_bands_names = ['B1', 'B2', 'B3', 'B4', 'B5', 'B6', 'B7', 'B9']
    # Include the panchromatic band 'B8' in scaling
    all_optical_bands_names = optical_bands_names + ['B8']

    scaled_image = image.select(all_optical_bands_names)

    # --- Escalado iterativo: aplica coeficientes per-band desde metadatos ---
    for band_name in all_optical_bands_names:
        # Get the band number from the name (e.g., 'B4' -> '4')
        band_number = band_name.replace('B', '')
        # Construct the property names for reflectance scaling
        mult_prop = f'REFLECTANCE_MULT_BAND_{band_number}'
        add_prop = f'REFLECTANCE_ADD_BAND_{band_number}'

        # Get the scaling factors from image properties
        mult_factor = ee.Number(image.get(mult_prop))
        add_offset = ee.Number(image.get(add_prop))

        # Apply scaling to the current band and replace it
        scaled_band = image.select(band_name).multiply(mult_factor).add(add_offset)

        # Use addBands to replace the original band with the scaled one
        scaled_image = scaled_image.addBands(scaled_band, [band_name], True)

    # --- Escalado de bandas térmicas a Radiancia ---
    # Thermal bands (B10, B11) scaling to Radiance (or skip if not used later)
    # We'll add radiance scaled thermal bands as they might be useful, but keep
    # the primary focus on optical/pan for this workflow.
    thermal_bands_names = ['B10', 'B11']
    scaled_thermal_radiance = image.select(thermal_bands_names)

    for band_name in thermal_bands_names:
        band_number = band_name.replace('B', '')
        mult_prop = f'RADIANCE_MULT_BAND_{band_number}'
        add_prop = f'RADIANCE_ADD_BAND_{band_number}'

        mult_factor = ee.Number(image.get(mult_prop))
        add_offset = ee.Number(image.get(add_prop))

        scaled_band = image.select(band_name).multiply(mult_factor).add(add_offset)
        scaled_thermal_radiance = scaled_thermal_radiance.addBands(scaled_band, [band_name], True)


    # --- Recombinación: ópticas escaladas + térmicas escaladas + QA_PIXEL ---
    # Combine scaled optical/pan bands, scaled thermal radiance bands, and QA_PIXEL
    # Ensure QA_PIXEL is included as it's needed for cloud masking
    return scaled_image.addBands(scaled_thermal_radiance).addBands(image.select('QA_PIXEL'))


def mask_l8_clouds(image):
    """Enmascara nubes y sombras de nubes usando la banda QA_PIXEL de Landsat 8.

    Utiliza manipulación bit-a-bit sobre la banda QA_PIXEL (CFMask) para
    identificar y eliminar píxeles contaminados por nubes (Bit 4) y
    sombras de nubes (Bit 3). Los píxeles identificados como nube o
    sombra se establecen como NoData (masked).

    Nota: Los bits 1 (Dilated Cloud) y 2 (Cirrus) no se utilizan
    explícitamente en esta implementación.

    Args:
        image (ee.Image): Imagen Landsat 8 que contiene la banda QA_PIXEL.
            Compatible con colecciones C2 L1 y L2.

    Returns:
        ee.Image: Imagen con los píxeles de nubes y sombras enmascarados
            (establecidos como NoData). Las bandas espectrales y demás
            bandas permanecen intactas.
    """
    qa = image.select('QA_PIXEL')
    # Definimos los bits de interés para la máscara.
    # Bit 3 = Cloud Shadow, Bit 4 = Cloud
    cloud_shadow_bit = (1 << 3)
    clouds_bit = (1 << 4)
    # Creamos una máscara donde los píxeles con nubes o sombras son 0.
    mask = qa.bitwiseAnd(cloud_shadow_bit).eq(0).And(
           qa.bitwiseAnd(clouds_bit).eq(0))
    # Aplicamos la máscara a la imagen. Píxeles malos se eliminan.
    return image.updateMask(mask)

print("Funciones auxiliares `apply_toa_scale_factors_l8` y `mask_l8_clouds` definidas.")


# ------------------------------------------------------------------------------
# Bloque 3: Adquisición, Filtrado y Selección de la Imagen
# ------------------------------------------------------------------------------
# --- Carga de la colección Landsat 8 C2 L1 con filtros encadenados ---
# Se utiliza Level 1 (T1) para disponer de la banda pancromática (B8)
# 1. Importar y filtrar la colección
# --- CORRECCIÓN: Usar LANDSAT/LC08/C02/T1 (Level 1) para obtener la banda B8 ---
l8_collection = ee.ImageCollection('LANDSAT/LC08/C02/T1') \
    .filterBounds(aoi) \
    .filterDate(START_DATE, END_DATE) \
    .filter(ee.Filter.lt('CLOUD_COVER', MAX_CLOUD_COVER))

# --- Validación: verificar que existen escenas que cumplan los criterios ---
# 2. Comprobación de disponibilidad
collection_size = l8_collection.size().getInfo()

if collection_size == 0:
    error_message = f"ERROR: No hay escenas disponibles para el rango de fechas [{START_DATE} - {END_DATE}] y un porcentaje de nubosidad < {MAX_CLOUD_COVER}%."
    print(error_message)
    # Detener la ejecución si no se encuentran imágenes
    raise Exception(error_message)
else:
    print(f"Se encontraron {collection_size} imágenes que cumplen los criterios.")

# --- Selección de la escena más reciente disponible ---
# 3. Seleccionar la imagen más reciente y preprocesarla
most_recent_image = l8_collection.sort('system:time_start', False).first()

# --- Pipeline de preprocesamiento: escalado TOA → máscara de nubes → clip AOI ---
# 4. Aplicar el preprocesamiento (escalado TOA, máscara de nubes) y recortar al AOI
# Aplicar escalado TOA a las bandas ópticas y pancromática
processed_image = apply_toa_scale_factors_l8(most_recent_image)

# Aplicar máscara de nubes
processed_image = mask_l8_clouds(processed_image)

# Recortar al AOI
processed_image = processed_image.clip(aoi)

# --- Extracción de metadatos para nomenclatura de archivos ---
# 5. Extraer la fecha para la nomenclatura de archivos
scene_date_str = most_recent_image.date().format('YYYYMMdd').getInfo()
print(f"Imagen más reciente seleccionada: {most_recent_image.id().getInfo()} del {scene_date_str}")


# ------------------------------------------------------------------------------
# Bloque 4: Procesamiento a 30m (Layer Stack e Índices)
# ------------------------------------------------------------------------------
# --- Generación del Layer Stack multiespectral a resolución nativa (30 m) ---
# 1. Generar Layer Stack con bandas multiespectrales (B2 a B7) a 30m
# Usamos los nombres de banda de L1 (B2-B7), que ahora son Reflectancia TOA
band_names_30m = ['B2', 'B3', 'B4', 'B5', 'B6', 'B7']
new_names_30m = ['B2', 'B3', 'B4', 'B5', 'B6', 'B7'] # Mantener los mismos nombres
image_30m = processed_image.select(band_names_30m, new_names_30m)

# --- Cálculo de índices espectrales sobre Reflectancia TOA a 30 m ---

# 2. Calcular NDVI (Normalized Difference Vegetation Index)
# NDVI = (NIR - Red) / (NIR + Red) = (B5 - B4) / (B5 + B4) usando TOA Reflectance
ndvi_30m = image_30m.normalizedDifference(['B5', 'B4']).rename('NDVI')

# 3. Calcular NDWI (Normalized Difference Water Index - McFeeters)
# NDWI = (Green - NIR) / (Green + NIR) = (B3 - B5) / (B3 + B5) usando TOA Reflectance
ndwi_30m = image_30m.normalizedDifference(['B3', 'B5']).rename('NDWI')

# 4. Calcular SAVI (Soil-Adjusted Vegetation Index)
# SAVI = ((NIR - Red) / (NIR + Red + L)) * (1 + L)
# Donde L es un factor de ajuste del suelo, típicamente 0.5
# NOTA: En esta implementación se usa L=0.25 (vegetación densa)
savi_30m = image_30m.expression(
    '((NIR - RED) / (NIR + RED + L)) * (1 + L)', {
      'NIR': image_30m.select('B5'),
      'RED': image_30m.select('B4'),
      'L': 0.25
    }).rename('SAVI')

# 5. Calcular PVI (Perpendicular Vegetation Index)
# PVI = (NIR - a*Red - b). Requiere la pendiente (a) e intercepto (b) de la línea del suelo.
# Usamos valores estándar (a=1.0, b=0.1) como una aproximación común.
pvi_30m = image_30m.expression(
    'NIR - a * RED - b', {
      'NIR': image_30m.select('B5'),
      'RED': image_30m.select('B4'),
      'a': 1.0,
      'b': 0.1
    }).rename('PVI')

# 6. Calcular MSI (Moisture Stress Index)
# MSI = SWIR1 / NIR = B6 / B5. Valores altos indican mayor estrés hídrico.
msi_30m = image_30m.expression(
    'SWIR1 / NIR', {
      'SWIR1': image_30m.select('B6'),
      'NIR': image_30m.select('B5')
    }).rename('MSI')

# 7. Calcular EVI (Enhanced Vegetation Index)
# EVI = G * (NIR - Red) / (NIR + C1*Red - C2*Blue + L)
# Coeficientes estándar: G=2.5, C1=6, C2=7.5, L=1
evi_30m = image_30m.expression(
    '2.5 * ((NIR - RED) / (NIR + 6 * RED - 7.5 * BLUE + 1))', {
      'NIR': image_30m.select('B5'),
      'RED': image_30m.select('B4'),
      'BLUE': image_30m.select('B2')
    }).rename('EVI')

# 8. Calcular NDBI (Normalized Difference Built-up Index)
# NDBI = (SWIR1 - NIR) / (SWIR1 + NIR) = (B6 - B5) / (B6 + B5)
ndbi_30m = image_30m.normalizedDifference(['B6', 'B5']).rename('NDBI')

print("Análisis a 30m (Layer Stack e Índices) completado usando Reflectancia TOA.")


# ------------------------------------------------------------------------------
# Bloque 5: Procesamiento a 15m (Pan-sharpening)
# ------------------------------------------------------------------------------
# --- Pan-sharpening mediante método HSV (Hue-Saturation-Value) ---
# Explicación: GEE no tiene una herramienta de pan-sharpening directa.
# Replicaremos el método HSV, que consiste en:
# 1. Convertir las bandas RGB (30m) al espacio de color HSV (Hue, Saturation, Value).
# 2. Reemplazar la banda 'Value' (brillo) con la banda pancromática (15m).
# 3. Convertir de nuevo a RGB. El resultado es una imagen RGB a 15m.

# 1. Seleccionar bandas RGB (B4, B3, B2) a 30m (TOA) y Pancromática (B8) a 15m (TOA)
rgb_30m = image_30m.select(['B4', 'B3', 'B2'])
# Seleccionar la banda B8 (Pancromática) del processed_image (que ahora la contiene y está escalada TOA)
pan_15m = processed_image.select(['B8'], ['B8']) # Banda B8 Pancromática

# 2. Convertir RGB a HSV
hsv = rgb_30m.rgbToHsv()

# 3. Combinar Hue y Saturation (de 30m) con la banda Pancromática (15m, que actúa como Value)
# GEE gestiona el remuestreo automáticamente al combinar bandas de diferente resolución.
sharpened_hsv = ee.Image.cat([
    hsv.select('hue'),
    hsv.select('saturation'),
    pan_15m # La banda pancromática (B8) está ahora escalada a TOA y disponible
]).hsvToRgb()

image_15m_sharpened = sharpened_hsv.rename(['B4_sharp', 'B3_sharp', 'B2_sharp'])

print("Pan-sharpening (fusión a 15m) completado usando el método HSV con Reflectancia TOA.")

# --- 5.1: Remuestreo de Bandas NIR y SWIR a 15m ---
# ------------------------------------------------------------------------------
# Seleccionamos las bandas originales 5, 6 y 7 (NIR, SWIR1, SWIR2) de 30m
bands_to_resample = processed_image.select(['B5', 'B6', 'B7'])

# Realizamos un remuestreo 'bicubic' para obtener una interpolación suave y de alta calidad.
# Forzamos la reproyección al sistema de la imagen pan-sharpened para asegurar una alineación perfecta de píxeles.
resampled_bands_15m = bands_to_resample.resample('bicubic').reproject(
    crs=image_15m_sharpened.projection()
)

# Renombramos las bandas remuestreadas para mayor claridad.
resampled_bands_15m = resampled_bands_15m.rename(['B5_resamp', 'B6_resamp', 'B7_resamp'])

print("Remuestreo de bandas B5, B6, B7 a 15m completado con método 'bicubic'.")


# --- 5.2: Layer Stack Completo a 15m ---
# ------------------------------------------------------------------------------
# Unimos las bandas B2, B3, B4 (del pan-sharpening) con las B5, B6, B7 (remuestreadas).
# Es crucial seleccionar las bandas en el orden correcto para crear un stack coherente.
# El pan-sharpening nos dio B4, B3, B2. Aquí las reordenamos a B2, B3, B4.
image_15m_full_stack = ee.Image.cat([
    image_15m_sharpened.select('B2_sharp'),
    image_15m_sharpened.select('B3_sharp'),
    image_15m_sharpened.select('B4_sharp'),
    resampled_bands_15m.select('B5_resamp'),
    resampled_bands_15m.select('B6_resamp'),
    resampled_bands_15m.select('B7_resamp')
]).rename(['B2', 'B3', 'B4', 'B5', 'B6', 'B7']) # Nombres de banda finales y limpios

print("Layer stack completo con 6 bandas a 15m (B2-B7) generado.")

#

# ------------------------------------------------------------------------------
# Bloque 6: Visualización Interactiva de Resultados
# ------------------------------------------------------------------------------
# --- Mapa interactivo con geemap (Leaflet) centrado en el AOI ---
# Crear un mapa interactivo centrado en el AOI
Map = geemap.Map()
Map.centerObject(aoi, 12)

# --- Diccionarios de parámetros de visualización por producto ---
# Parámetros de visualización
vis_rgb_30m = {'bands': ['B4', 'B3', 'B2'], 'min': 0, 'max': 0.3, 'gamma': 1.4}
vis_ndvi = {'min': -0.2, 'max': 0.8, 'palette': ['blue', 'white', 'green']}
vis_ndwi = {'min': -0.5, 'max': 0.5, 'palette': ['red', 'yellow', 'cyan', 'blue']}
vis_savi = {'min': -0.1, 'max': 0.8, 'palette': ['brown', 'white', 'darkgreen']}
vis_pvi = {'min': 0, 'max': 0.8, 'palette': ['#a52a2a', '#ffff00', '#006400']} # Marrón, Amarillo, Verde Oscuro
vis_msi = {'min': 0.6, 'max': 1.8, 'palette': ['green', 'yellow', 'red']} # Verde (húmedo) a Rojo (seco)
vis_evi = {'min': -0.1, 'max': 0.9, 'palette': ['ivory', 'green', 'darkgreen']}
vis_ndbi = {'min': -0.5, 'max': 0.5, 'palette': ['green', 'yellow', 'red']} # Verde (no construido) a Rojo (construido)
vis_rgb_sharp_15m = {'bands': ['B4_sharp', 'B3_sharp', 'B2_sharp'], 'min': 0, 'max': 0.3, 'gamma': 1.4}

# Falso color (SWIR1, NIR, Red -> B6, B5, B4) para el stack de 15m. Ideal para resaltar vegetación (rojo brillante) y humedad.
vis_false_color_15m = {'bands': ['B6', 'B5', 'B4'], 'min': 0.05, 'max': 0.5, 'gamma': 1.4}

# --- Adición de capas al mapa interactivo (10 capas total) ---
# Añadir capas al mapa
Map.addLayer(image_30m, vis_rgb_30m, f'LC08_{scene_date_str}_30m_RGB')
Map.addLayer(ndvi_30m, vis_ndvi, f'LC08_{scene_date_str}_30m_NDVI')
Map.addLayer(ndwi_30m, vis_ndwi, f'LC08_{scene_date_str}_30m_NDWI')
Map.addLayer(savi_30m, vis_savi, f'LC08_{scene_date_str}_30m_SAVI')
Map.addLayer(pvi_30m, vis_pvi, f'LC08_{scene_date_str}_30m_PVI')
Map.addLayer(msi_30m, vis_msi, f'LC08_{scene_date_str}_30m_MSI')
Map.addLayer(evi_30m, vis_evi, f'LC08_{scene_date_str}_30m_EVI')
Map.addLayer(ndbi_30m, vis_ndbi, f'LC08_{scene_date_str}_30m_NDBI')
Map.addLayer(image_15m_sharpened, vis_rgb_sharp_15m, f'LC08_{scene_date_str}_15m_PanSharp_RGB')
Map.addLayer(image_15m_full_stack, vis_false_color_15m, f'LC08_{scene_date_str}_15m_Stack_FalsoColor(B654)')


# Añadir control de capas y mostrar el mapa
Map.addLayerControl()
display(Map)

#

# ------------------------------------------------------------------------------
# Bloque 7: Exportación de Resultados a Google Drive
# ------------------------------------------------------------------------------
# --- Exportación batch: 10 tareas GeoTIFF a Google Drive ---
# NOTA: Las siguientes líneas INICIAN las tareas de exportación.
# Debes ir a la pestaña "Tasks" en el Code Editor de GEE (o monitorear la
# celda en Colab) para ejecutar manualmente cada tarea.

# Define descriptions for the tasks
desc_stack_30m = f'LC08_{scene_date_str}_30m_Stack'
desc_ndvi_30m = f'LC08_{scene_date_str}_30m_NDVI'
desc_ndwi_30m = f'LC08_{scene_date_str}_30m_NDWI'
desc_savi_30m = f'LC08_{scene_date_str}_30m_SAVI'
desc_pvi_30m = f'LC08_{scene_date_str}_30m_PVI'
desc_msi_30m = f'LC08_{scene_date_str}_30m_MSI'
desc_evi_30m = f'LC08_{scene_date_str}_30m_EVI'
desc_ndbi_30m = f'LC08_{scene_date_str}_30m_NDBI'
desc_sharp_15m = f'LC08_{scene_date_str}_15m_PanSharp_RGB'
desc_stack_15m = f'LC08_{scene_date_str}_15m_Stack_AllBands'


# 1. Exportar Layer Stack multiespectral a 30m
task_stack_30m = ee.batch.Export.image.toDrive(
    image=image_30m.toFloat(),
    description=desc_stack_30m,  # Use the description variable
    folder=EXPORT_FOLDER,
    fileNamePrefix=f'LC08_{scene_date_str}_30m_Stack',
    region=aoi,
    scale=30,
    crs=EXPORT_CRS,
    maxPixels=1e13
)
task_stack_30m.start()

# 2. Exportar NDVI a 30m
task_ndvi_30m = ee.batch.Export.image.toDrive(
    image=ndvi_30m.toFloat(),
    description=desc_ndvi_30m,  # Use the description variable
    folder=EXPORT_FOLDER,
    fileNamePrefix=f'LC08_{scene_date_str}_30m_NDVI',
    region=aoi,
    scale=30,
    crs=EXPORT_CRS,
    maxPixels=1e13
)
task_ndvi_30m.start()

# 3. Exportar NDWI a 30m
task_ndwi_30m = ee.batch.Export.image.toDrive(
    image=ndwi_30m.toFloat(),
    description=desc_ndwi_30m,  # Use the description variable
    folder=EXPORT_FOLDER,
    fileNamePrefix=f'LC08_{scene_date_str}_30m_NDWI',
    region=aoi,
    scale=30,
    crs=EXPORT_CRS,
    maxPixels=1e13
)
task_ndwi_30m.start()

# 4. Exportar SAVI a 30M
task_savi_30m = ee.batch.Export.image.toDrive(
    image=savi_30m.toFloat(),
    description=desc_savi_30m,  # Use the description variable
    folder=EXPORT_FOLDER,
    fileNamePrefix=f'LC08_{scene_date_str}_SAVI_30m', # Nombre de archivo según formato solicitado
    region=aoi,
    scale=30,
    crs=EXPORT_CRS,
    maxPixels=1e13
)
task_savi_30m.start()

# 5. Exportar PVI a 30M
task_pvi_30m = ee.batch.Export.image.toDrive(
    image=pvi_30m.toFloat(),
    description=desc_pvi_30m, # Use the description variable
    folder=EXPORT_FOLDER,
    fileNamePrefix=f'LC08_{scene_date_str}_PVI_30m', # Nombre de archivo según formato solicitado
    region=aoi, scale=30,
    crs=EXPORT_CRS,
    maxPixels=1e13
)
task_pvi_30m.start()

# 6. Exportar MSI a 30M
task_msi_30m = ee.batch.Export.image.toDrive(
    image=msi_30m.toFloat(),
    description=desc_msi_30m, # Use the description variable
    folder=EXPORT_FOLDER,
    fileNamePrefix=f'LC08_{scene_date_str}_MSI_30m', # Nombre de archivo según formato solicitado
    region=aoi, scale=30,
    crs=EXPORT_CRS,
    maxPixels=1e13
)
task_msi_30m.start()

# 7. Exportar EVI a 30M
task_evi_30m = ee.batch.Export.image.toDrive(
    image=evi_30m.toFloat(),
    description=desc_evi_30m, # Use the description variable
    folder=EXPORT_FOLDER,
    fileNamePrefix=f'LC08_{scene_date_str}_EVI_30m', # Nombre de archivo según formato solicitado
    region=aoi, scale=30,
    crs=EXPORT_CRS,
    maxPixels=1e13
)
task_evi_30m.start()

# 8. Exportar NDBI a 30M
task_ndbi_30m = ee.batch.Export.image.toDrive(
    image=ndbi_30m.toFloat(),
    description=desc_ndbi_30m, # Use the description variable
    folder=EXPORT_FOLDER,
    fileNamePrefix=f'LC08_{scene_date_str}_NDBI_30m', # Nombre de archivo según formato solicitado
    region=aoi, scale=30,
    crs=EXPORT_CRS,
    maxPixels=1e13
)
task_ndbi_30m.start()

# 9. Exportar Imagen Pan-sharpened (RGB) a 15m
task_sharp_15m = ee.batch.Export.image.toDrive(
    image=image_15m_sharpened.toFloat(),
    description=desc_sharp_15m,  # Use the description variable
    folder=EXPORT_FOLDER,
    fileNamePrefix=f'LC08_{scene_date_str}_15m_PanSharp_RGB',
    region=aoi,
    scale=15,
    crs=EXPORT_CRS,
    maxPixels=1e13
)
task_sharp_15m.start()

# 10. Exportar Layer Stack completo a 15m
task_stack_15m = ee.batch.Export.image.toDrive(
    image=image_15m_full_stack.toFloat(),
    description=desc_stack_15m,  # Use the description variable
    folder=EXPORT_FOLDER,
    fileNamePrefix=f'LC08_{scene_date_str}_15m_Stack_AllBands',
    region=aoi,
    scale=15, # Aseguramos que la exportación sea a 15m
    crs=EXPORT_CRS,
    maxPixels=1e13
)
task_stack_15m.start()


print("\n--- TAREAS DE EXPORTACIÓN INICIADAS ---")
print(f"Resultados se guardarán en la carpeta '{EXPORT_FOLDER}' de tu Google Drive.")
print("Ve a la pestaña 'Tasks' en el GEE Code Editor o monitorea el estado en este notebook para ejecutar y supervisar las tareas.")
# Print the descriptions using the variables
print(f"1. {desc_stack_30m}")
print(f"2. {desc_ndvi_30m}")
print(f"3. {desc_ndwi_30m}")
print(f"4. {desc_savi_30m} (NUEVA)")
print(f"5. {desc_pvi_30m} (NUEVA)")
print(f"6. {desc_msi_30m} (NUEVA)")
print(f"7. {desc_evi_30m} (NUEVA)")
print(f"8. {desc_ndbi_30m} (NUEVA)")
print(f"9. {desc_sharp_15m}")
print(f"10. {desc_stack_15m} (NUEVA)")
