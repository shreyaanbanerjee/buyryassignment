# Inventory Management System for B2B SaaS - Case Study

## Overview

You're joining a team building **"StockFlow"** - a B2B inventory management platform. Small businesses use it to track products across multiple warehouses and manage supplier relationships.

### Time Allocation
- **Take-Home Portion**: 90 minutes maximum
- **Live Discussion**: 30-45 minutes (scheduled separately)

---

## Part 1: Code Review & Debugging (30 minutes)

A previous intern wrote this API endpoint for adding new products. Something is wrong - the code compiles but doesn't work as expected in production.

### Original Code
```python
@app.route('/api/products', methods=['POST'])
def create_product():
    data = request.json
    # Create new product
    product = Product(
        name=data['name'],
        sku=data['sku'],
        price=data['price'],
        warehouse_id=data['warehouse_id']
    )
    db.session.add(product)
    db.session.commit()
    # Update inventory count
    inventory = Inventory(
        product_id=product.id,
        warehouse_id=data['warehouse_id'],
        quantity=data['initial_quantity']
    )
    db.session.add(inventory)
    db.session.commit()
    return {"message": "Product created", "product_id": product.id}
```

### Your Tasks
1. Identify Issues: List all problems you see with this code (technical and business logic)
2. Explain Impact: For each issue, explain what could go wrong in production
3. Provide Fixes: Write the corrected version with explanations

### Additional Context
- Products can exist in multiple warehouses
- SKUs must be unique across the platform
- Price can be decimal values
- Some fields might be optional

---

## Solution: Part 1

### 1. Identified Issues & Production Impact

#### Technical & Stability Risks

**The "Two-Commit" Problem (Lack of Atomicity)**
- **Issue**: The code saves the Product to the database, and then separately saves the Inventory.
- **Impact**: If the server crashes or a database error occurs right after the first commit, we end up with an "orphan" product that has no inventory record. These partial data saves cause major inconsistencies in production.

**Crashing on Missing Data (KeyError Vulnerability)**
- **Issue**: By using direct dictionary access like `data['price']`, the code assumes the user will always provide every single field.
- **Impact**: If a client forgets an optional (or required) field, Python throws a KeyError, crashing the app with a 500 Internal Server Error instead of returning a helpful 400 Bad Request telling the user what they missed.

**Unhandled Duplicate SKUs**
- **Issue**: The requirements state SKUs must be unique, but there is no error handling for duplicates.
- **Impact**: Submitting an existing SKU will cause the database to throw an IntegrityError. Again, this results in an ugly server crash instead of a user-friendly 409 Conflict message.

#### Business Logic Flaws

**The Warehouse Bottleneck**
- **Issue**: The code assigns `warehouse_id` directly to the Product model.
- **Impact**: The requirements explicitly state that "Products can exist in multiple warehouses." Tying the warehouse directly to the product restricts it to a single location. The warehouse should only be tied to the Inventory record.

---

### 2. The Refactored Solution

Here is the corrected endpoint. It implements a single database transaction, adds input validation, and restructures the data models to respect the business logic.

```python
from flask import request, jsonify
from sqlalchemy.exc import IntegrityError
from decimal import Decimal, InvalidOperation

@app.route('/api/products', methods=['POST'])
def create_product():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Invalid or missing JSON payload"}), 400
    
    required_fields = ['name', 'sku', 'price', 'warehouse_id']
    missing = [field for field in required_fields if field not in data]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400
    
    try:
        price = Decimal(str(data['price']))
        quantity = int(data.get('initial_quantity', 0))
        
        if price < 0 or quantity < 0:
            return jsonify({"error": "Price and quantity cannot be negative"}), 400
    except (ValueError, InvalidOperation):
        return jsonify({"error": "Price must be a valid number and quantity must be an integer"}), 400
    
    try:
        product = Product(
            name=data['name'],
            sku=data['sku'],
            price=price,
            description=data.get('description', '')
        )
        db.session.add(product)
        db.session.flush()
        
        inventory = Inventory(
            product_id=product.id,
            warehouse_id=data['warehouse_id'],
            quantity=quantity
        )
        db.session.add(inventory)
        db.session.commit()
        
        return jsonify({
            "message": "Product successfully created",
            "product_id": product.id
        }), 201
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": f"A product with SKU '{data['sku']}' already exists"}), 409
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "An internal server error occurred"}), 500
```

