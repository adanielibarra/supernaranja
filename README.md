# SuperNaranja y SuperLimón

Plugin de QGIS (3.28 o superior) para cartografiar la **superficie de cítricos** con Sentinel-2 dentro de una zona de cultivos permanentes. Los huertos salen como polígonos con su superficie, se validan con una muestra estratificada y se pueden seguir después con [CitriSat](https://plugins.qgis.org/plugins/citrisat/). Versión 0.1.0. Interfaz en español e inglés. Sin dependencias extra (solo GDAL y numpy, que ya trae QGIS).

Un clic en el personaje cambia entre **SuperNaranja** (naranja) y **SuperLimón** (amarillo): cambian el nombre y los colores, no el análisis. El mapa es de cítricos, **sin distinguir especie**.

## Pestañas

1. **Zona**: capa de cultivos permanentes (si se quiere, solo algunas clases), con un margen y, opcionalmente, recortada a unos municipios.
2. **Imágenes** y 3. **Perennes**: las de CLAUDIA 0.4.3. Compuestos de Sentinel-2 en secas y lluvias, y la regla de perennes (verde en las dos estaciones).
4. **Candidatos**: lo perenne dentro de la zona, sin manchas menores que el tamaño mínimo, en polígonos con su superficie y hectáreas por municipio. Botón *Seguir en CitriSat*.
5. **Validación**: puntos al azar en candidatos y en el resto de la zona, para marcar a ojo. Calcula la exactitud y la superficie de cítricos con su intervalo del 95 % (Olofsson et al., 2014).

## Limitaciones

- Sin validar, el resultado son **candidatos a cítrico**.
- Mango, aguacate, caña, huertos abandonados y vegetación de ribera pueden salir como candidatos; las plantaciones jóvenes se escapan.
- Las manchas son de huerto, no parcelas de propiedad.
- Los umbrales de fábrica no están calibrados.

## Instalación

QGIS → Complementos → Administrar e instalar → Instalar a partir de ZIP → `supernaranja_v0.1.0.zip`.

## Autores

Daniel Ibarra Marinas
Alejandro Fenollar Rueda
Vicente Paul Saldivar Alonso
Alejandra Alemán Báez

Facultad de Ingeniería y Ciencias, Universidad Autónoma de Tamaulipas.

## Referencia

Olofsson, P., Foody, G. M., Herold, M., Stehman, S. V., Woodcock, C. E., & Wulder, M. A. (2014). Good practices for estimating area and assessing accuracy of land change. *Remote Sensing of Environment, 148*, 42–57. https://doi.org/10.1016/j.rse.2014.02.015

## Licencia

GPL v2 o posterior (ver LICENSE).
