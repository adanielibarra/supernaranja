"""Add result rasters to the QGIS project, inside a SuperNaranja group."""

import os

from qgis.core import QgsProject, QgsRasterLayer


def add_rasters(paths, group_name="SuperNaranja", checked_last=True):
    root = QgsProject.instance().layerTreeRoot()
    group = root.findGroup(group_name) or root.insertGroup(0, group_name)
    added = []
    for p in paths:
        if not p or not os.path.exists(p):
            continue
        name = os.path.splitext(os.path.basename(p))[0]
        # replace a layer of the same file from an earlier run
        for lyr in list(QgsProject.instance().mapLayers().values()):
            if os.path.normpath(lyr.source()) == os.path.normpath(p):
                QgsProject.instance().removeMapLayer(lyr.id())
        lyr = QgsRasterLayer(p, name)
        if not lyr.isValid():
            continue
        # the sidecar .qml (colours and labels) is the default style
        lyr.loadDefaultStyle()
        QgsProject.instance().addMapLayer(lyr, False)
        node = group.insertLayer(0, lyr)
        node.setItemVisibilityChecked(False)
        added.append(node)
    if added and checked_last:
        added[-1].setItemVisibilityChecked(True)
    return len(added)
