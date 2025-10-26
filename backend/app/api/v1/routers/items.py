from fastapi import APIRouter, HTTPException, Depends
from app.models.item import Item
from app.schemas.item import ItemCreate, ItemUpdate
from app.crud.item import create_item, get_item, update_item, delete_item
from app.db.mongo import get_db

router = APIRouter()

@router.post("/", response_model=Item)
async def create_item_route(item: ItemCreate, db=Depends(get_db)):
    db_item = await create_item(db, item)
    if db_item is None:
        raise HTTPException(status_code=400, detail="Item could not be created")
    return db_item

@router.get("/{item_id}", response_model=Item)
async def read_item(item_id: str, db=Depends(get_db)):
    db_item = await get_item(db, item_id)
    if db_item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return db_item

@router.put("/{item_id}", response_model=Item)
async def update_item_route(item_id: str, item: ItemUpdate, db=Depends(get_db)):
    db_item = await update_item(db, item_id, item)
    if db_item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return db_item

@router.delete("/{item_id}", response_model=dict)
async def delete_item_route(item_id: str, db=Depends(get_db)):
    result = await delete_item(db, item_id)
    if not result:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"detail": "Item deleted successfully"}