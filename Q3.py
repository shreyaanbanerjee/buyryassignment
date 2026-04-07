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
   return 50 if product_type == 'seasonal' else 20
def get_recent_daily_sales_velocity(product_id, warehouse_id):
   return 1.5
def get_primary_supplier(product_id):
   return Supplier.query.first()
