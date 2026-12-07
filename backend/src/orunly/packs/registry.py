"""Registry of installed Country/City Packs."""

from orunly.domain.models import CityPack
from orunly.packs.munich import MUNICH_PACK

_PACKS: dict[str, CityPack] = {
    MUNICH_PACK.city_id: MUNICH_PACK,
}


def list_city_packs() -> list[CityPack]:
    return list(_PACKS.values())


def get_city_pack(city_id: str) -> CityPack | None:
    return _PACKS.get(city_id)
