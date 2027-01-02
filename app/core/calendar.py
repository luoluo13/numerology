from __future__ import annotations

import csv
import math
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

STEMS = "甲乙丙丁戊己庚辛壬癸"
BRANCHES = "子丑寅卯辰巳午未申酉戌亥"
STEM_ELEMENTS = ["木", "木", "火", "火", "土", "土", "金", "金", "水", "水"]
BRANCH_ELEMENTS = ["水", "土", "木", "木", "土", "火", "火", "土", "金", "金", "土", "水"]

# 公历年内二十四节气顺序，longitude 为太阳视黄经
TERMS = [
    ("小寒", 285), ("大寒", 300), ("立春", 315), ("雨水", 330),
    ("惊蛰", 345), ("春分", 0), ("清明", 15), ("谷雨", 30),
    ("立夏", 45), ("小满", 60), ("芒种", 75), ("夏至", 90),
    ("小暑", 105), ("大暑", 120), ("立秋", 135), ("处暑", 150),
    ("白露", 165), ("秋分", 180), ("寒露", 195), ("霜降", 210),
    ("立冬", 225), ("小雪", 240), ("大雪", 255), ("冬至", 270),
]
TERM_APPROX = [
    (1, 6), (1, 20), (2, 4), (2, 19), (3, 6), (3, 21),
    (4, 5), (4, 20), (5, 6), (5, 21), (6, 6), (6, 21),
    (7, 7), (7, 23), (8, 8), (8, 23), (9, 8), (9, 23),
    (10, 8), (10, 23), (11, 7), (11, 22), (12, 7), (12, 22),
]

# 十二节与月支的对应关系
JIE_BRANCH = {
    "立春": 2, "惊蛰": 3, "清明": 4, "立夏": 5, "芒种": 6, "小暑": 7,
    "立秋": 8, "白露": 9, "寒露": 10, "立冬": 11, "大雪": 0, "小寒": 1,
}

MONTH_NAMES = ["正月", "二月", "三月", "四月", "五月", "六月", "七月", "八月", "九月", "十月", "十一月", "十二月"]


def jdn_from_date(y: int, m: int, d: int) -> int:
    a = (14 - m) // 12
    y2 = y + 4800 - a
    m2 = m + 12 * a - 3
    return d + (153 * m2 + 2) // 5 + 365 * y2 + y2 // 4 - y2 // 100 + y2 // 400 - 32045


def julian_day(dt: datetime) -> float:
    """把 UTC 时间转为儒略日。"""
    y, m = dt.year, dt.month
    d = dt.day + (dt.hour + dt.minute / 60 + dt.second / 3600) / 24
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + a // 4
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5


def jd_to_datetime(jd: float) -> datetime:
    jd += 0.5
    z = int(jd)
    f = jd - z
    if z < 2299161:
        a = z
    else:
        alpha = int((z - 1867216.25) / 36524.25)
        a = z + 1 + alpha - alpha // 4
    b = a + 1524
    c = int((b - 122.1) / 365.25)
    d = int(365.25 * c)
    e = int((b - d) / 30.6001)
    day = b - d - int(30.6001 * e) + f
    month = e - 1 if e < 14 else e - 13
    year = c - 4716 if month > 2 else c - 4715
    day_int = int(day)
    return datetime(year, month, day_int) + timedelta(seconds=round((day - day_int) * 86400))


def delta_t_seconds(year: int) -> float:
    """ΔT 近似值，单位秒。"""
    if 1900 <= year < 1920:
        t = year - 1900
        return -2.79 + 1.494119 * t - 0.0598939 * t * t + 0.0061966 * t ** 3 - 0.000197 * t ** 4
    if 1920 <= year < 1941:
        t = year - 1920
        return 21.20 + 0.84493 * t - 0.076100 * t * t + 0.0020936 * t ** 3
    if 1941 <= year < 1961:
        t = year - 1950
        return 29.07 + 0.407 * t - t * t / 233 + t ** 3 / 2547
    if 1961 <= year < 1986:
        t = year - 1975
        return 45.45 + 1.067 * t - t * t / 260 - t ** 3 / 718
    if 1986 <= year < 2005:
        t = year - 2000
        return 63.86 + 0.3345 * t - 0.060374 * t * t + 0.0017275 * t ** 3 + 0.000651814 * t ** 4
    if 2005 <= year < 2050:
        t = year - 2000
        return 62.92 + 0.32217 * t + 0.005589 * t * t
    if 2050 <= year <= 2150:
        return -20 + 32 * ((year - 1820) / 100) ** 2 - 0.5628 * (2150 - year)
    t = (year - 1820) / 100
    return -20 + 32 * t * t


