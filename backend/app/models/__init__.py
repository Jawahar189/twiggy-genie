from typing import Literal

from pydantic import BaseModel, Field, model_validator

CENTERS = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.076, 72.8777),
    "Delhi": (28.6139, 77.209),
    "Hyderabad": (17.385, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}
Diet = Literal["veg", "nonveg", "jain", "eggetarian"]


class Profile(BaseModel):
    city: str
    diet: Diet
    allergens: list[str] = Field(default_factory=list, max_length=30)
    budget: int = Field(default=500, ge=0)
    address: str | None = Field(default=None, max_length=120)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def location(self):
        if self.city not in CENTERS or (self.lat is None) != (self.lng is None):
            raise ValueError("Invalid delivery location")
        return self


class Dish(BaseModel):
    id: str
    restaurant_id: str
    name: str
    price: int
    rating: float
    allergens: list[str]
    veg_type: str
    jain_friendly: bool
    spice_level: int
    prep_minutes: int
    eta_minutes: int


class Restaurant(BaseModel):
    id: str
    city: str
    name: str
    cuisine: str
    rating: float
    is_open: bool
    eta_minutes: int
    min_price: int


class Line(Dish):
    quantity: int


class Cart(BaseModel):
    items: list[Line]
    total: int
    eta_minutes: int
    over_budget: bool


class Order(Cart):
    order_id: str
    created_at: int
    status: str
