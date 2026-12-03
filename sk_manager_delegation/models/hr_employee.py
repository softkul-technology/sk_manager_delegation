# Part of SK Manager Delegation. License LGPL-3.
from odoo import api, fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    sk_delegation_ids = fields.Many2many(
        'sk.manager.delegation', 'sk_delegation_employee_rel',
        'employee_id', 'delegation_id', string='Delegations')
    sk_acting_user_ids = fields.Many2many(
        'res.users', 'sk_employee_acting_user_rel', 'employee_id', 'user_id',
        string='Delegatee Users', compute='_compute_sk_acting_user_ids', store=True)

    @api.depends('sk_delegation_ids', 'sk_delegation_ids.acting_user_id')
    def _compute_sk_acting_user_ids(self):
        for employee in self:
            employee.sk_acting_user_ids = employee.sk_delegation_ids.acting_user_id
