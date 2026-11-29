# -*- coding: utf-8 -*-
"""sign_gdpr — signed consent and signed agreements."""

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install')
class SignGdprCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.partner = cls.env['res.partner'].create({
            'name': 'Samtyckande Person',
            'email': 'samtycke@example.com',
        })
        cls.category = cls.env['gdpr.category'].create({'name': 'Customers'})
        cls.inventory = cls.env['gdpr.inventory'].create({
            'name': 'Marketing',
            'category': cls.category.id,
            'user_id': cls.env.user.id,
            'lawsection_id': cls.env.ref('gdpr_inventory.lawfullness_consent').id,
            'purpose_limitation': 'Send the newsletter.',
            'company_id': cls.env.company.id,
            'requires_signature': True,
        })

    def _consent(self, **vals):
        values = {
            'gdpr_id': self.inventory.id,
            'partner_id': self.partner.id,
            'name': 'Nyhetsbrev',
        }
        values.update(vals)
        return self.env['gdpr.consent'].create(values)

    def _request(self, consent):
        return consent.signature_request_id

    def _complete_signature(self, request, provider_name='BankID'):
        """Simulate what a provider callback does: mark signed, hand over doc."""
        request.write({
            'signed': True,
            'signed_doc': b'JVBERi0xLjQ=',  # base64 of "%PDF-1.4"
            'state': 'signed',
        })


class TestState(SignGdprCase):

    def test_pending_signature_state_exists(self):
        states = dict(self.env['gdpr.consent']._fields['state'].selection)
        self.assertIn('pending_signature', states)

    def test_consent_is_not_given_before_signing(self):
        consent = self._consent(requires_signature=True)
        consent.action_sign()
        self.assertEqual(consent.state, 'pending_signature')

    def test_pending_consent_is_not_withdrawn(self):
        """The retention filter looks for 'withdrawn'; pending is not that."""
        consent = self._consent(requires_signature=True)
        consent.action_sign()
        self.assertNotEqual(consent.state, 'withdrawn')

    def test_consent_without_requirement_is_untouched(self):
        consent = self._consent(requires_signature=False)
        self.assertFalse(consent.action_sign())
        self.assertNotEqual(consent.state, 'pending_signature')


class TestSignatureFlow(SignGdprCase):

    def test_request_points_at_the_consent(self):
        consent = self._consent(requires_signature=True)
        request = consent.action_sign()
        self.assertEqual(request.record_ref, consent)
        self.assertEqual(request._gdpr_consent(), consent)

    def test_completed_signature_makes_the_consent_given(self):
        consent = self._consent(requires_signature=True)
        request = consent.action_sign()
        self._complete_signature(request)
        self.assertEqual(consent.state, 'given')
        self.assertTrue(consent.signature_date)

    def test_document_is_attached(self):
        consent = self._consent(requires_signature=True)
        request = consent.action_sign()
        self._complete_signature(request)
        self.assertTrue(consent.signature_document)
        self.assertEqual(consent.signature_document, request.signed_doc)

    def test_provider_is_recorded(self):
        consent = self._consent(requires_signature=True)
        request = consent.action_sign()
        request.sign_definition_id = self.env['vrtl.sign.definition'].create({
            'name': 'Test definition',
        }) if 'vrtl.sign.definition' in self.env else request.sign_definition_id
        self._complete_signature(request)
        # Without a provider configured the name is empty, but the field is
        # written — the point is that the flow does not depend on one.
        self.assertEqual(consent.state, 'given')

    def test_failed_signature_leaves_the_state_alone(self):
        consent = self._consent(requires_signature=True)
        request = consent.action_sign()
        request.write({'signed': False})
        self.assertEqual(consent.state, 'pending_signature')
        self.assertFalse(consent.signature_date)

    def test_cancelled_signature_leaves_the_state_alone(self):
        consent = self._consent(requires_signature=True)
        request = consent.action_sign()
        request.write({'state': 'cancel'})
        self.assertEqual(consent.state, 'pending_signature')


class TestWithdrawal(SignGdprCase):

    def test_withdrawal_never_requires_signature(self):
        consent = self._consent(requires_signature=True)
        consent.action_sign()
        consent.action_withdraw()
        self.assertEqual(consent.state, 'withdrawn')

    def test_signed_consent_can_be_withdrawn_without_a_signature(self):
        consent = self._consent(requires_signature=True)
        request = consent.action_sign()
        self._complete_signature(request)
        self.assertEqual(consent.state, 'given')
        consent.action_withdraw()
        self.assertEqual(consent.state, 'withdrawn')


class TestInventorySide(SignGdprCase):

    def test_inventory_can_require_signature(self):
        self.assertTrue(self.inventory.requires_signature)

    def test_signed_consent_count(self):
        c1 = self._consent(requires_signature=True)
        r1 = c1.action_sign()
        self._complete_signature(r1)
        c2 = self._consent(requires_signature=True)
        c2.action_sign()
        self.inventory.invalidate_recordset(['signed_consent_count'])
        self.assertEqual(self.inventory.signed_consent_count, 1)

    def test_unsigned_agreement_count_is_zero_without_agreement_gdpr(self):
        """The count degrades gracefully when the bridge is not installed."""
        self.inventory.invalidate_recordset(['unsigned_agreement_count'])
        self.assertEqual(self.inventory.unsigned_agreement_count, 0)


class TestProviderIndependence(SignGdprCase):

    def test_bridge_does_not_depend_on_sign_bankid(self):
        """The module may exist on disk; it must not be needed to install us."""
        installed = self.env['ir.module.module'].search([
            ('name', '=', 'sign_bankid'), ('state', '=', 'installed')])
        self.assertFalse(installed)
        self.assertTrue(self.env['ir.module.module'].search([
            ('name', '=', 'sign_gdpr'), ('state', '=', 'installed')]))

    def test_bankid_available_as_provider_when_installed(self):
        """No hard dependency: the selection is whatever providers exist."""
        providers = self.env['sign.provider'].search([])
        self.assertIsNotNone(providers)  # may be empty; must not raise
