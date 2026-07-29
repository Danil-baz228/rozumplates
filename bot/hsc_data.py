from __future__ import annotations

from dataclasses import dataclass


WHOLE_REGION = "Весь регіон"


@dataclass(frozen=True)
class Region:
    id: str
    name: str


@dataclass(frozen=True)
class VehicleType:
    value: str
    title: str


REGIONS: list[Region] = [
    Region("1", "АР Крим"),
    Region("2", "Вінницька"),
    Region("3", "Волинська"),
    Region("4", "Дніпропетровська"),
    Region("5", "Донецька"),
    Region("6", "Житомирська"),
    Region("7", "Закарпатська"),
    Region("8", "Запорізька"),
    Region("9", "Івано-Франківська"),
    Region("26", "м. Київ"),
    Region("10", "Київська"),
    Region("11", "Кіровоградська"),
    Region("12", "Луганська"),
    Region("13", "Львівська"),
    Region("14", "Миколаївська"),
    Region("15", "Одеська"),
    Region("16", "Полтавська"),
    Region("17", "Рівненська"),
    Region("18", "Сумська"),
    Region("19", "Тернопільська"),
    Region("20", "Харківська"),
    Region("21", "Херсонська"),
    Region("22", "Хмельницька"),
    Region("23", "Черкаська"),
    Region("24", "Чернівецька"),
    Region("25", "Чернігівська"),
]


REGION_BY_ID = {region.id: region for region in REGIONS}


TSC_BY_REGION: dict[str, list[str]] = {
    "1": [],
    "2": ["0541", "0542", "0543", "0544", "0545", "0546"],
    "3": ["0741", "0742", "0743", "0744"],
    "4": ["1241", "1242", "1243", "1244", "1245", "1246", "1247", "1248", "1249"],
    "5": ["1451", "1452"],
    "6": ["1841", "1842", "1843", "1844", "1845"],
    "7": ["2141", "2142", "2143", "2144", "2146"],
    "8": ["2341", "2342", "2343", "2344", "2346", "2348"],
    "9": ["2641", "2642", "2643", "2644", "2645"],
    "26": ["8041", "8043", "8044", "8045", "8046", "8047", "8048"],
    "10": ["3241", "3242", "3243", "3244", "3245", "3246", "3247", "3248", "3249"],
    "11": ["3541", "3542", "3543", "3544", "3545"],
    "12": ["4443"],
    "13": ["4641", "4642", "4643", "4644", "4645", "4646", "4647", "4648", "4649", "4650", "4651"],
    "14": ["4841", "4842", "4843", "4844", "4845"],
    "15": ["5141", "5142", "5143", "5144", "5145", "5146", "5147", "5148", "5149", "5150", "5151", "5152", "5153"],
    "16": ["5341", "5342", "5343", "5344", "5345", "5346", "5347", "5348"],
    "17": ["5641", "5642", "5643", "5644"],
    "18": ["5941", "5942", "5943", "5944", "5945", "5946"],
    "19": ["6141", "6142", "6143", "6144", "6145"],
    "20": ["6341", "6342", "6343", "6344", "6345", "6346", "6347", "6348", "6349", "6350"],
    "21": ["6541", "6542", "6543", "6544", "6545"],
    "22": ["6841", "6842", "6843", "6844", "6845"],
    "23": ["7141", "7142", "7143", "7144", "7145"],
    "24": ["7341", "7342", "7343", "7344", "7345"],
    "25": ["7441", "7442", "7443", "7444"],
}


VEHICLE_TYPES: list[VehicleType] = [
    VehicleType("all", "Будь-який тип"),
    VehicleType("light_car_and_truck", "Легковий, вантажний"),
    VehicleType("motorbike", "Мотоцикл"),
    VehicleType("moped", "Мопед"),
    VehicleType("electric_car", "Електромобіль"),
    VehicleType("electric_motorcycle", "Електромотоцикл"),
    VehicleType("electric_moped", "Електромопед"),
    VehicleType("prichip", "Причіп"),
]


VEHICLE_BY_VALUE = {vehicle.value: vehicle for vehicle in VEHICLE_TYPES}


def region_name(region_id: str) -> str:
    return REGION_BY_ID.get(region_id, Region(region_id, region_id)).name


def vehicle_title(vehicle_value: str) -> str:
    return VEHICLE_BY_VALUE.get(vehicle_value, VehicleType(vehicle_value, vehicle_value)).title


def tsc_title(tsc_code: str) -> str:
    if tsc_code == "all":
        return WHOLE_REGION
    if tsc_code.startswith("ТСЦ "):
        return tsc_code
    return f"ТСЦ {tsc_code}"


def tsc_value_for_hsc(tsc_code: str) -> str:
    return WHOLE_REGION if tsc_code == "all" else tsc_title(tsc_code)


def tsc_options(region_id: str) -> list[tuple[str, str]]:
    return [("all", WHOLE_REGION)] + [(code, tsc_title(code)) for code in TSC_BY_REGION.get(region_id, [])]

