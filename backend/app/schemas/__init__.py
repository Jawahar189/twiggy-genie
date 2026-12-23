from pydantic import BaseModel, ConfigDict, EmailStr, Field

from ..models import Cart, Diet, Dish, Profile, Restaurant


class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class Signup(Profile, Login):
    pass


class Message(BaseModel):
    message: str = Field(min_length=1, max_length=500)


class Empty(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Filters(Empty):
    query: str | None = None
    cuisine: str | None = None
    veg: bool = False
    diet: Diet | None = None
    max_price: float | None = Field(None, ge=0)
    min_rating: float = 0
    min_spice: int = 0
    max_spice: int = 5
    max_eta: int | None = Field(None, ge=0)
    exclude_allergens: list[str] = []
    restaurant_id: str | None = None


class MenuRequest(Filters):
    restaurant_id: str


class Search(BaseModel):
    restaurants: list[Restaurant]
    matches: list[Dish]


class Menu(BaseModel):
    dishes: list[Dish]


class Change(Empty):
    dish_id: str
    quantity: int = Field(1, ge=0, le=100)
    set: bool = False
    replace_dish_id: str | None = None


class Preview(Cart):
    confirmation_id: str
    expires_at: int
    requires_extra_confirmation: bool


class Confirm(Empty):
    confirmation_id: str


class Placed(BaseModel):
    total: int
    order_id: str | None = None
    created_at: int | None = None
    status: str | None = None
    confirmation_id: str | None = None
    requires_extra_confirmation: bool = False
    items: list[dict] | None = None
    eta_minutes: int | None = None
    over_budget: bool | None = None


class Lookup(Empty):
    order_id: str | None = None
