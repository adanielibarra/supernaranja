def classFactory(iface):  # noqa: N802 (QGIS API name)
    from .plugin import SuperNaranjaPlugin
    return SuperNaranjaPlugin(iface)
