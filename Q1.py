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
