def classFactory(iface):
    from .mainPlugin import SiteAssessmentPlugin

    return SiteAssessmentPlugin(iface)
