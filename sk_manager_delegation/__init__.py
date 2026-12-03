# Part of SK Manager Delegation. License LGPL-3.
from . import models
from .models.leave_rule_domains import STANDARD_RULE_DOMAINS


def sk_restore_leave_rules(env):
    """Put the hr_holidays record rules back to their Odoo 19 defaults."""
    for rule_xmlid, standard_domain in STANDARD_RULE_DOMAINS.items():
        rule = env.ref(rule_xmlid, raise_if_not_found=False)
        if rule:
            rule.sudo().domain_force = standard_domain