_VSOP_L0 = (
    (175347046, 0.0, 0.0), (3341656, 4.6692568, 6283.07585),
    (34894, 4.6261, 12566.1517), (3497, 2.7441, 5753.3849),
    (3418, 2.8289, 3.5231), (3136, 3.6277, 77713.7715),
    (2676, 4.4181, 7860.4194), (2343, 6.1352, 3930.2097),
    (1324, 0.7425, 11506.7698), (1273, 2.0371, 529.691),
    (1199, 1.1096, 1577.3435), (990, 5.233, 5884.927),
    (902, 2.045, 26.298), (857, 3.508, 398.149),
    (780, 1.179, 5223.694), (753, 2.533, 5507.553),
    (505, 4.583, 18849.228), (492, 4.205, 775.523),
    (357, 2.92, 0.067), (317, 5.849, 11790.629),
    (284, 1.899, 796.298), (271, 0.315, 10977.079),
    (243, 0.345, 5486.778), (206, 4.806, 2544.314),
    (205, 1.869, 5573.143), (202, 2.458, 6069.777),
    (156, 0.833, 213.299), (132, 3.411, 2942.463),
    (126, 1.083, 20.775), (115, 0.645, 0.98),
    (103, 0.636, 4694.003), (102, 0.976, 15720.839),
    (102, 4.267, 7.114), (99, 6.21, 2146.17),
    (98, 0.68, 155.42), (86, 5.98, 161000.69),
    (85, 1.3, 6275.96), (85, 3.67, 71430.7),
    (80, 1.81, 17260.15), (79, 3.04, 12036.46),
    (75, 1.76, 5088.63), (74, 3.5, 3154.69),
    (74, 4.68, 801.82), (70, 0.83, 9437.76),
    (62, 3.98, 8827.39), (61, 1.82, 7084.9),
    (57, 2.78, 6286.6), (56, 4.39, 14143.5),
    (56, 3.47, 6279.55), (52, 0.19, 12139.55),
    (52, 1.33, 1748.02), (51, 0.28, 5856.48),
    (49, 0.49, 1194.45), (41, 5.37, 8429.24),
    (41, 2.4, 19651.05), (39, 6.17, 10447.39),
    (37, 6.04, 10213.29), (37, 2.57, 1059.38),
    (36, 1.71, 2352.87), (36, 1.78, 6812.77),
    (33, 0.59, 17789.85), (30, 0.44, 83996.85),
    (30, 2.74, 1349.87), (25, 3.16, 4690.48),
)
_VSOP_L1 = (
    (628331966747, 0.0, 0.0), (206059, 2.678235, 6283.07585),
    (4303, 2.6351, 12566.1517), (425, 1.59, 3.523),
    (119, 5.796, 26.298), (109, 2.966, 1577.344),
    (93, 2.59, 18849.23), (72, 1.14, 529.69),
    (68, 1.87, 398.15), (67, 4.41, 5507.55),
    (59, 2.89, 5223.69), (56, 2.17, 155.42),
    (45, 0.4, 796.3), (36, 0.47, 775.52),
    (29, 2.65, 7.11), (21, 5.34, 0.98),
    (19, 1.85, 5486.78), (19, 4.97, 213.3),
    (17, 2.99, 6275.96), (16, 0.03, 2544.31),
    (16, 1.43, 2146.17), (15, 1.21, 10977.08),
    (12, 2.83, 1748.02), (12, 3.26, 5088.63),
    (12, 5.27, 1194.45), (12, 2.08, 4694.0),
    (11, 0.77, 553.57), (10, 1.3, 6286.6),
    (10, 4.24, 1349.87), (9, 2.7, 242.73),
    (9, 5.64, 951.72), (8, 5.3, 2352.87),
    (6, 2.65, 9437.76), (6, 4.67, 4690.48),
)
_VSOP_L2 = (
    (52919, 0.0, 0.0), (8720, 1.0721, 6283.0758),
    (309, 0.867, 12566.152), (27, 0.05, 3.52),
    (16, 5.19, 26.3), (16, 3.68, 155.42),
    (10, 0.76, 18849.23), (9, 2.06, 77713.77),
    (7, 0.83, 775.52), (5, 4.66, 1577.34),
    (4, 1.03, 7.11), (4, 3.44, 5573.14),
    (3, 5.14, 796.3), (3, 6.05, 5507.55),
    (3, 1.19, 242.73), (3, 6.12, 529.69),
    (3, 0.31, 398.15), (3, 2.28, 553.57),
    (2, 4.38, 5223.69), (2, 3.75, 0.98),
)
_VSOP_L3 = (
    (289, 5.844, 6283.076), (35, 0.0, 0.0),
    (17, 5.49, 12566.15), (3, 5.2, 155.42),
    (1, 4.72, 3.52), (1, 5.3, 18849.23),
    (1, 5.97, 242.73),
)
_VSOP_L4 = ((114, 3.142, 0.0), (8, 4.13, 6283.08), (1, 3.84, 12566.15))
_VSOP_L5 = ((1, 3.14, 0.0),)


