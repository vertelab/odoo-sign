# -*- coding: utf-8 -*-
{
    'name': 'GDPR: Signed Consent',
    'version': '18.0.1.0.0',
    'summary': 'Signed consent and signed processing agreements.',
    'category': 'Administration',
    'description': """
GDPR: Signed Consent
====================

Article 7.1 requires the controller to be able to *demonstrate* that consent
was given. A checkbox demonstrates a click; a signed document demonstrates the
person.

A consent that requires a signature is not marked `given` until the signature
completes. The state is `pending_signature` in between — not `given`, because
the proof does not exist yet, and not `withdrawn`, because nothing was
withdrawn.

Withdrawing a consent never requires a signature: Article 7.3 says withdrawal
must be as easy as giving consent, and a signature would make it harder.

The bridge depends on sign_oca and sign_vrtl. It does NOT depend on
sign_bankid: BankID is a provider you choose, not a requirement this module
imposes.
""",
    'author': 'Vertel Sverige AB',
    'website': 'https://vertel.se/apps/odoo-gdpr/sign_gdpr',
    'license': 'AGPL-3',
    'depends': [
        'sign_oca',
        'sign_vrtl',
        'gdpr_inventory',
    ],
    'data': [
        'views/gdpr_consent_views.xml',
        'views/gdpr_inventory_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
