import json
import csv
import os
from datetime import datetime, timedelta

import pandas as pd
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import sessionmaker, relationship, declarative_base


DATABASE_URL = "postgresql://postgres:admin123@localhost:5432/testsalss"

TAX_RATE_PERCENT = 8.5  
LOG_FILE = 'failed_orders.txt'
PRODUCTS_JSON_FILE = 'products.json'

try:
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine)
    session = Session()
    Base = declarative_base()
except Exception as e:
    print(f"    Error connecting to the database: {e}")
    print(" Please check your DATABASE_URL in the script.")
    exit()

class Customer(Base):
    __tablename__ = 'customers'
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True)
    orders = relationship("Order", back_populates="customer")

class Product(Base):
    __tablename__ = 'products'
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False, unique=True)
    price = Column(Float, nullable=False)
    stock = Column(Integer, nullable=False)

class Order(Base):
    __tablename__ = 'orders'
    id = Column(Integer, primary_key=True)
    customer_id = Column(Integer, ForeignKey('customers.id'))
    order_date = Column(DateTime, default=datetime.utcnow)
    status = Column(String(20), default='completed')
    subtotal = Column(Float)
    discount_amount = Column(Float, default=0.0)
    tax_amount = Column(Float)
    final_amount = Column(Float)
    customer = relationship("Customer", back_populates="orders")
    items = relationship("OrderItem", back_populates="order")

class OrderItem(Base):
    __tablename__ = 'order_items'
    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey('orders.id'))
    product_id = Column(Integer, ForeignKey('products.id'))
    quantity = Column(Integer, nullable=False)
    price_per_unit = Column(Float, nullable=False)
    order = relationship("Order", back_populates="items")
    product = relationship("Product")



def setup_database():
    print("Setting up database tables...")
    Base.metadata.create_all(engine)
    print("Database tables created successfully.")

def create_sample_json_file():
    if not os.path.exists(PRODUCTS_JSON_FILE):
        print(f"'{PRODUCTS_JSON_FILE}' not found. Creating a sample file.")
        sample_data = [
            {"name": "Laptop Pro 15", "price": 1299.99, "stock": 50},
            {"name": "Wireless Mouse", "price": 25.50, "stock": 200},
            {"name": "Mechanical Keyboard", "price": 75.00, "stock": 100},
            {"name": "4K UHD Monitor", "price": 350.00, "stock": 75},
            {"name": "USB-C Hub", "price": 45.99, "stock": 150}
        ]
        with open(PRODUCTS_JSON_FILE, 'w') as f:
            json.dump(sample_data, f, indent=2)

def import_products_from_json():
    print(f"\nImporting products from '{PRODUCTS_JSON_FILE}'...")
    with open(PRODUCTS_JSON_FILE, 'r') as f:
        products_data = json.load(f)
    
    for p_data in products_data:
        if not session.query(Product).filter_by(name=p_data['name']).first():
            product = Product(name=p_data['name'], price=p_data['price'], stock=p_data['stock'])
            session.add(product)
    session.commit()
    print(" Products imported.")

def log_failed_order(reason):
    with open(LOG_FILE, 'a') as f:
        f.write(f"[{datetime.now()}] FAILED ORDER: {reason}\n")
    print(f" Failed order logged to '{LOG_FILE}'.")

def export_sales_to_csv():
    filename = f"sales_export_{datetime.now().strftime('%Y_%m_%d')}.csv"
    orders = session.query(Order).all()
    if not orders:
        print("\nNo sales data to export.")
        return
        
    print(f"\nExporting {len(orders)} orders to '{filename}'...")
    with open(filename, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['order_id', 'customer_id', 'order_date', 'final_amount', 'status'])
        for order in orders:
            writer.writerow([order.id, order.customer_id, order.order_date, order.final_amount, order.status])
    print(f" Sales data exported to '{filename}'.")

# def add_product(name, price, stock):
#     """Adds a new product to the database if it doesn't already exist."""
#     existing = session.query(Product).filter_by(name=name).first()
#     if existing:
#         print(f" Product '{name}' already exists.")
#         return existing
#     new_product = Product(name=name, price=price, stock=stock)
#     session.add(new_product)
#     session.commit()
#     print(f"Product '{name}' added with ID: {new_product.id}")
#     return new_product