def _vsop_sum(terms: tuple[tuple[float, float, float], ...], tau: float) -> float:
    return sum(a * math.cos(b + c * tau) for a, b, c in terms)


def sun_apparent_longitude(jd_tt: float) -> float:
    """基于 VSOP87 截断级数计算太阳视黄经，误差可控制在角秒级。"""
    tau = (jd_tt - 2451545.0) / 365250.0
    l = (
        _vsop_sum(_VSOP_L0, tau)
        + _vsop_sum(_VSOP_L1, tau) * tau
        + _vsop_sum(_VSOP_L2, tau) * tau ** 2
        + _vsop_sum(_VSOP_L3, tau) * tau ** 3
        + _vsop_sum(_VSOP_L4, tau) * tau ** 4
        + _vsop_sum(_VSOP_L5, tau) * tau ** 5
    ) / 1e8
    lon = (math.degrees(l) + 180.0) % 360.0
    t = (jd_tt - 2451545.0) / 36525.0
    omega = math.radians(125.04 - 1934.136 * t)
    return (lon - 0.00569 - 0.00478 * math.sin(omega)) % 360


@lru_cache(maxsize=1)
def _term_seconds() -> dict[int, tuple[int, ...]]:
    """solar_terms.csv 为东八区元旦零时起算的秒数，取最近整秒。

    Skyfield 1.55 读取 JPL DE440s，求地心视太阳在当日真黄道的黄经经过
    285° 起每隔 15° 的 TT 时刻。1972 至 2026 年按闰秒转 UTC，早期按
    星历库 ΔT 转 UT1，2027 年起用 delta_t_seconds(year) 估算。
    https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/de440s.bsp
    """
    with Path(__file__).with_name("solar_terms.csv").open(encoding="utf-8", newline="") as file:
        reader = csv.reader(file)
        if next(reader) != ["年", *(name for name, _ in TERMS)]:
            raise ValueError("节气表列序错误")
        result = {}
        for row in reader:
            year, *values = map(int, row)
            if (year in result or len(values) != 24 or not 0 < values[0] < values[-1] < 366 * 86400
                    or any(not 14 * 86400 < b - a < 16 * 86400 for a, b in zip(values, values[1:]))):
                raise ValueError(f"{year} 年节气表错误")
            result[year] = tuple(values)
        if set(result) != set(range(1899, 2103)):
            raise ValueError("节气表年份不完整")
        return result


@lru_cache(maxsize=256)
def solar_terms_of_year(year: int) -> tuple[tuple[str, datetime], ...]:
    """返回指定公历年按日期排序的二十四节气北京时间。"""
    seconds = _term_seconds().get(year)
    if seconds is not None:
        origin = datetime(year, 1, 1)
        return tuple((name, origin + timedelta(seconds=value))
                     for (name, _), value in zip(TERMS, seconds))
    # 项目支持范围外的延伸计算仍采用原有截断级数。
    result: list[tuple[str, datetime]] = []
    dt_seconds = delta_t_seconds(year)
    for idx, (name, target) in enumerate(TERMS):
        month, day = TERM_APPROX[idx]
        guess_utc = datetime(year, month, day, 12, 0, 0)
        jd_tt = julian_day(guess_utc) + dt_seconds / 86400
        for _ in range(8):
            lon = sun_apparent_longitude(jd_tt)
            diff = ((target - lon + 180) % 360) - 180
            jd_tt += diff / 0.98564736
        utc_dt = jd_to_datetime(jd_tt - dt_seconds / 86400)
        beijing = utc_dt + timedelta(hours=8)
        result.append((name, beijing))
    result.sort(key=lambda item: item[1])
    return tuple(result)