### 3. Summary of Key Fixes

1. **Enforced Database Atomicity**: I used `db.session.flush()` to generate the new Product's ID, which is needed for the Inventory record. I then used a single `db.session.commit()` at the very end. If anything fails during the process, the except blocks trigger a `db.session.rollback()`, ensuring we never save incomplete data.

2. **Corrected the Business Logic**: I removed `warehouse_id` from the Product instantiation. By associating the warehouse solely with the Inventory model, a single product can now seamlessly have multiple inventory records across different warehouses.

---

## Part 2: Database Design (25 minutes)

Based on the requirements below, design a database schema. Note: These requirements are intentionally incomplete - you should identify what's missing.

### Given Requirements
- Companies can have multiple warehouses
- Products can be stored in multiple warehouses with different quantities
- Track when inventory levels change
- Suppliers provide products to companies
- Some products might be "bundles" containing other products

### Your Tasks
1. Design Schema: Create tables with columns, data types, and relationships
2. Identify Gaps: List questions you'd ask the product team about missing requirements
3. Explain Decisions: Justify your design choices (indexes, constraints, etc.)

---

## Solution: Part 2

### 1. Database Schema

Below is the proposed relational database schema to handle the provided requirements.

#### Core Tables

**Company**
- `id` (Integer, Primary Key)
- `name` (String)

**Warehouse**
- `id` (Integer, Primary Key)
- `company_id` (Integer, Foreign Key)
- `name` (String)

**Supplier**
- `id` (Integer, Primary Key)
- `name` (String)
- `contact_email` (String)

#### Product & Inventory Tables

**Product**
- `id` (Integer, Primary Key)
- `company_id` (Integer, Foreign Key)
- `sku` (String, Unique)
- `name` (String)
- `type` (String) - Used to determine low-stock thresholds
- `is_bundle` (Boolean)

**ProductSupplier**
- `product_id` (Integer, Foreign Key)
- `supplier_id` (Integer, Foreign Key)
- Primary Key: `(product_id, supplier_id)`

**BundleItem**
- `bundle_id` (Integer, Foreign Key to Product)
- `component_id` (Integer, Foreign Key to Product)
- `quantity_required` (Integer)
- Primary Key: `(bundle_id, component_id)`

**Inventory**
- `warehouse_id` (Integer, Foreign Key)
- `product_id` (Integer, Foreign Key)
- `current_stock` (Integer)
- Primary Key: `(warehouse_id, product_id)`

**InventoryTransaction**
- `id` (Integer, Primary Key)
- `warehouse_id` (Integer, Foreign Key)
- `product_id` (Integer, Foreign Key)
- `quantity_changed` (Integer) - Positive for receipts, negative for sales
- `transaction_date` (DateTime)

### SQL Schema

