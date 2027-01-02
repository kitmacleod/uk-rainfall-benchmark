"""The conditions every result is split by (docs/adr/0010)."""
import pandas as pd
from pyproj import Transformer

# Hydrometric areas are numbered around the coast of Great Britain, so each region is a run of them.
REGIONS = {
    "East Scotland": [*range(1, 22)],
    "North-east England": [*range(22, 28)],
    "Midlands and Severn": [28, 54],
    "East England": [*range(29, 39)],
    "South-east England": [39, 40, 41, 42, 101],
    "South-west England": [*range(43, 54)],
    "Wales": [*range(55, 68), 102],
    "North-west England": [*range(68, 77)],
    "West Scotland": [*range(77, 98), *range(104, 109)],
}
REGION_OF_AREA = {a: name for name, areas in REGIONS.items() for a in areas}
SEASONS = {12: "Winter", 1: "Winter", 2: "Winter", 3: "Spring", 4: "Spring", 5: "Spring",
           6: "Summer", 7: "Summer", 8: "Summer", 9: "Autumn", 10: "Autumn", 11: "Autumn"}
AREA_EDGES, AREA_NAMES = [0, 50, 200, 1000, 1e9], ["Under 50", "50 to 200", "200 to 1,000", "Over 1,000"]
HEIGHT_EDGES, HEIGHT_NAMES = [-50, 100, 200, 300, 2000], ["Under 100", "100 to 200", "200 to 300", "Over 300"]
WET_DAY = 1.0  # mm
WIDESPREAD, PATCHY = 0.8, 0.5  # share of a region's catchments that are wet
CONVECTIVE, FRONTAL = 2 / 3, 1 / 3  # share of ERA5's rain made by its convection scheme


def region(gauge: str | int) -> str:
    """The hydrometric area is a gauge number without its last three digits."""
    return REGION_OF_AREA[int(gauge) // 1000]


def catchments(topography: pd.DataFrame) -> pd.DataFrame:
    """Place, size class and height class, one row per gauge. `x` and `y` are on the British National Grid."""
    t = topography.set_index(topography.gauge_id.astype(str))
    east, north = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True).transform(
        t.gauge_lon.to_numpy(), t.gauge_lat.to_numpy())
    return pd.DataFrame({
        "name": t.gauge_name, "lat": t.gauge_lat, "lon": t.gauge_lon, "x": east.round().astype(int), "y": north.round().astype(int), "area_km2": t.area,
        "height_m": t.elev_mean, "region": [region(g) for g in t.index],
        "area": pd.cut(t.area, AREA_EDGES, labels=AREA_NAMES).astype(str),
        "height": pd.cut(t.elev_mean, HEIGHT_EDGES, labels=HEIGHT_NAMES).astype(str),
    }).rename_axis("gauge")


def rain_spread(daily: pd.DataFrame, regions: pd.Series) -> pd.DataFrame:
    """Label each region's day 'Widespread', 'Mixed', 'Patchy' or 'Dry' from the share of wet catchments.

    `daily` should be the mean of the products, so that no product decides its own days.
    """
    wet = (daily >= WET_DAY).where(daily.notna()).astype("float64")
    share = wet.T.groupby(regions.reindex(daily.columns)).mean().T
    out = pd.DataFrame("Mixed", index=share.index, columns=share.columns)
    return out.mask(share >= WIDESPREAD, "Widespread").mask(share < PATCHY, "Patchy").mask(share == 0, "Dry") \
        .where(share.notna())


def rain_origin(total: pd.DataFrame, convective: pd.DataFrame, daily: pd.DataFrame,
                regions: pd.Series) -> pd.DataFrame:
    """Label each region's wet day 'Mostly frontal', 'Mixed origin' or 'Mostly convective'.

    `total` and `convective` are ERA5's daily rain. Days are wet when `daily`, the mean of the other
    products, averages at least 1 mm over the region's catchments.
    """
    def by_region(t: pd.DataFrame) -> pd.DataFrame:
        return t.T.groupby(regions.reindex(t.columns)).mean().T

    rain = by_region(total)
    share = by_region(convective) / rain.where(rain > 0)
    wet = (by_region(daily) >= WET_DAY) & share.notna()
    out = pd.DataFrame("Mixed origin", index=share.index, columns=share.columns)
    return out.mask(share >= CONVECTIVE, "Mostly convective").mask(share < FRONTAL, "Mostly frontal").where(wet)
