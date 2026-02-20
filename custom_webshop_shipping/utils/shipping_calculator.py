# -*- coding: utf-8 -*-
# Copyright (c) 2024, Your Company and contributors
# For license information, please see license.txt

from __future__ import unicode_literals
import frappe
from frappe import _
from frappe.utils import flt, cint


def get_applicable_shipping_rule(doc):
	"""
	Find and return the most appropriate shipping rule for the quotation/cart
	
	Args:
		doc: Quotation document object
		
	Returns:
		dict: Shipping rule details or None
	"""
	if not doc:
		return None
	
	# Get shipping address territory
	shipping_territory = None
	if doc.get("shipping_address_name"):
		shipping_address = frappe.get_doc("Address", doc.shipping_address_name)
		shipping_territory = shipping_address.get("territory")
	
	# If no shipping territory, try customer territory
	if not shipping_territory and doc.get("customer"):
		customer = frappe.get_doc("Customer", doc.customer)
		shipping_territory = customer.get("territory")
	
	# Get all active shipping rules for selling
	filters = {
		"disabled": 0,
		"shipping_rule_type": "Selling"
	}
	
	shipping_rules = frappe.get_all(
		"Shipping Rule",
		filters=filters,
		fields=["name", "shipping_rule_type", "calculate_based_on", "shipping_amount"]
	)
	
	if not shipping_rules:
		frappe.log_error(
			title="No Shipping Rules Found",
			message=f"No active selling shipping rules found for quotation {doc.name}"
		)
		return None
	
	# Filter by territory if applicable
	applicable_rules = []
	for rule in shipping_rules:
		rule_doc = frappe.get_doc("Shipping Rule", rule.name)
		
		# Check if rule has territory restrictions
		rule_countries = [d.country for d in rule_doc.get("countries", [])]
		
		# If rule has no country restrictions or matches the shipping territory
		if not rule_countries or (shipping_territory and shipping_territory in rule_countries):
			applicable_rules.append(rule_doc)
	
	if not applicable_rules:
		frappe.log_error(
			title="No Applicable Shipping Rules",
			message=f"No shipping rules match territory {shipping_territory} for quotation {doc.name}"
		)
		return applicable_rules[0] if shipping_rules else None
	
	# Find the best matching rule based on calculation method
	best_rule = None
	
	for rule in applicable_rules:
		if rule.calculate_based_on == "Fixed":
			# For fixed shipping, just use the first applicable rule
			best_rule = rule
			break
		
		elif rule.calculate_based_on == "Net Total":
			# Check if net total falls within any condition
			net_total = flt(doc.net_total)
			for condition in rule.get("conditions", []):
				from_value = flt(condition.from_value)
				to_value = flt(condition.to_value)
				
				if from_value <= net_total <= to_value:
					best_rule = rule
					break
			
			if best_rule:
				break
		
		elif rule.calculate_based_on == "Net Weight":
			# Calculate total weight from items
			total_weight = 0
			for item in doc.get("items", []):
				item_doc = frappe.get_cached_doc("Item", item.item_code)
				weight_per_unit = flt(item_doc.weight_per_unit)
				weight_uom = item_doc.weight_uom
				qty = flt(item.qty)
				
				# Convert to kg if needed (simplified - you may need more conversions)
				if weight_uom == "g" or weight_uom == "Gram":
					weight_per_unit = weight_per_unit / 1000
				
				total_weight += weight_per_unit * qty
			
			# Check conditions
			for condition in rule.get("conditions", []):
				from_value = flt(condition.from_value)
				to_value = flt(condition.to_value)
				
				if from_value <= total_weight <= to_value:
					best_rule = rule
					break
			
			if best_rule:
				break
	
	# If no rule with conditions matched, use the first fixed rule
	if not best_rule:
		for rule in applicable_rules:
			if rule.calculate_based_on == "Fixed":
				best_rule = rule
				break
	
	return best_rule


def calculate_shipping_charge(shipping_rule, doc):
	"""
	Calculate the shipping charge amount based on the shipping rule
	
	Args:
		shipping_rule: Shipping Rule document
		doc: Quotation document
		
	Returns:
		float: Calculated shipping charge amount
	"""
	if not shipping_rule:
		return 0
	
	if shipping_rule.calculate_based_on == "Fixed":
		return flt(shipping_rule.shipping_amount)
	
	elif shipping_rule.calculate_based_on == "Net Total":
		net_total = flt(doc.net_total)
		
		for condition in shipping_rule.get("conditions", []):
			from_value = flt(condition.from_value)
			to_value = flt(condition.to_value)
			
			if from_value <= net_total <= to_value:
				return flt(condition.shipping_amount)
		
		return 0
	
	elif shipping_rule.calculate_based_on == "Net Weight":
		# Calculate total weight
		total_weight = 0
		for item in doc.get("items", []):
			item_doc = frappe.get_cached_doc("Item", item.item_code)
			weight_per_unit = flt(item_doc.weight_per_unit)
			weight_uom = item_doc.weight_uom
			qty = flt(item.qty)
			
			# Convert to kg if needed
			if weight_uom == "g" or weight_uom == "Gram":
				weight_per_unit = weight_per_unit / 1000
			
			total_weight += weight_per_unit * qty
		
		for condition in shipping_rule.get("conditions", []):
			from_value = flt(condition.from_value)
			to_value = flt(condition.to_value)
			
			if from_value <= total_weight <= to_value:
				return flt(condition.shipping_amount)
		
		return 0
	
	return 0


def add_shipping_charge_to_taxes(doc, shipping_rule, shipping_amount):
	"""
	Add or update shipping charge in the taxes table
	
	Args:
		doc: Quotation document
		shipping_rule: Shipping Rule document
		shipping_amount: Calculated shipping amount
	"""
	if not shipping_rule or not shipping_amount:
		return
	
	# Check if shipping charge already exists in taxes
	shipping_tax_row = None
	for tax in doc.get("taxes", []):
		if tax.account_head == shipping_rule.shipping_account:
			shipping_tax_row = tax
			break
	
	if shipping_tax_row:
		# Update existing row
		shipping_tax_row.charge_type = "Actual"
		shipping_tax_row.tax_amount = shipping_amount
		shipping_tax_row.description = f"Shipping Charges ({shipping_rule.name})"
	else:
		# Add new row
		doc.append("taxes", {
			"charge_type": "Actual",
			"account_head": shipping_rule.shipping_account,
			"cost_center": shipping_rule.cost_center,
			"description": f"Shipping Charges ({shipping_rule.name})",
			"tax_amount": shipping_amount,
			"add_deduct_tax": "Add"
		})
