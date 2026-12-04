# Copyright (c) 2026, Frappe and contributors
# For license information, please see LICENSE

from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from ecommerce_integrations.shopify.stock_utils import (
	ensure_serial_batch_fields_for_outward,
	item_needs_serial_or_batch,
	row_has_serial_batch_identity,
)


class TestShopifyStockUtils(UnitTestCase):
	def test_row_has_identity(self):
		self.assertTrue(row_has_serial_batch_identity(SimpleNamespace(batch_no="B1", serial_and_batch_bundle=None, serial_no=None, rejected_serial_no=None)))
		self.assertTrue(
			row_has_serial_batch_identity(
				SimpleNamespace(batch_no=None, serial_and_batch_bundle="SABB-1", serial_no=None, rejected_serial_no=None)
			)
		)
		self.assertFalse(
			row_has_serial_batch_identity(
				SimpleNamespace(batch_no=None, serial_and_batch_bundle=None, serial_no=None, rejected_serial_no=None)
			)
		)

	@patch("frappe.get_cached_value")
	def test_item_needs_serial_or_batch(self, mock_get):
		mock_get.return_value = SimpleNamespace(has_batch_no=1, has_serial_no=0, is_stock_item=1)
		self.assertTrue(item_needs_serial_or_batch("BATCH-ITEM"))
		mock_get.return_value = SimpleNamespace(has_batch_no=0, has_serial_no=0, is_stock_item=1)
		self.assertFalse(item_needs_serial_or_batch("PLAIN-ITEM"))

	@patch("frappe.get_single_value", return_value=1)
	@patch("ecommerce_integrations.shopify.stock_utils.item_needs_serial_or_batch")
	def test_flags_batch_rows_only(self, mock_needs, _auto):
		mock_needs.side_effect = lambda code: code == "BATCH-ITEM"
		doc = SimpleNamespace(
			doctype="Delivery Note",
			meta=SimpleNamespace(has_field=lambda _f: False),
			items=[
				SimpleNamespace(
					item_code="BATCH-ITEM",
					qty=1,
					stock_qty=1,
					batch_no=None,
					serial_no=None,
					serial_and_batch_bundle=None,
					rejected_serial_no=None,
					use_serial_batch_fields=0,
				),
				SimpleNamespace(
					item_code="PLAIN-ITEM",
					qty=2,
					stock_qty=2,
					batch_no=None,
					serial_no=None,
					serial_and_batch_bundle=None,
					rejected_serial_no=None,
					use_serial_batch_fields=0,
				),
			],
			get=lambda name: doc.items if name == "items" else None,
		)
		# SimpleNamespace.get for doc.get("items")
		doc.get = lambda name, default=None: doc.items if name == "items" else default

		flagged = ensure_serial_batch_fields_for_outward(doc)
		self.assertEqual(flagged, 1)
		self.assertEqual(doc.items[0].use_serial_batch_fields, 1)
		self.assertEqual(doc.items[1].use_serial_batch_fields, 0)

	@patch("frappe.get_single_value", return_value=0)
	@patch(
		"ecommerce_integrations.shopify.stock_utils.item_needs_serial_or_batch",
		return_value=True,
	)
	def test_throws_when_auto_create_disabled(self, _needs, _auto):
		doc = SimpleNamespace(
			doctype="Delivery Note",
			meta=SimpleNamespace(has_field=lambda _f: False),
			items=[
				SimpleNamespace(
					item_code="BATCH-ITEM",
					qty=1,
					stock_qty=1,
					batch_no=None,
					serial_no=None,
					serial_and_batch_bundle=None,
					rejected_serial_no=None,
					use_serial_batch_fields=0,
				)
			],
		)
		doc.get = lambda name, default=None: doc.items if name == "items" else default
		with self.assertRaises(frappe.ValidationError):
			ensure_serial_batch_fields_for_outward(doc)

	@patch("frappe.get_single_value", return_value=1)
	@patch(
		"ecommerce_integrations.shopify.stock_utils.item_needs_serial_or_batch",
		return_value=True,
	)
	def test_skips_rows_that_already_have_batch(self, _needs, _auto):
		doc = SimpleNamespace(
			doctype="Delivery Note",
			meta=SimpleNamespace(has_field=lambda _f: False),
			items=[
				SimpleNamespace(
					item_code="BATCH-ITEM",
					qty=1,
					stock_qty=1,
					batch_no="EXISTING",
					serial_no=None,
					serial_and_batch_bundle=None,
					rejected_serial_no=None,
					use_serial_batch_fields=0,
				)
			],
		)
		doc.get = lambda name, default=None: doc.items if name == "items" else default
		self.assertEqual(ensure_serial_batch_fields_for_outward(doc), 0)
		self.assertEqual(doc.items[0].use_serial_batch_fields, 0)
