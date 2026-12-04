# Copyright (c) 2026, Frappe and contributors
# For license information, please see LICENSE

"""Stock helpers for Shopify documents (batch / serial outward pick)."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint, flt


def item_needs_serial_or_batch(item_code: str) -> bool:
	if not item_code:
		return False
	flags = frappe.get_cached_value(
		"Item", item_code, ["has_batch_no", "has_serial_no", "is_stock_item"], as_dict=True
	)
	if not flags or not cint(flags.is_stock_item):
		return False
	return bool(cint(flags.has_batch_no) or cint(flags.has_serial_no))


def _row_value(row, field):
	if hasattr(row, "get"):
		return row.get(field)
	return getattr(row, field, None)


def row_has_serial_batch_identity(row) -> bool:
	return bool(
		_row_value(row, "serial_and_batch_bundle")
		or _row_value(row, "batch_no")
		or _row_value(row, "serial_no")
		or _row_value(row, "rejected_serial_no")
	)


def ensure_serial_batch_fields_for_outward(doc) -> int:
	"""Set use_serial_batch_fields so ERPNext outward auto-pick can create SAB bundles.

	Returns the number of rows flagged. Raises if batch/serial lines need auto-pick but
	Stock Settings → Auto Create Serial and Batch Bundle for Outward is disabled.
	"""
	tables = ["items"]
	if doc.meta.has_field("packed_items"):
		tables.append("packed_items")

	flagged = 0
	for table in tables:
		for row in doc.get(table) or []:
			if flt(_row_value(row, "qty") or _row_value(row, "stock_qty") or 0) == 0:
				continue
			if row_has_serial_batch_identity(row):
				continue
			item_code = _row_value(row, "item_code") or _row_value(row, "rm_item_code")
			if not item_needs_serial_or_batch(item_code):
				continue
			row.use_serial_batch_fields = 1
			flagged += 1

	if flagged and not cint(
		frappe.get_single_value("Stock Settings", "auto_create_serial_and_batch_bundle_for_outward")
	):
		frappe.throw(
			_(
				"Cannot submit Shopify {0}: batch/serial items require "
				"Stock Settings → Auto Create Serial and Batch Bundle for Outward."
			).format(doc.doctype)
		)

	return flagged
