from pydantic import BaseModel, Field, EmailStr
from typing import List
from bson import ObjectId

class Product(BaseModel):
    name: str
    price: float
    stock: int = Field(ge=0)
    category: str = "general"

class ProductInDB(Product):
    id: str  # For API responses

class OrderItem(BaseModel):
    product_id: str
    qty: int = Field(ge=1)
    name: str  # Populated from product
    price: float

class OrderCreate(BaseModel):
    items: List[OrderItem]

class Order(OrderCreate):
    total_amount: float
    status: str = "pending"
    id: str