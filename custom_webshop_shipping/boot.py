# -*- coding: utf-8 -*-
"""
Boot hooks for custom webshop shipping
This runs on every session boot to ensure patches are applied
"""

import frappe

def patch_cart_on_boot(bootinfo=None):
	"""
	Patch webshop cart on every boot/session start
	This ensures the patches are always active
	"""
	
	# Only patch if webshop is installed
	if "webshop" not in frappe.get_installed_apps():
		return
	
	try:
		from webshop.webshop.shopping_cart import cart as webshop_cart
		
		# Check if already patched in this process
		if hasattr(webshop_cart, '_custom_shipping_patched'):
			return
		
		# Store original function
		if not hasattr(webshop_cart, '_original_get_cart_quotation'):
			webshop_cart._original_get_cart_quotation = webshop_cart.get_cart_quotation
		
		original_get_cart = webshop_cart._original_get_cart_quotation
		
		def fixed_get_cart_quotation(doc=None):
			"""
			Fixed version that:
			1. Ensures items/taxes are lists not methods
			2. Applies shipping rules
			"""
			
			# Call original
			result = original_get_cart(doc)
			
			if not result or not isinstance(result, dict):
				return result
			
			# Fix the quotation doc
			quotation = result.get('doc')
			
			if quotation:
				# Fix: Convert items from method to list
				if hasattr(quotation, 'items'):
					if callable(quotation.items):
						# It's a method, get the actual list
						items_data = quotation.get('items', [])
						# Force replace with list
						try:
							quotation.__dict__['items'] = list(items_data)
						except:
							quotation.items = []
				
				# Fix: Convert taxes from method to list  
				if hasattr(quotation, 'taxes'):
					if callable(quotation.taxes):
						taxes_data = quotation.get('taxes', [])
						try:
							quotation.__dict__['taxes'] = list(taxes_data)
						except:
							quotation.taxes = []
				
				# Apply shipping if quotation is valid and draft
				if (hasattr(quotation, 'docstatus') and 
					quotation.docstatus == 0 and 
					hasattr(quotation, 'order_type') and 
					quotation.order_type == "Shopping Cart"):
					
					try:
						from custom_webshop_shipping.overrides.shopping_cart import auto_apply_shipping
						
						# Apply shipping
						auto_apply_shipping(quotation)
						
						# Recalculate and save
						quotation.calculate_taxes_and_totals()
						quotation.save(ignore_permissions=True)
						
						# Reload to get fresh data
						quotation.reload()
						
						# Fix items/taxes again after reload
						if callable(getattr(quotation, 'items', None)):
							quotation.__dict__['items'] = list(quotation.get('items', []))
						if callable(getattr(quotation, 'taxes', None)):
							quotation.__dict__['taxes'] = list(quotation.get('taxes', []))
						
					except Exception as e:
						frappe.log_error(
							title="Shipping Application Error",
							message=f"Error applying shipping: {str(e)}\n{frappe.get_traceback()}"
						)
				
				# Update result with fixed doc
				result['doc'] = quotation
			
			return result
		
		# Apply the patch
		webshop_cart.get_cart_quotation = fixed_get_cart_quotation
		
		# Mark as patched
		webshop_cart._custom_shipping_patched = True
		
		frappe.logger().debug("Webshop cart patched successfully")
		
	except ImportError:
		# Webshop not installed
		pass
	except Exception as e:
		frappe.log_error(
			title="Cart Patch Error",
			message=f"Error patching cart: {str(e)}\n{frappe.get_traceback()}"
		)