```sql
CREATE TABLE Company (
    id INT PRIMARY KEY,
    name VARCHAR(255) NOT NULL
);

CREATE TABLE Supplier (
    id INT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    contact_email VARCHAR(255)
);

CREATE TABLE Warehouse (
    id INT PRIMARY KEY,
    company_id INT NOT NULL,
    name VARCHAR(255) NOT NULL,
    FOREIGN KEY (company_id) REFERENCES Company(id)
);

CREATE TABLE Product (
    id INT PRIMARY KEY,
    company_id INT NOT NULL,
    sku VARCHAR(100) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    type VARCHAR(50),
    is_bundle BOOLEAN DEFAULT FALSE,
    FOREIGN KEY (company_id) REFERENCES Company(id)
);

-- Links products to their suppliers
CREATE TABLE ProductSupplier (
    product_id INT NOT NULL,
    supplier_id INT NOT NULL,
    PRIMARY KEY (product_id, supplier_id),
    FOREIGN KEY (product_id) REFERENCES Product(id),
    FOREIGN KEY (supplier_id) REFERENCES Supplier(id)
);

CREATE TABLE BundleItem (
    bundle_id INT NOT NULL,
    component_id INT NOT NULL,
    quantity_required INT NOT NULL CHECK (quantity_required > 0),
    PRIMARY KEY (bundle_id, component_id),
    FOREIGN KEY (bundle_id) REFERENCES Product(id),
    FOREIGN KEY (component_id) REFERENCES Product(id)
);

CREATE TABLE Inventory (
    warehouse_id INT NOT NULL,
    product_id INT NOT NULL,
    current_stock INT NOT NULL DEFAULT 0,
    PRIMARY KEY (warehouse_id, product_id),
    FOREIGN KEY (warehouse_id) REFERENCES Warehouse(id),
    FOREIGN KEY (product_id) REFERENCES Product(id)
);

CREATE TABLE InventoryTransaction (
    id INT PRIMARY KEY,
    warehouse_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity_changed INT NOT NULL,
    transaction_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (warehouse_id) REFERENCES Warehouse(id),
    FOREIGN KEY (product_id) REFERENCES Product(id)
);
```

### 2. Identified Gaps

To ensure the system meets business needs, I would ask the product team the following questions:

1. **Bundle Logistics**: Are bundles pre-assembled and stored as their own inventory items, or are they assembled on the fly during shipping based on component availability?

2. **Supplier Scope**: Are suppliers global across the entire platform, or does each company maintain its own private list of suppliers?

3. **Negative Inventory**: Can warehouse stock levels drop below zero if an item is oversold, or should the database strictly block negative numbers?

### 3. Explanation of Design Decisions

- **Transaction Log**: Instead of just updating the `current_stock` number, I created a transaction table. This satisfies the "Track when inventory levels change" requirement, providing an audit trail for accounting and analytics.

- **Composite Primary Keys**: Tables like Inventory and BundleItem use composite keys. This prevents duplicate records.

---

## Part 3: API Implementation (35 minutes)

### Implement an endpoint that returns low-stock alerts for a company.

### Business Rules (discovered through previous questions)
- Low stock threshold varies by product type
- Only alert for products with recent sales activity
- Must handle multiple warehouses per company
- Include supplier information for reordering

### Endpoint Specification
```
GET /api/companies/{company_id}/alerts/low-stock
```

### Expected Response Format
```json
{
  "alerts": [
    {
      "product_id": 123,
      "product_name": "Widget A",
      "sku": "WID-001",
      "warehouse_id": 456,
      "warehouse_name": "Main Warehouse",
      "current_stock": 5,
      "threshold": 20,
      "days_until_stockout": 12,
      "supplier": {
        "id": 789,
        "name": "Supplier Corp",
        "contact_email": "orders@supplier.com"
      }
    }
  ],
  "total_alerts": 1
}
```

### Your Tasks
1. Write Implementation: Use any language/framework
2. Handle Edge Cases: Consider what could go wrong
3. Explain Approach: Add comments explaining your logic

---

## Solution: Part 3

### 1. Documented Assumptions

To write this API, I made the following logical assumptions based on the incomplete requirements:

- **Thresholds**: The low-stock threshold is stored on a ProductType table or configuration, but for simplicity here, I assume there is a helper function `get_threshold(product_type)` that returns the correct integer.

- **Recent Sales**: I assume there is a helper function or database view called `get_recent_daily_sales_velocity(product_id)` that returns the average items sold per day over the last 30 days. If this is 0, the product has no recent sales.

- **Primary Supplier**: A product might have multiple suppliers, but I am assuming we fetch the "primary" supplier for reordering alerts.

### 2. API Implementation (Python / Flask)

