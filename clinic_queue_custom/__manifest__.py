# -*- coding: utf-8 -*-
{
    'name': 'Clinic Platform - Module 2 (Queue Ops) [Operator-Grade UX • Stage 2]',
    'version': '16.0.3.0.0',
    'summary': 'Single-screen room console: call next, in-room, done, hold, skip/cancel with audit + public dashboard.',
    'author': 'Custom',
    'license': 'LGPL-3',
    'category': 'Services/Clinic',
    'depends': ['base', 'web', 'mail', 'website', 'bus', 'clinic_core_custom'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'views/menu.xml',
        'views/queue_views.xml',
        'views/room_console_views.xml',
        'views/room_ext_views.xml',
        'views/dashboard_public_templates.xml',
        'views/portal_templates.xml',
        'wizards/call_wizard_views.xml',
        'wizards/hold_wizard_views.xml',
        'wizards/skip_cancel_wizard_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'clinic_queue_custom/static/src/scss/queue_backend.scss',
        ],
        'web.assets_frontend': [
            'clinic_queue_custom/static/src/js/public_dashboard.js',
        ],
    },
    'installable': True,
    'application': False,
}
