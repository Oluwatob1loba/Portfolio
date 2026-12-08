@echo off
REM Preliminary site assessment engine - Windows / OSGeo4W launcher.
set PYTHONHOME=C:\OSGeo4W\apps\Python312
set PYTHONPATH=C:\OSGeo4W\apps\qgis\python
set QGIS_PREFIX_PATH=C:\OSGeo4W\apps\qgis
set QT_PLUGIN_PATH=C:\OSGeo4W\apps\qgis\qtplugins;C:\OSGeo4W\apps\qt5\plugins
set PATH=C:\OSGeo4W\apps\qgis\bin;C:\OSGeo4W\bin;%PATH%
set QT_QPA_PLATFORM=offscreen
"C:\OSGeo4W\bin\python.exe" "%~dp0run.py" %*
