"""Moduł detekcji wirtualnych biur, coworkingów i adresów masowej rejestracji."""

import re
from typing import Optional, Tuple

from src.domain.dictionaries.virtual_offices_catalog import (
    KNOWN_MASS_REGISTRATION_PATTERNS,
    detect_virtual_office,
)

# Słowa i frazy kluczowe w nazwach lokali, adresach lub siedzibach
VIRTUAL_OFFICE_KEYWORDS = (
    "wirtualne biuro",
    "wirtualny adres",
    "biuro wirtualne",
    "cowork",
    "coworking",
    "business center",
    "centrum biznesowe",
    "ready office",
    "serviced office",
    "office hub",
    "hub biznesowy",
    "smart office",
    "biuro na godziny",
    "adres do rejestracji",
)

COMPILED_PATTERNS = [re.compile(p, re.IGNORECASE) for p in KNOWN_MASS_REGISTRATION_PATTERNS]


def is_virtual_office_or_mass_address(adres: Optional[str]) -> Tuple[bool, Optional[str]]:
    """
    Sprawdza, czy podany adres wskazuje na wirtualne biuro lub adres masowej rejestracji podmiotów.
    Zwraca: (czy_wykryto, uzasadnienie)
    """
    return detect_virtual_office(adres)


def check_address_density_in_db(adres: Optional[str], db_records_count: int) -> Tuple[bool, Optional[str]]:
    """
    Sprawdza, czy ten sam adres pojawia się wielokrotnie w wewnętrznej bazie weryfikacji.
    """
    if db_records_count >= 5:
        return True, f"Pod tym samym adresem zarejestrowano w systemie już {db_records_count} różnych podmiotów (zagęszczenie podmiotów)"
    return False, None
