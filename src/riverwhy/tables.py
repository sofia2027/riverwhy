"""The tables that come with the library."""

#: gaugelink's numbers start at a multiple of this for each of the nine regions of HydroRIVERS.
BLOCK = 10_000_000


def plants():
    raise NotImplementedError


def splits():
    raise NotImplementedError


def people(block):
    raise NotImplementedError