def add_product(name, price, stock):

    existing = session.query(Product).filter_by(name=name).first()
    if existing:
        print(f"⚠ Product '{name}' already exists in database.")
        return existing

    new_product = Product(name=name, price=price, stock=stock)
    session.add(new_product)
    session.commit()
    print(f"Product '{name}' added to database with ID: {new_product.id}")

    if os.path.exists(PRODUCTS_JSON_FILE):
        with open(PRODUCTS_JSON_FILE, 'r') as f:
            try:
                products = json.load(f)
            except json.JSONDecodeError:
                products = []
    else:
        products = []

    products.append({
        "id": new_product.id,
        "name": name,
        "price": price,
        "stock": stock
    })

    with open(PRODUCTS_JSON_FILE, 'w') as f:
        json.dump(products, f, indent=2)

    print(f"Product '{name}' also saved to {PRODUCTS_JSON_FILE}")

    return new_product

def add_customer(name, email):
    if not session.query(Customer).filter_by(email=email).first():
        new_customer = Customer(name=name, email=email)
        session.add(new_customer)
        session.commit()
        print(f"Customer '{name}' added with ID: {new_customer.id}")
        return new_customer
    return session.query(Customer).filter_by(email=email).first()

def simulate_order(customer_id, product_quantities: dict, discount_percent=0.0):
    print(f"\n Simulating order for customer {customer_id} with discount {discount_percent}%...")
    subtotal = 0.0
    try:
        for product_id, quantity in product_quantities.items():
            product = session.query(Product).get(product_id)
            if product.stock < quantity:
                raise ValueError(f"Insufficient stock for '{product.name}' (Requested: {quantity}, Available: {product.stock})")

        new_order = Order(customer_id=customer_id)
        session.add(new_order)
        session.flush() 

        for product_id, quantity in product_quantities.items():
            product = session.query(Product).get(product_id)
            
            item_subtotal = product.price * quantity
            order_item = OrderItem(order_id=new_order.id, product_id=product.id, quantity=quantity, price_per_unit=product.price)
            session.add(order_item)
            
            
            product.stock -= quantity
            subtotal += item_subtotal
            
       
        new_order.subtotal = subtotal
        new_order.discount_amount = subtotal * (discount_percent / 100)
        total_after_discount = new_order.subtotal - new_order.discount_amount
        new_order.tax_amount = total_after_discount * (TAX_RATE_PERCENT / 100)
        new_order.final_amount = total_after_discount + new_order.tax_amount

        session.commit()
        print(f"Order #{new_order.id} successful! Final amount: ${new_order.final_amount:.2f}")

    except Exception as e:
        session.rollback()
        print(f"Order Failed: {e}")
        log_failed_order(str(e))

def view_inventory():
    products = session.query(Product).order_by(Product.id).all()
    print("\n---Current Inventory ---")
    for p in products:
        print(f"ID: {p.id} | {p.name:<25} | Price: ${p.price:<8.2f} | Stock: {p.stock}")
    print("---------------------------\n")

def generate_sales_analytics():
    """Generates and displays key sales metrics using Pandas."""
    print("\n---Generating Sales Analytics ---")
    orders_df = pd.read_sql(session.query(Order).statement, engine)
    
    if orders_df.empty:
        print("No order data available.")
        return
        
    total_revenue = orders_df['final_amount'].sum()
    total_orders = len(orders_df)
    
    print(f"Total Revenue:   ${total_revenue:,.2f}")
    print(f"Total Orders:    {total_orders}")
    print("---------------------------------------\n")

if __name__ == "__main__":
    print("--- E-Commerce Simulator Start ---")

    setup_database()
    create_sample_json_file()

    session.query(OrderItem).delete()
    session.query(Order).delete()
    session.query(Product).delete()
    session.query(Customer).delete()
    session.commit()
    print("\n Cleared old data for a fresh start.")


      
    add_product("Gaming Headset", 89.99, 40)
    add_product("Smartphone Stand", 19.99, 100)

    
    import_products_from_json()
    customer1 = add_customer("Alice Smith", "alice@example.com")
    customer2 = add_customer("Bob Johnson", "bob@example.com")
    view_inventory()
    
   
    simulate_order(customer1.id, product_quantities={1: 1, 2: 1})
    
    
    simulate_order(customer2.id, product_quantities={3: 1, 4: 1}, discount_percent=10)
    
    
    simulate_order(customer1.id, product_quantities={4: 100})

    
    view_inventory() 
    generate_sales_analytics() 
    export_sales_to_csv() 

   
    session.close()
    print("\n--- E-Commerce Simulator Finished ---")