def get_solar_term(year: int, name: str) -> datetime:
    for term_name, dt in solar_terms_of_year(year):
        if term_name == name:
            return dt
    raise KeyError(name)


def lichun(year: int) -> datetime:
    return get_solar_term(year, "立春")


@lru_cache(maxsize=256)
def jie_boundaries(year: int) -> tuple[tuple[str, datetime], ...]:
    """返回指定年份的十二节边界。"""
    return tuple((n, dt) for n, dt in solar_terms_of_year(year) if n in JIE_BRANCH)


def surrounding_jie(dt: datetime) -> tuple[tuple[str, datetime], tuple[str, datetime]]:
    """找出出生时刻之前最近与之后最近的节。"""
    boundaries = []
    for y in (dt.year - 1, dt.year, dt.year + 1):
        boundaries.extend(jie_boundaries(y))
    boundaries.sort(key=lambda item: item[1])
    prev_b = boundaries[0]
    next_b = boundaries[-1]
    for name, bdt in boundaries:
        if bdt <= dt:
            prev_b = (name, bdt)
        else:
            next_b = (name, bdt)
            break
    return prev_b, next_b


def ganzhi_of_index(index: int) -> str:
    index %= 60
    return STEMS[index % 10] + BRANCHES[index % 12]


def year_ganzhi(year: int) -> tuple[int, int, str]:
    """按立春分界的年柱。"""
    stem = (year - 4) % 10
    branch = (year - 4) % 12
    return stem, branch, STEMS[stem] + BRANCHES[branch]


def day_ganzhi(d: date) -> tuple[int, int, str]:
    jdn = jdn_from_date(d.year, d.month, d.day)
    idx = (jdn + 49) % 60
    return idx % 10, idx % 12, STEMS[idx % 10] + BRANCHES[idx % 12]


