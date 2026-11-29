# -*- coding: utf-8 -*-
"""Inventory side: require signatures, and show a signed agreement's state."""

import logging

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class GdprInventory(models.Model):
    _inherit = 'gdpr.inventory'

    requires_signature = fields.Boolean(
        string='Consent Requires Signature',
        help="Consents created under this processing activity require a "
             "signature before they count as given (Article 7.1).",
    )
    signed_consent_count = fields.Integer(
        string='Signed Consents', compute='_compute_signed_consent_count')
    unsigned_agreement_count = fields.Integer(
        string='Unsigned Agreements', compute='_compute_unsigned_agreement_count')

    def _compute_signed_consent_count(self):
        for inventory in self:
            inventory.signed_consent_count = self.env['gdpr.consent'].search_count([
                ('gdpr_id', '=', inventory.id),
                ('state', '=', 'given'),
                ('signature_date', '!=', False),
            ])

    def _compute_unsigned_agreement_count(self):
        """Agreements linked to this inventory with no completed signature.

        Only meaningful when agreement_gdpr is installed; without it the
        inventory has no agreement_ids and the count is zero.
        """
        for inventory in self:
            if 'agreement_ids' not in inventory._fields:
                inventory.unsigned_agreement_count = 0
                continue
            inventory.unsigned_agreement_count = sum(
                1 for agreement in inventory.agreement_ids
                if not agreement.signature_date
            )
