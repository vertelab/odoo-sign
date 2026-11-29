# -*- coding: utf-8 -*-
"""A consent that requires a signature waits in `pending_signature`."""

import base64
import logging

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)


class GdprConsent(models.Model):
    _inherit = 'gdpr.consent'

    # `pending_signature` is a state of its own rather than a flag on `given`
    # (design D1). A consent whose signature has not completed is not given —
    # we would be recording proof we do not have. It is not `withdrawn` either,
    # so gdpr_inventory's retention (which filters on `withdrawn`) leaves it
    # alone, which is correct: nothing was withdrawn.
    state = fields.Selection(
        selection_add=[('pending_signature', 'Pending Signature')],
        ondelete={'pending_signature': 'set null'},
    )

    requires_signature = fields.Boolean(
        string='Requires Signature',
        help="The consent is not given until a signature completes. Inherited "
             "from the inventory when the consent is created.",
    )
    signature_request_id = fields.Many2one(
        'vrtl.sign.request', string='Signature Request', copy=False,
        ondelete='set null',
    )
    signature_date = fields.Datetime(string='Signed On', readonly=True, copy=False)
    signature_provider = fields.Char(string='Signature Provider', readonly=True, copy=False)
    signature_document = fields.Binary(
        string='Signed Document', attachment=True, copy=False,
        help="The document the signer saw and signed.",
    )
    signature_filename = fields.Char()

    def action_withdraw(self):
        """Withdraw the consent. Never requires a signature (design D4).

        Article 7.3: withdrawing consent must be as easy as giving it. Asking
        for a signature here would make it harder, and an existing signature
        must not stand in the way of the withdrawal.
        """
        self.ensure_one()
        self.state = 'withdrawn'
        self.message_post(body=_(
            'Consent withdrawn. No signature is required to withdraw; '
            'Article 7.3 requires it to be as easy as giving consent.'))
        return True

    def _gdpr_signature_payload(self):
        """The text the signer will be asked to sign.

        Deliberately plain: the consent's own wording plus what Article 7
        requires the signer to understand — who, what, and that withdrawal is
        free. The signature proves this text was accepted, so it has to be the
        text, not a reference to it.
        """
        self.ensure_one()
        lines = [
            _('Consent to processing of personal data'),
            '',
            _('Data subject: %(name)s', name=self.partner_id.display_name or ''),
            _('Processing: %(purpose)s', purpose=self.gdpr_id.name or ''),
            _('Purpose: %(text)s', text=self.gdpr_id.purpose_limitation or ''),
            '',
            _('You may withdraw this consent at any time, and withdrawal is '
              'as easy as giving it (Article 7(3)).'),
        ]
        return base64.b64encode('\n'.join(lines).encode())

    def action_sign(self):
        """Create the signature request for this consent."""
        self.ensure_one()
        if not self.requires_signature:
            return False
        return self.env['vrtl.sign.request']._gdpr_create_for_consent(self)