def get_four_pillars(dt: datetime) -> dict:
    """根据北京时间排定年月日时四柱。日柱以子初换日，即二十三时后进次日。"""
    # 年柱与月柱以节气分界
    solar_year = dt.year
    if dt < lichun(dt.year):
        solar_year -= 1
    y_stem, y_branch, y_gz = year_ganzhi(solar_year)

    prev_jie, next_jie = surrounding_jie(dt)
    month_branch = JIE_BRANCH[prev_jie[0]]
    month_order = (month_branch - 2) % 12
    m_stem = (y_stem % 5 * 2 + 2 + month_order) % 10
    m_branch = month_branch
    m_gz = STEMS[m_stem] + BRANCHES[m_branch]

    day_date = dt.date()
    if dt.hour >= 23:
        day_date = day_date + timedelta(days=1)
    d_stem, d_branch, d_gz = day_ganzhi(day_date)

    hour_branch = ((dt.hour + 1) // 2) % 12
    h_stem = (d_stem % 5 * 2 + hour_branch) % 10
    h_gz = STEMS[h_stem] + BRANCHES[hour_branch]

    month_name = MONTH_NAMES[month_order]
    return {
        "solar_year": solar_year,
        "year": {"stem": y_stem, "branch": y_branch, "gz": y_gz},
        "month": {"stem": m_stem, "branch": m_branch, "gz": m_gz, "name": month_name, "order": month_order},
        "day": {"stem": d_stem, "branch": d_branch, "gz": d_gz, "date": day_date.isoformat()},
        "hour": {"stem": h_stem, "branch": hour_branch, "gz": h_gz},
        "prev_jie": {"name": prev_jie[0], "time": prev_jie[1].strftime("%Y-%m-%d %H:%M")},
        "next_jie": {"name": next_jie[0], "time": next_jie[1].strftime("%Y-%m-%d %H:%M")},
    }


MAJOR_TERMS = {"雨水", "春分", "谷雨", "小满", "夏至", "大暑", "处暑", "秋分", "霜降", "小雪", "冬至", "大寒"}
_LUNAR_DAY_NAMES = [
    "初一", "初二", "初三", "初四", "初五", "初六", "初七", "初八", "初九", "初十",
    "十一", "十二", "十三", "十四", "十五", "十六", "十七", "十八", "十九", "二十",
    "廿一", "廿二", "廿三", "廿四", "廿五", "廿六", "廿七", "廿八", "廿九", "三十",
]


def _new_moon_jde(k: int) -> float:
    """Meeus 新月时刻，返回力学时儒略日。"""
    t = k / 1236.85
    jde = 2451550.09766 + 29.530588861 * k + 0.00015437 * t * t - 0.000000150 * t ** 3 + 0.00000000073 * t ** 4
    e = 1 - 0.002516 * t - 0.0000074 * t * t
    m = math.radians(2.5534 + 29.10535670 * k - 0.0000014 * t * t - 0.00000011 * t ** 3)
    mp = math.radians(201.5643 + 385.81693528 * k + 0.0107582 * t * t + 0.00001238 * t ** 3 - 0.000000058 * t ** 4)
    f = math.radians(160.7108 + 390.67050284 * k - 0.0016118 * t * t - 0.00000227 * t ** 3 + 0.000000011 * t ** 4)
    omega = math.radians(124.7746 - 1.56375588 * k + 0.0020672 * t * t + 0.00000215 * t ** 3)
    corr = (
        -0.40720 * math.sin(mp) + 0.17241 * e * math.sin(m) + 0.01608 * math.sin(2 * mp)
        + 0.01039 * math.sin(2 * f) + 0.00739 * e * math.sin(mp - m)
        - 0.00514 * e * math.sin(mp + m) + 0.00208 * e * e * math.sin(2 * m)
        - 0.00111 * math.sin(mp - 2 * f) - 0.00057 * math.sin(mp + 2 * f)
        + 0.00056 * e * math.sin(2 * mp + m) - 0.00042 * math.sin(3 * mp)
        + 0.00042 * e * math.sin(m + 2 * f) + 0.00038 * e * math.sin(m - 2 * f)
        - 0.00024 * e * math.sin(2 * mp - m) - 0.00017 * math.sin(omega)
        - 0.00007 * math.sin(mp + 2 * m) + 0.00004 * math.sin(2 * mp - 2 * f)
        + 0.00004 * math.sin(3 * m) + 0.00003 * math.sin(mp + m - 2 * f)
        + 0.00003 * math.sin(2 * mp + 2 * f) - 0.00003 * math.sin(mp + m + 2 * f)
        + 0.00003 * math.sin(mp - m + 2 * f) - 0.00002 * math.sin(mp - m - 2 * f)
        - 0.00002 * math.sin(3 * mp + m) + 0.00002 * math.sin(4 * mp)
    )
    # 行星摄动修正，用于消除新月时刻数分钟级偏差，避免朔日跨午夜时日期错位
    planetary = (
        (299.77 + 0.107408 * k - 0.009173 * t * t, 0.000325),
        (251.88 + 0.016321 * k, 0.000165),
        (251.83 + 26.651886 * k, 0.000164),
        (349.42 + 36.412478 * k, 0.000126),
        (84.66 + 18.206239 * k, 0.000110),
        (141.74 + 53.303771 * k, 0.000062),
        (207.14 + 2.453732 * k, 0.000060),
        (154.84 + 7.306860 * k, 0.000056),
        (34.52 + 27.261239 * k, 0.000047),
        (207.19 + 0.121824 * k, 0.000042),
        (291.34 + 1.844379 * k, 0.000040),
        (161.72 + 24.198154 * k, 0.000037),
        (239.56 + 25.513099 * k, 0.000035),
        (331.55 + 3.592518 * k, 0.000023),
    )
    corr += sum(amp * math.sin(math.radians(arg)) for arg, amp in planetary)
    return jde + corr


@lru_cache(maxsize=512)
def _new_moon_beijing(k: int) -> datetime:
    jde = _new_moon_jde(k)
    year_est = int(2000 + k / 12.3685)
    jd_utc = jde - delta_t_seconds(year_est) / 86400
    return jd_to_datetime(jd_utc) + timedelta(hours=8)


def _almanac_time(dt: datetime) -> datetime:
    """仅编排农历时折算历书采用的子午线。1914–1928 北京地方平时，东经116°25′。"""
    if 1914 <= dt.year < 1929:
        return dt - timedelta(minutes=14, seconds=20)
    return dt


def _almanac_moon(k: int) -> datetime:
    return _almanac_time(_new_moon_beijing(k))


def _new_moon_index_near(dt: datetime) -> int:
    jd_utc = julian_day(dt - timedelta(hours=8))
    return math.floor((jd_utc - 2451550.09766) / 29.530588861)


def _new_moon_before(dt: datetime) -> tuple[int, datetime]:
    k = _new_moon_index_near(dt)
    target = dt.date()
    while _almanac_moon(k).date() > target:
        k -= 1
    while _almanac_moon(k + 1).date() <= target:
        k += 1
    return k, _almanac_moon(k)


@lru_cache(maxsize=64)
def _major_terms_between(start_year: int, end_year: int) -> tuple[datetime, ...]:
    terms: list[datetime] = []
    for year in range(start_year, end_year + 1):
        for name, dt in solar_terms_of_year(year):
            if name in MAJOR_TERMS:
                terms.append(_almanac_time(dt))
    terms.sort()
    return tuple(terms)


def lunar_date(dt: datetime) -> dict:
    """把北京时间换算为农历日期，返回农历年、月、日与是否闰月。"""
    d = dt.date()
    # 先确定当前日期落在哪一个十一月，即冬至所在月
    ws_dt = get_solar_term(d.year, "冬至")
    ws_year = d.year
    k11, start11 = _new_moon_before(_almanac_time(ws_dt))
    if d < start11.date():
        ws_year -= 1
        ws_dt = get_solar_term(ws_year, "冬至")
        k11, start11 = _new_moon_before(_almanac_time(ws_dt))

    next_ws = get_solar_term(ws_year + 1, "冬至")
    k_next11, _ = _new_moon_before(_almanac_time(next_ws))
    major_terms = _major_terms_between(ws_year - 1, ws_year + 2)

    prev_num = 11
    prev_ly = ws_year
    leap_used = False
    # 一岁从今年冬至所在月到明年冬至所在月：十三个月方有闰月，十二个月不置闰。
    # 若只按月内无中气判断，遇中气与合朔同日的年份会误置闰月。
    need_leap = (k_next11 - k11) == 13
    for k in range(k11, k_next11):
        start = _almanac_moon(k)
        end = _almanac_moon(k + 1)
        # 农历以朔日整日为月首，中气与合朔同日时归入新月，故按日期比较
        has_major = any(start.date() <= term.date() < end.date() for term in major_terms)
        is_leap = need_leap and not has_major and not leap_used
        if k == k11:
            num, ly = 11, ws_year
        elif is_leap:
            leap_used = True
            num, ly = prev_num, prev_ly
        elif prev_num == 12:
            num, ly = 1, prev_ly + 1
        else:
            num, ly = prev_num + 1, prev_ly
        if start.date() <= d < end.date():
            day = (d - start.date()).days + 1
            month_name = ("闰" if is_leap else "") + MONTH_NAMES[num - 1]
            day_name = _LUNAR_DAY_NAMES[day - 1]
            return {
                "year": ly,
                "month": num,
                "day": day,
                "is_leap": is_leap,
                "month_name": month_name,
                "day_name": day_name,
                "year_gz": year_ganzhi(ly)[2],
                "text": f"农历{year_ganzhi(ly)[2]}年{month_name}{day_name}",
            }
        prev_num, prev_ly = num, ly
    raise ValueError("农历换算超出可计算范围")


def today_info(now: datetime | None = None) -> dict:
    now = now or datetime.now()
    pillars = get_four_pillars(now)
    return {
        "date": now.strftime("%Y年%m月%d日"),
        "weekday": "星期" + "一二三四五六日"[now.weekday()],
        "year_gz": pillars["year"]["gz"],
        "month_gz": pillars["month"]["gz"],
        "day_gz": pillars["day"]["gz"],
        "hour_gz": pillars["hour"]["gz"],
        "month_name": pillars["month"]["name"],
    }
