# Part of Manager Delegation. License LGPL-3.
from odoo import fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    # Same relation table as sk.manager.delegation.team_employee_ids: filled while a
    # delegation runs, and used by the record rules of delegated models.
    sk_delegation_ids = fields.Many2many(
        'sk.manager.delegation', 'sk_delegation_employee_rel', 'employee_id', 'delegation_id',
        string='Active Delegations', readonly=True)
