# -*- coding: utf-8 -*-
# Simplified version - no overrides, just doc events

from __future__ import unicode_literals
import frappe
from frappe import _
from frappe.utils import flt

from custom_webshop_shipping.utils.shipping_calculator import (
	get_applicable_shipping_rule,
	calculate_shipping_charge,
	add_shipping_charge_to_taxes
)


def auto_apply_shipping(doc, method=None):
	"""
	Automatically apply shipping rule to shopping cart quotations
	This is called via doc_events hook on Quotation before_save and before_insert
	"""
	# Only process Shopping Cart type quotations that are in draft
	if doc.order_type != "Shopping Cart" or doc.docstatus != 0:
		return
	
	# Skip if this is being called during a recalculation to avoid recursion
	if hasattr(doc, '_skip_shipping_calculation'):
		return
	
	try:
		# Get applicable shipping rule
		shipping_rule = get_applicable_shipping_rule(doc)
		
		if not shipping_rule:
			frappe.log_error(
				title="No Shipping Rule Found",
				message=f"No applicable shipping rule for quotation {doc.name}. Customer: {doc.customer}, Territory: {getattr(doc, 'territory', 'Not set')}"
			)
			return
		
		# Calculate shipping charge
		shipping_amount = calculate_shipping_charge(shipping_rule, doc)
		
		# Remove any existing shipping charges first
		remove_shipping_charges(doc, shipping_rule.shipping_account)
		
		# Set the shipping rule on the document
		doc.shipping_rule = shipping_rule.name
		
		# Add shipping charge if amount > 0
		if shipping_amount > 0:
			add_shipping_charge_to_taxes(doc, shipping_rule, shipping_amount)
			
			# Log success
			frappe.logger().info(
				f"Applied shipping rule {shipping_rule.name} with amount {shipping_amount} to quotation {doc.name}"
			)
		else:
			# Free shipping
			frappe.logger().info(
				f"Applied free shipping rule {shipping_rule.name} to quotation {doc.name}"
			)
		
	except Exception as e:
		# Log error but don't prevent the quotation from being saved
		frappe.log_error(
			title="Auto Apply Shipping Error",
			message=f"Error applying shipping to quotation {doc.name}: {str(e)}\n{frappe.get_traceback()}"
		)


def remove_shipping_charges(quotation, shipping_account):
	"""
	Remove existing shipping charges from taxes table
	"""
	if not quotation.get("taxes"):
		return
	
	# Find and remove shipping tax rows
	taxes_to_remove = []
	for idx, tax in enumerate(quotation.taxes):
		if tax.account_head == shipping_account:
			taxes_to_remove.append(idx)
	
	# Remove in reverse order to maintain indices
	for idx in reversed(taxes_to_remove):
		quotation.taxes.pop(idx)


@frappe.whitelist()
def get_shipping_rules():
	"""
	API endpoint to get available shipping rules
	"""
	return frappe.get_all(
		"Shipping Rule",
		filters={"disabled": 0, "shipping_rule_type": "Selling"},
		fields=["name", "shipping_rule_type", "calculate_based_on", "shipping_amount"]
	)


@frappe.whitelist()
def manually_apply_shipping(quotation_name, shipping_rule_name):
	"""
	Manually apply a specific shipping rule to a quotation
	"""
	try:
		quotation = frappe.get_doc("Quotation", quotation_name)
		
		if quotation.docstatus != 0:
			return {"success": False, "message": "Cannot modify submitted quotation"}
		
		shipping_rule = frappe.get_doc("Shipping Rule", shipping_rule_name)
		
		# Calculate and apply
		shipping_amount = calculate_shipping_charge(shipping_rule, quotation)
		remove_shipping_charges(quotation, shipping_rule.shipping_account)
		
		quotation.shipping_rule = shipping_rule.name
		
		if shipping_amount > 0:
			add_shipping_charge_to_taxes(quotation, shipping_rule, shipping_amount)
		
		# Set flag to skip auto-calculation during save
		quotation._skip_shipping_calculation = True
		quotation.calculate_taxes_and_totals()
		quotation.save(ignore_permissions=True)
		
		return {
			"success": True,
			"message": f"Shipping rule {shipping_rule.name} applied",
			"shipping_amount": shipping_amount
		}
		
	except Exception as e:
		frappe.log_error(title="Manual Apply Shipping Error", message=frappe.get_traceback())
		return {"success": False, "message": str(e)}
