from pydantic import BaseModel
from typing import Optional

class Item(BaseModel):
    id: Optional[str] = None
    name: str
    description: Optional[str] = None
    price: float
    quantity: int

    class Config:
        schema_extra = {
            "example": {
                "name": "Sample Item",
                "description": "This is a sample item.",
                "price": 9.99,
                "quantity": 100
            }
        }