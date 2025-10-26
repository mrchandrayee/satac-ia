from typing import List, Optional
from bson import ObjectId
from fastapi import HTTPException
from app.db.mongo import db
from app.models.item import Item
from app.schemas.item import ItemCreate, ItemUpdate

class ItemInDB(Item):
    id: str

async def create_item(item: ItemCreate) -> ItemInDB:
    item_dict = item.dict()
    result = await db.items.insert_one(item_dict)
    item_in_db = ItemInDB(**item_dict, id=str(result.inserted_id))
    return item_in_db

async def get_item(item_id: str) -> Optional[ItemInDB]:
    item = await db.items.find_one({"_id": ObjectId(item_id)})
    if item is not None:
        return ItemInDB(**item, id=str(item["_id"]))
    return None

async def get_items(skip: int = 0, limit: int = 10) -> List[ItemInDB]:
    items = []
    async for item in db.items.find().skip(skip).limit(limit):
        items.append(ItemInDB(**item, id=str(item["_id"])))
    return items

async def update_item(item_id: str, item_update: ItemUpdate) -> ItemInDB:
    item = await get_item(item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    
    update_data = item_update.dict(exclude_unset=True)
    await db.items.update_one({"_id": ObjectId(item_id)}, {"$set": update_data})
    updated_item = await get_item(item_id)
    return updated_item

async def delete_item(item_id: str) -> None:
    result = await db.items.delete_one({"_id": ObjectId(item_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Item not found")