from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from models import Product, ProductInDB, OrderCreate, Order, OrderItem
from database import db
from typing import List
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="GUPIO Inventory API")

# CORS for React
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def seed_data():
    # Clear existing
    await db.products.delete_many({})
    # Add samples
    samples = [
        Product(name="Parking Sensor", price=150.0, stock=5, category="hardware"),
        Product(name="Valet Tag", price=25.0, stock=15, category="accessory"),
        Product(name="Smart Lock", price=200.0, stock=8, category="hardware"),
        Product(name="RFID Card", price=10.0, stock=50, category="accessory"),
    ]
    for p in samples:
        result = await db.products.insert_one(p.dict())
        print(f"Seeded product: {p.name}")

# GET /api/products
@app.get("/api/products", response_model=List[ProductInDB])
async def get_products():
    products = []
    async for doc in db.products.find():
        doc["_id"] = str(doc["_id"])
        products.append(ProductInDB(**doc))
    return products

@app.post("/api/orders", response_model=Order)
async def create_order(order: OrderCreate):
    session = await db.client.start_session()
    try:
        await session.start_transaction()
        
        total = 0.0
        populated_items = []
        async for item in order.items:
            product = await db.products.find_one({"_id": ObjectId(item.product_id)})
            if not product or product["stock"] < item.qty:
                raise HTTPException(400, f"Insufficient stock for {product.get('name', 'Product')}")
            
            populated = OrderItem(
                product_id=str(product["_id"]),
                qty=item.qty,
                name=product["name"],
                price=product["price"]
            )
            populated_items.append(populated)
            total += product["price"] * item.qty
        
        # Reduce stock
        for item in populated_items:
            await db.products.update_one(
                {"_id": ObjectId(item.product_id)},
                {"$inc": {"stock": -item.qty}},
                session=session
            )
        
        order_doc = {
            "items": [i.dict() for i in populated_items],
            "total_amount": total,
            "status": "pending"
        }
        result = await db.orders.insert_one(order_doc, session=session)
        order_doc["_id"] = str(result.inserted_id)
        
        await session.commit_transaction()
        return Order(**order_doc)
    
    except Exception as e:
        await session.abort_transaction()
        raise HTTPException(400, str(e))
    finally:
        await session.close()

@app.get("/api/orders", response_model=List[Order])
async def get_orders():
    orders = []
    async for doc in db.orders.find().sort("createdAt", -1):
        doc["_id"] = str(doc["_id"])
        orders.append(Order(**doc))
    return orders

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)