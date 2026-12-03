# Part of SK Manager Delegation. License LGPL-3.
"""Record-rule domains of hr_holidays that this module extends.

STANDARD_RULE_DOMAINS : the stock Odoo 19 domains (restored on uninstall).
ACTING_RULE_DOMAINS   : the same rules, where an acting manager
                        (employee_id.sk_acting_user_ids) gets the same
                        rights as the employee's time-off approver.
"""

STANDARD_RULE_DOMAINS = {
    'hr_holidays.hr_leave_rule_responsible_read': """[
        ('employee_id.leave_manager_id', '=', user.id),
    ]""",
    'hr_holidays.hr_leave_rule_responsible_update': """[
        '|',
            '&',
                ('employee_id.user_id', '=', user.id),
                ('state', '!=', 'validate'),
            ('employee_id.leave_manager_id', '=', user.id),
    ]""",
    'hr_holidays.hr_leave_rule_officer_update': """[
        '|',
            '&',
                ('employee_id.user_id', '=', user.id),
                ('state', '!=', 'validate'),
            '|',
                ('employee_id.user_id', '!=', user.id),
                ('employee_id.user_id', '=', False)
    ]""",
    'hr_holidays.hr_leave_rule_employee_update': """[
        '|',
            '&',
                ('employee_id.user_id', '=', user.id),
                ('state', 'not in', ['validate', 'validate1']),
            '&',
                ('validation_type', 'in', ['manager', 'both', 'no_validation']),
                ('employee_id.leave_manager_id', '=', user.id),
    ]""",
    'hr_holidays.hr_leave_allocation_rule_employee': """[
        '|',
            ('employee_id.leave_manager_id', '=', user.id),
            ('employee_id.user_id', '=', user.id),
    ]""",
    'hr_holidays.hr_leave_allocation_rule_employee_update': """[
        '|',
            '&',
                ('employee_id.user_id', '=', user.id),
                ('state', '=', 'confirm'),
            '&',
                ('validation_type', 'in', ['manager', 'both', 'no_validation']),
                ('employee_id.leave_manager_id', '=', user.id),
    ]""",
}

ACTING_RULE_DOMAINS = {
    'hr_holidays.hr_leave_rule_responsible_read': """[
        '|',
            ('employee_id.leave_manager_id', '=', user.id),
            ('employee_id.sk_acting_user_ids', 'in', [user.id]),
    ]""",
    'hr_holidays.hr_leave_rule_responsible_update': """[
        '|', '|',
            '&',
                ('employee_id.user_id', '=', user.id),
                ('state', '!=', 'validate'),
            ('employee_id.leave_manager_id', '=', user.id),
            ('employee_id.sk_acting_user_ids', 'in', [user.id]),
    ]""",
    'hr_holidays.hr_leave_rule_officer_update': """[
        '|', '|',
            '&',
                ('employee_id.user_id', '=', user.id),
                ('state', '!=', 'validate'),
            '|',
                ('employee_id.user_id', '!=', user.id),
                ('employee_id.user_id', '=', False),
            ('employee_id.sk_acting_user_ids', 'in', [user.id]),
    ]""",
    'hr_holidays.hr_leave_rule_employee_update': """[
        '|',
            '&',
                ('employee_id.user_id', '=', user.id),
                ('state', 'not in', ['validate', 'validate1']),
            '&',
                ('validation_type', 'in', ['manager', 'both', 'no_validation']),
                '|',
                    ('employee_id.leave_manager_id', '=', user.id),
                    ('employee_id.sk_acting_user_ids', 'in', [user.id]),
    ]""",
    'hr_holidays.hr_leave_allocation_rule_employee': """[
        '|', '|',
            ('employee_id.leave_manager_id', '=', user.id),
            ('employee_id.sk_acting_user_ids', 'in', [user.id]),
            ('employee_id.user_id', '=', user.id),
    ]""",
    'hr_holidays.hr_leave_allocation_rule_employee_update': """[
        '|',
            '&',
                ('employee_id.user_id', '=', user.id),
                ('state', '=', 'confirm'),
            '&',
                ('validation_type', 'in', ['manager', 'both', 'no_validation']),
                '|',
                    ('employee_id.leave_manager_id', '=', user.id),
                    ('employee_id.sk_acting_user_ids', 'in', [user.id]),
    ]""",
}
