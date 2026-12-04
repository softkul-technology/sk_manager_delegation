# Part of Manager Delegation. License LGPL-3.
{
    'name': 'Manager Delegation',
    'version': '19.0.2.0.0',
    'summary': 'Delegate manager approval rights to an acting or backup manager during leave or out of office: time off approval delegation, auto start/end',
    'description': """
Line Manager Delegation
=======================
HR (or an approved time off) delegates a manager's rights to a colleague for a
period. While the delegation is active the delegatee manages the delegator's
direct reports: they see, approve and refuse their time off requests and get
the approval to-dos, like the employees' own time off manager.

* Additive record rules: the standard hr_holidays rules are never modified.
* Access snapshots: what the delegatee had before, what was added, what was
  removed, so the end of a delegation restores exactly the previous access.
* Built to be extended to other models (expenses, attendance, ...) through
  delegation scopes and a small mixin.
    """,
    'author': 'Softkul Technology',
    'maintainer': 'Softkul Technology',
    'support': 'softkultechnology@gmail.com',
    'category': 'Human Resources/Time Off',
    'license': 'LGPL-3',
    'depends': ['mail', 'hr', 'hr_holidays'],
    'data': [
        'security/sk_security.xml',
        'security/ir.model.access.csv',
        'security/sk_delegation_rules.xml',
        'security/sk_leave_rules.xml',
        'data/sk_delegation_scope_data.xml',
        'data/sk_delegation_cron.xml',
        'data/sk_delegation_mail.xml',
        'views/sk_manager_delegation_views.xml',
        'views/hr_leave_views.xml',
    ],
    'images': ['static/description/banner.png'],
    'installable': True,
    'application': False,
    'auto_install': False,
    'uninstall_hook': 'sk_end_running_delegations',
}
