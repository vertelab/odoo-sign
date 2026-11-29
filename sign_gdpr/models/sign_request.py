# -*- coding: utf-8 -*-
"""The signature request, and the callback that completes the consent.

`vrtl.sign.request.record_ref` is a generic Reference, so the request can point
at a `gdpr.consent` without `sign_vrtl` knowing what a consent is (design D2).
The bridge reads and writes through that reference.
"""

import base64
import logging

from odoo import api, fields, models, _

_logger = logging.getLogger(__name__)

CONSENT_MODEL = 'gdpr.consent'


class VrtlSignRequest(models.Model):
    _inherit = 'vrtl.sign.request'

    @api.model
    def _gdpr_create_for_consent(self, consent):
        """Create the signature request for one consent and park it pending."""
        consent.ensure_one()
        request = self.create({
            'name': _('Consent: %(name)s', name=consent.name or consent.id),
            'record_ref': '%s,%s' % (CONSENT_MODEL, consent.id),
            'data': consent._gdpr_signature_payload(),
            'filename': 'consent-%s.pdf' % consent.id,
        })
        consent.write({
            'signature_request_id': request.id,
            'state': 'pending_signature',
        })
        consent.message_post(body=_(
            'Signature requested. The consent is not given until the signature '
            'completes.'))
        return request

    def _gdpr_consent(self):
        """The consent this request signs, or an empty recordset."""
        self.ensure_one()
        if self.record_ref and self.record_ref._name == CONSENT_MODEL:
            return self.record_ref
        return self.env[CONSENT_MODEL]

    def _gdpr_apply_outcome(self):
        """Bring the signature outcome back to the consent.

        Called after the provider has set `signed` (or after a cancellation).
        A failed or abandoned signature leaves the consent untouched: it stays
        `pending_signature`, which is the truth — nothing was proven and
        nothing was withdrawn.
        """
        for request in self:
            consent = request._gdpr_consent()
            if not consent:
                continue
            if request.state == 'cancel':
                consent.message_post(body=_(
                    'Signature cancelled. The consent remains pending; nothing '
                    'was given and nothing was withdrawn.'))
                continue
            if not request.signed:
                _logger.info(
                    'sign_gdpr: request %s is not signed yet, consent %s unchanged',
                    request.id, consent.id)
                continue
            consent.write({
                'state': 'given',
                'signature_date': fields.Datetime.now(),
                'signature_provider': request.sign_provider_id.name or False,
                'signature_document': request.signed_doc or False,
                'signature_filename': request.filename or 'consent-%s.pdf' % consent.id,
            })
            consent.message_post(body=_(
                'Consent signed with %(provider)s.',
                provider=request.sign_provider_id.name or _('unknown provider')))

    @api.model_create_multi
    def create(self, vals_list):
        requests = super().create(vals_list)
        for request in requests:
            if request._gdpr_consent():
                request._gdpr_apply_outcome()
        return requests

    def write(self, vals):
        result = super().write(vals)
        if {'signed', 'signed_doc', 'state'} & set(vals):
            self._gdpr_apply_outcome()
        return result
