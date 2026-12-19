"""Builds test data: unique users (Faker + static profile) and product data from JSON."""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from functools import lru_cache

from faker import Faker

from utils.config import ROOT_DIR

DATA_DIR = ROOT_DIR / "test_data"
_faker = Faker("en_IN")


@lru_cache(maxsize=None)
def load_json(file_name: str) -> dict:
    with (DATA_DIR / file_name).open(encoding="utf-8") as fh:
        return json.load(fh)


@dataclass
class User:
    first_name: str
    last_name: str
    email: str
    password: str
    title: str
    birth_date: str
    birth_month: str
    birth_year: str
    company: str
    address1: str
    address2: str
    country: str
    state: str
    city: str
    zipcode: str
    mobile_number: str

    @property
    def name(self) -> str:
        """Display name entered at sign-up and shown as 'Logged in as <name>'."""
        return f"{self.first_name} {self.last_name}"

    def as_api_form(self) -> dict:
        """Form fields expected by POST /api/createAccount."""
        return {
            "name": self.name, "email": self.email, "password": self.password,
            "title": self.title, "birth_date": self.birth_date,
            "birth_month": self.birth_month, "birth_year": self.birth_year,
            "firstname": self.first_name, "lastname": self.last_name,
            "company": self.company, "address1": self.address1, "address2": self.address2,
            "country": self.country, "zipcode": self.zipcode, "state": self.state,
            "city": self.city, "mobile_number": self.mobile_number,
        }


def build_user() -> User:
    """A new, unique user for every call (safe for parallel runs)."""
    profile = {k: v for k, v in load_json("user_profile.json").items() if not k.startswith("_")}
    unique = uuid.uuid4().hex[:10]
    return User(
        first_name=_faker.first_name(),
        last_name=_faker.last_name(),
        email=f"autotest.{unique}@example.com",
        password=f"Pw!{uuid.uuid4().hex[:12]}",
        **profile,
    )


def product_data() -> dict:
    return load_json("products.json")
