# -*- coding: utf-8 -*-
from __future__ import unicode_literals
from . import __version__ as app_version

app_name = "custom_webshop_shipping"
app_title = "Custom Webshop Shipping"
app_publisher = "bk"
app_description = "Auto-apply shipping rules in ERPNext webshop"
app_icon = "octicon octicon-package"
app_color = "blue"
app_email = "bk@gmail.com"
app_license = "MIT"

# Boot Session Hook - runs on every request
# This ensures our patches are applied before cart operations
boot_session = "custom_webshop_shipping.boot.patch_cart_on_boot"

# Document Events
doc_events = {
	"Quotation": {
		"before_save": "custom_webshop_shipping.overrides.shopping_cart.auto_apply_shipping",
		"before_insert": "custom_webshop_shipping.overrides.shopping_cart.auto_apply_shipping"
	}
}
