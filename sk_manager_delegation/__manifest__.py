# Part of SK Manager Delegation. License LGPL-3.
{
    'name': 'SK Manager Delegation',
    'version': '19.0.1.0.0',
    'summary': 'Hand over line-manager duties to a colleague while away on time off',
    'description': """
Line Manager Delegation
=======================
When a manager takes time off they can pick an acting manager. Once the
time off is approved a delegation record is created; for its period the
acting manager:

* sees and handles the time off / allocations of the absent manager's team,
* temporarily receives the extra access groups of the absent manager's role,
* is notified by e-mail when the delegation starts and ends.

The core parent_id / coach_id hierarchy is never modified; access is driven
by the ``sk_acting_user_ids`` field on employees.
    """,
    'author': 'Salman Malik',
    'maintainer': 'Salman Malik',
    'support': 'salmanmalik9475@gmail.com',
    'category': 'Human Resources/Time Off',
    'license': 'LGPL-3',
    'depends': ['mail', 'hr', 'hr_holidays'],
    'data': [
        'security/ir.model.access.csv',
        'security/sk_delegation_rules.xml',
        'security/sk_leave_rules.xml',
        'data/sk_delegation_cron.xml',
        'data/sk_delegation_mail.xml',
        'views/sk_manager_delegation_views.xml',
        'views/hr_leave_views.xml',
    ],
    'images': ['static/description/banner.png'],
    'installable': True,
    'application': False,
    'auto_install': False,
    'uninstall_hook': 'sk_restore_leave_rules',
}