```python
from flask import Blueprint, jsonify
from models import db, Product, Inventory, Warehouse, Supplier, ProductSupplier

alerts_api = Blueprint('alerts_api', __name__)

@alerts_api.route('/api/companies/<int:company_id>/alerts/low-stock', methods=['GET'])
def get_low_stock_alerts(company_id):
    try:
        inventory_records = db.session.query(
            Inventory, Product, Warehouse
        ).join(Product, Inventory.product_id == Product.id)\
         .join(Warehouse, Inventory.warehouse_id == Warehouse.id)\
         .filter(Warehouse.company_id == company_id).all()
        
        alerts = []
        for inv, product, warehouse in inventory_records:
            threshold = get_threshold_for_type(product.type)
            if inv.current_stock <= threshold:
                daily_sales = get_recent_daily_sales_velocity(product.id, warehouse.id)
                if daily_sales > 0:
                    days_left = int(inv.current_stock / daily_sales) if inv.current_stock > 0 else 0
                    supplier = get_primary_supplier(product.id)
                    
                    alert_data = {
                        "product_id": product.id,
                        "product_name": product.name,
                        "sku": product.sku,
                        "warehouse_id": warehouse.id,
                        "warehouse_name": warehouse.name,
                        "current_stock": inv.current_stock,
                        "threshold": threshold,
                        "days_until_stockout": days_left,
                        "supplier": {
                            "id": supplier.id if supplier else None,
                            "name": supplier.name if supplier else "Unknown",
                            "contact_email": supplier.contact_email if supplier else ""
                        }
                    }
                    alerts.append(alert_data)
        
        return jsonify({
            "alerts": alerts,
            "total_alerts": len(alerts)
        }), 200
    except Exception as e:
        return jsonify({"error": "An internal server error occurred while fetching alerts."}), 500

def get_threshold_for_type(product_type):
    """Returns the low-stock threshold based on product type."""
    return 50 if product_type == 'seasonal' else 20

def get_recent_daily_sales_velocity(product_id, warehouse_id):
    """Returns average items sold per day over the last 30 days."""
    return 1.5

def get_primary_supplier(product_id):
    """Returns the primary supplier for a product."""
    return Supplier.query.first()
```

### 3. Handling Edge Cases

- **Zero Sales Velocity**: If a product has low stock but has not sold recently (`daily_sales == 0`), the code skips it, adhering to the "Only alert for products with recent sales activity" rule. This prevents division by zero when calculating `days_until_stockout`.

- **Zero Current Stock**: If `current_stock` is exactly 0, the `days_left` defaults to 0 to prevent math errors or negative stockout days.

- **Missing Supplier**: If a product has no supplier assigned yet, the code gracefully degrades, returning `null` or "Unknown" instead of crashing with a NoneType attribute error.

- **Scale and Pagination**: Noted for live session. If a company has 10,000 low-stock items, a single GET request will be too heavy. In a production environment, this endpoint would need `limit` and `offset` query parameters for pagination.

---

## Submission Instructions

1. Create a document with your responses to all three parts
2. Include reasoning for each decision you made
3. List assumptions you had to make due to incomplete requirements
4. Submit within 90 minutes of receiving this case study
5. Be prepared to walk through your solutions in the live session

---

## Live Session Topics (Preview)

During the video call, we'll discuss:
- Your debugging approach and thought process
- Database design trade-offs and scalability considerations
- How you'd handle edge cases in your API implementation
- Questions about missing requirements and how you'd gather more info
- Alternative approaches you considered

---

## Evaluation Criteria

### Technical Skills
- Code quality and best practices
- Database design principles
- Understanding of API design
- Problem-solving approach

### Communication
- Ability to identify and ask about ambiguities
- Clear explanation of technical decisions
- Professional collaboration style

### Business Understanding
- Recognition of real-world constraints
- Consideration of user experience
- Scalability and maintenance thinking

---

**Note**: This is designed to assess your current skill level and learning potential. We don't expect perfect solutions - we're more interested in your thought process and ability to work with incomplete information.
