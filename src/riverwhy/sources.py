"""Whose data this is, and what to cite."""

SOURCES = {
    "wastewater plants": "HydroWASTE v1.0: Ehalt Macedo, H., Lehner, B., Nicell, J., Grill, G., Li, J., Limtong, A., Shakya, R. (2022). Distribution and characteristics of "
                         "wastewater treatment plants within the global river network. Earth System Science Data 14, 559-577. https://doi.org/10.5194/essd-14-559-2022",
    "water quality": "GRQA v1.4: Virro, H., Amatulli, G., Kmoch, A., Shen, L., Uuemaa, E. (2021). GRQA: Global River Water Quality Archive. "
                     "Earth System Science Data 13, 5483-5507. https://doi.org/10.5194/essd-13-5483-2021",
    "people": "GHSL: Schiavina, M., Freire, S., MacManus, K. (2023). GHS-POP R2023A - GHS population grid multitemporal (1975-2030). "
              "European Commission, Joint Research Centre (JRC). https://doi.org/10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE",
    "rivers and their average flow": "HydroRIVERS v1.0: Lehner, B., Grill, G. (2013). Global river hydrography and network routing: baseline data and new approaches to study "
                                     "the world's large river systems. Hydrological Processes 27, 2171-2186. https://doi.org/10.1002/hyp.9740",
}

#: The licence of HydroRIVERS asks for these words.
HYDROSHEDS = ("This product riverwhy incorporates data from the HydroSHEDS version 1 database which is © World Wildlife Fund, Inc. (2006-2022) and has been used herein under license. "
              "WWF has not evaluated the data as altered and incorporated within riverwhy, and therefore gives no warranty regarding its accuracy, completeness, currency or suitability for any particular purpose. "
              "Portions of the HydroSHEDS v1 database incorporate data which are the intellectual property rights of © USGS (2006-2008), NASA (2000-2005), ESRI (1992-1998), CIAT (2004-2006), UNEP-WCMC (1993), "
              "WWF (2004), Commonwealth of Australia (2007), and Her Royal Majesty and the British Crown and are used under license. "
              "The HydroSHEDS v1 database and more information are available at https://www.hydrosheds.org.")


def citation() -> str:
    """What to cite if you use the numbers: the library, and the people whose data it brings together."""
    from . import __version__

    lines = [f"riverwhy {__version__}. https://github.com/sofia2027/riverwhy", "", "It brings together:"]
    return "\n".join([*lines, *(f"- {what}: {source}" for what, source in SOURCES.items()), "", HYDROSHEDS])
