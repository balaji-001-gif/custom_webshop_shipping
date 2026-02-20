/**
 * Custom Webshop Shipping - Client Side Script
 * This script enhances the shopping cart UI to display shipping information
 */

frappe.provide("custom_webshop_shipping");

// Function to refresh cart with shipping
custom_webshop_shipping.refresh_cart = function() {
	if (window.shopping_cart && window.shopping_cart.update_cart) {
		// Trigger cart update which will recalculate shipping
		window.shopping_cart.shopping_cart_update({
			item_code: null,
			with_items: 1
		});
	}
};

// Listen for cart updates
$(document).on('cart-update', function(e, data) {
	// Refresh shipping calculations
	if (data && data.message) {
		custom_webshop_shipping.display_shipping_info(data.message);
	}
});

// Display shipping information in the cart
custom_webshop_shipping.display_shipping_info = function(cart_data) {
	if (!cart_data || !cart_data.doc) {
		return;
	}
	
	var doc = cart_data.doc;
	
	// Find shipping charge in taxes
	var shipping_charge = 0;
	var shipping_rule_name = doc.shipping_rule || '';
	
	if (doc.taxes && doc.taxes.length > 0) {
		doc.taxes.forEach(function(tax) {
			if (tax.description && tax.description.indexOf('Shipping') !== -1) {
				shipping_charge = tax.tax_amount || 0;
			}
		});
	}
	
	// Display shipping info
	if (shipping_charge > 0) {
		var shipping_info = `
			<div class="shipping-info alert alert-info" style="margin-top: 10px;">
				<strong>Shipping Method:</strong> ${shipping_rule_name || 'Standard Shipping'}<br>
				<strong>Shipping Cost:</strong> ${format_currency(shipping_charge, doc.currency)}
			</div>
		`;
		
		// Insert into cart summary if not already present
		if ($('.cart-container .shipping-info').length === 0) {
			$('.cart-container .cart-summary').prepend(shipping_info);
		} else {
			$('.cart-container .shipping-info').html(shipping_info);
		}
	}
};

// Optional: Add shipping rule selector
custom_webshop_shipping.show_shipping_options = function() {
	frappe.call({
		method: 'custom_webshop_shipping.overrides.shopping_cart.get_shipping_rules',
		callback: function(r) {
			if (r.message && r.message.length > 0) {
				var options = r.message.map(function(rule) {
					return {
						label: rule.name,
						value: rule.name,
						description: `${rule.calculate_based_on} - ${format_currency(rule.shipping_amount || 0)}`
					};
				});
				
				// Show dialog for shipping selection
				var dialog = new frappe.ui.Dialog({
					title: __('Select Shipping Method'),
					fields: [
						{
							fieldtype: 'Select',
							label: __('Shipping Method'),
							fieldname: 'shipping_rule',
							options: options.map(o => o.label),
							description: __('Choose your preferred shipping method'),
							reqd: 1
						}
					],
					primary_action_label: __('Apply'),
					primary_action: function(values) {
						custom_webshop_shipping.apply_shipping_rule(values.shipping_rule);
						dialog.hide();
					}
				});
				
				dialog.show();
			}
		}
	});
};

// Apply selected shipping rule
custom_webshop_shipping.apply_shipping_rule = function(shipping_rule_name) {
	frappe.call({
		method: 'custom_webshop_shipping.overrides.shopping_cart.apply_selected_shipping_rule',
		args: {
			quotation_name: shopping_cart.cart_quotation,
			shipping_rule_name: shipping_rule_name
		},
		callback: function(r) {
			if (r.message && r.message.success) {
				frappe.show_alert({
					message: r.message.message,
					indicator: 'green'
				});
				
				// Refresh cart
				custom_webshop_shipping.refresh_cart();
			}
		}
	});
};

// Initialize when document is ready
$(document).ready(function() {
	// Add shipping selector button to cart (optional)
	if ($('.cart-container').length > 0 && !$('#shipping-selector-btn').length) {
		var btn_html = `
			<button id="shipping-selector-btn" 
					class="btn btn-default btn-sm" 
					style="margin: 10px 0;">
				<i class="fa fa-truck"></i> Change Shipping Method
			</button>
		`;
		
		$('.cart-container .cart-summary').prepend(btn_html);
		
		$('#shipping-selector-btn').on('click', function() {
			custom_webshop_shipping.show_shipping_options();
		});
	}
});
